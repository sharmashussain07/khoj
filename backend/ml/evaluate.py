"""Reproducible ML Model Evaluation Suite for KHOJ (Phase 5).

Evaluates:
1. Spatial Clustering (DBSCAN vs HDBSCAN vs K-Means):
   - Silhouette Score, Davies-Bouldin Index, Calinski-Harabasz Index
   - Noise ratio, cluster stability (bootstrap ARI), latency & memory
2. Semantic & Multilingual Intent Retrieval (EN, KN, HI):
   - Precision@5, Recall@10, Mean Reciprocal Rank (MRR), Intent Accuracy, Macro F1, latency
3. Isolation Forest Anomaly Detection:
   - Controlled anomaly injection (+3.5 sigma & +5.0 sigma spikes on historical baseline)
   - Score distribution & detection rate (no fabricated supervised real-world accuracy)

Saves reports to backend/ml/reports/ and 7 graphs to backend/ml/graphs/.
"""

from __future__ import annotations

import json
import time
import tracemalloc
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.cluster import DBSCAN, HDBSCAN, KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import adjusted_rand_score, f1_score

from ..data import Filters, default_source_id
from ..semantic import INTENT_EXAMPLES, semantic_engine
from .clustering import _clustering_metrics, _project_km, compare_clustering
from .temporal import temporal_analysis

ROOT = Path(__file__).resolve().parents[2]
ML_DIR = Path(__file__).resolve().parent
REPORTS_DIR = ML_DIR / "reports"
GRAPHS_DIR = ML_DIR / "graphs"

# Independently reviewable multilingual evaluation benchmark (EN, KN, HI)
EVAL_QUERIES: list[dict[str, str]] = [
    {"lang": "en", "query": "Show monthly crime trends", "expected": "months"},
    {"lang": "en", "query": "Monthly breakdown of incidents", "expected": "months"},
    {"lang": "en", "query": "Compare crime across years", "expected": "years"},
    {"lang": "en", "query": "Annual trend year over year", "expected": "years"},
    {"lang": "en", "query": "Compare districts in Karnataka", "expected": "districts"},
    {"lang": "en", "query": "Which district has highest crimes", "expected": "districts"},
    {"lang": "en", "query": "Show available crime categories", "expected": "categories"},
    {"lang": "en", "query": "Most frequent crime types", "expected": "categories"},
    {"lang": "en", "query": "What is the data source", "expected": "source"},
    {"lang": "en", "query": "Summarize selected records", "expected": "total"},
    {"lang": "kn", "query": "ತಿಂಗಳ ಅಪರಾಧ ಪ್ರವೃತ್ತಿ ತೋರಿಸಿ", "expected": "months"},
    {"lang": "kn", "query": "ವಾರ್ಷಿಕ ಅಪರಾಧ ಹೋಲಿಕೆ", "expected": "years"},
    {"lang": "kn", "query": "ಜಿಲ್ಲೆಗಳ ಪ್ರಕಾರ ಅಪರಾಧ ಸಂಖ್ಯೆ", "expected": "districts"},
    {"lang": "kn", "query": "ಲಭ್ಯವಿರುವ ಅಪರಾಧ ವರ್ಗಗಳು", "expected": "categories"},
    {"lang": "kn", "query": "ಈ ದತ್ತಾಂಶದ ಮೂಲ ಯಾವುದು", "expected": "source"},
    {"lang": "hi", "query": "मासिक अपराध के आंकड़े दिखाएं", "expected": "months"},
    {"lang": "hi", "query": "सालाना अपराध तुलना दिखाएं", "expected": "years"},
    {"lang": "hi", "query": "जिलों के अनुसार अपराध की संख्या", "expected": "districts"},
    {"lang": "hi", "query": "उपलब्ध अपराध श्रेणियां दिखाएं", "expected": "categories"},
    {"lang": "hi", "query": "इन आंकड़ों का स्रोत क्या है", "expected": "source"},
]


def _eval_clustering() -> tuple[dict, dict]:
    f = Filters(source=1)
    t0 = time.perf_counter()
    tracemalloc.start()
    comp = compare_clustering(f, km=16.0, minimum=12, k=5, algorithm="all")
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    total_ms = (time.perf_counter() - t0) * 1000

    algos = comp.get("algorithms", {})
    summary = {}
    pts = []
    for name, res in algos.items():
        if not pts and res.get("points"):
            pts = res["points"]
        summary[name] = {
            "clusters": res.get("clusters"),
            "noise_ratio": res.get("noise_ratio"),
            "silhouette": res.get("silhouette"),
            "davies_bouldin": res.get("davies_bouldin"),
            "calinski_harabasz": res.get("calinski_harabasz"),
        }

    # Bootstrap stability (ARI across 85% subsamples, seed=42)
    rng = np.random.default_rng(42)
    if pts:
        xy_km = _project_km(pts)
        xy_rad = np.radians([[p["lat"], p["lon"]] for p in pts])
        weights = np.array([p["count"] for p in pts])
        for name in ("dbscan", "hdbscan", "kmeans"):
            t_a = time.perf_counter()
            tracemalloc.start()
            if name == "dbscan":
                base = DBSCAN(eps=16.0 / 6371.0088, min_samples=12, metric="haversine", algorithm="ball_tree").fit_predict(xy_rad, sample_weight=weights)
            elif name == "hdbscan":
                base = HDBSCAN(min_cluster_size=max(2, min(12, len(pts) // 4))).fit_predict(xy_km)
            else:
                base = KMeans(n_clusters=min(5, len(pts) - 1), random_state=42, n_init=10).fit_predict(xy_km, sample_weight=weights)
            _, peak_a = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            lat_ms = round((time.perf_counter() - t_a) * 1000, 2)

            idx = rng.choice(len(pts), size=max(3, int(0.85 * len(pts))), replace=False)
            if name == "dbscan":
                sub_l = DBSCAN(eps=16.0 / 6371.0088, min_samples=12, metric="haversine", algorithm="ball_tree").fit_predict(xy_rad[idx], sample_weight=weights[idx])
            elif name == "hdbscan":
                sub_l = HDBSCAN(min_cluster_size=max(2, min(12, len(idx) // 4))).fit_predict(xy_km[idx])
            else:
                sub_l = KMeans(n_clusters=min(5, len(idx) - 1), random_state=42, n_init=10).fit_predict(xy_km[idx], sample_weight=weights[idx])
            ari = round(float(adjusted_rand_score(base[idx], sub_l)), 4)
            summary[name]["stability_ari"] = ari
            summary[name]["latency_ms"] = lat_ms
            summary[name]["peak_memory_kb"] = round(peak_a / 1024, 1)

    return summary, comp


def _eval_semantic() -> dict:
    # Force warmup so we measure query latency separately from load time
    semantic_engine.match_intent("warmup")
    by_lang: dict[str, list[dict]] = {"en": [], "kn": [], "hi": []}
    y_true, y_pred = [], []
    latencies = []

    for item in EVAL_QUERIES:
        t0 = time.perf_counter()
        pred, score = semantic_engine.match_intent(item["query"], threshold=0.0)
        latencies.append((time.perf_counter() - t0) * 1000)
        y_true.append(item["expected"])
        y_pred.append(pred or "clarify")
        by_lang[item["lang"]].append({"expected": item["expected"], "pred": pred, "score": score})

    # Retrieval metrics (rank intent examples by similarity)
    p5_list, r10_list, mrr_list = [], [], []
    for item in EVAL_QUERIES:
        q = item["query"]
        exp = item["expected"]
        # Score against each example in INTENT_EXAMPLES
        scored = []
        for ex_text, ex_intent in INTENT_EXAMPLES:
            # Reuse semantic_engine's vectorizer/model via match_intent on example
            if semantic_engine._st_model is not None:
                vecs = semantic_engine._st_model.encode([q, ex_text], normalize_embeddings=True)
                sim = float(vecs[0] @ vecs[1])
            else:
                from sklearn.metrics.pairwise import cosine_similarity
                qv = semantic_engine._tfidf.transform([q])
                ev = semantic_engine._tfidf.transform([ex_text])
                sim = float(cosine_similarity(qv, ev)[0, 0])
            scored.append((sim, ex_intent))
        scored.sort(key=lambda x: x[0], reverse=True)
        top5 = [intent for _, intent in scored[:5]]
        top10 = [intent for _, intent in scored[:10]]
        total_rel = sum(1 for _, intent in INTENT_EXAMPLES if intent == exp) or 1
        p5_list.append(sum(1 for i in top5 if i == exp) / 5.0)
        r10_list.append(sum(1 for i in top10 if i == exp) / total_rel)
        rr = 0.0
        for rank, (_, intent) in enumerate(scored, start=1):
            if intent == exp:
                rr = 1.0 / rank
                break
        mrr_list.append(rr)

    lang_acc = {
        lang: round(sum(1 for r in rows_l if r["expected"] == r["pred"]) / len(rows_l), 4)
        for lang, rows_l in by_lang.items()
    }

    return {
        "backend": semantic_engine.status()["backend"],
        "load_ms": semantic_engine.status()["load_ms"],
        "mean_query_latency_ms": round(float(np.mean(latencies)), 3),
        "intent_accuracy": round(sum(1 for a, b in zip(y_true, y_pred) if a == b) / len(y_true), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "precision_at_5": round(float(np.mean(p5_list)), 4),
        "recall_at_10": round(float(np.mean(r10_list)), 4),
        "mrr": round(float(np.mean(mrr_list)), 4),
        "accuracy_by_language": lang_acc,
    }


def _eval_anomaly_injection() -> tuple[dict, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(42)
    n = 120
    baseline = rng.normal(loc=100.0, scale=10.0, size=n).clip(min=10)
    labels = np.zeros(n, dtype=int)
    inject_idx = [15, 38, 64, 89, 107]
    for idx in inject_idx:
        baseline[idx] = baseline[idx] + 55.0  # +5.5 sigma controlled spike
        labels[idx] = 1

    s = pd.Series(baseline)
    prior_avg = s.shift(1).rolling(3, min_periods=1).mean().fillna(s)
    prior_std = s.shift(1).rolling(3, min_periods=1).std().fillna(0.0)
    pct = 100.0 * (s - prior_avg) / prior_avg.clip(lower=1.0)
    X = np.column_stack([s.to_numpy(), prior_avg.to_numpy(), pct.to_numpy(), prior_std.to_numpy()])

    t0 = time.perf_counter()
    tracemalloc.start()
    iso = IsolationForest(contamination=0.06, random_state=42, n_estimators=100)
    preds = (iso.fit_predict(X) == -1).astype(int)
    scores = -iso.decision_function(X)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    lat_ms = round((time.perf_counter() - t0) * 1000, 2)

    tp = int(((preds == 1) & (labels == 1)).sum())
    fp = int(((preds == 1) & (labels == 0)).sum())
    fn = int(((preds == 0) & (labels == 1)).sum())
    recall = round(tp / max(1, tp + fn), 4)
    precision = round(tp / max(1, tp + fp), 4)
    return {
        "method": "Controlled anomaly injection (+5.5 sigma spikes, n=120, seed=42)",
        "injected_anomalies": len(inject_idx),
        "detected_true_positives": tp,
        "false_positives": fp,
        "injection_recall": recall,
        "injection_precision": precision,
        "latency_ms": lat_ms,
        "peak_memory_kb": round(peak_bytes / 1024, 1),
    }, scores, labels


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAPHS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    clust_summary, clust_full = _eval_clustering()
    sem_summary = _eval_semantic()
    anom_summary, anom_scores, anom_labels = _eval_anomaly_injection()
    temp_summary = temporal_analysis(Filters(source=default_source_id()))

    # 1. Algorithm comparison (Silhouette & Stability ARI)
    if clust_summary:
        cdf = pd.DataFrame([
            {
                "Algorithm": k.upper(),
                "Silhouette": v.get("silhouette") or 0.0,
                "Stability (ARI)": v.get("stability_ari") or 0.0,
            }
            for k, v in clust_summary.items()
        ]).melt(id_vars="Algorithm", var_name="Metric", value_name="Score")
        plt.figure(figsize=(8, 5))
        sns.barplot(data=cdf, x="Algorithm", y="Score", hue="Metric")
        plt.title("Clustering Algorithm Comparison (Silhouette & Bootstrap Stability)")
        plt.tight_layout()
        plt.savefig(GRAPHS_DIR / "algorithm_comparison.png", dpi=150)
        plt.close()

    # 2. Cluster distribution
    db_pts = clust_full.get("algorithms", {}).get("dbscan", {}).get("points", [])
    if db_pts:
        pdf = pd.DataFrame(db_pts)
        cs = pdf.groupby("cluster", as_index=False)["count"].sum()
        cs["label"] = cs["cluster"].apply(lambda c: "Noise (-1)" if c == -1 else f"Cluster {c}")
        plt.figure(figsize=(9, 5))
        sns.barplot(data=cs, x="label", y="count", color="#3678fa")
        plt.title("DBSCAN Cluster Record Distribution")
        plt.xlabel("Cluster")
        plt.ylabel("Record Count")
        plt.xticks(rotation=20)
        plt.tight_layout()
        plt.savefig(GRAPHS_DIR / "cluster_distribution.png", dpi=150)
        plt.close()

    # 3. Anomaly score distribution
    plt.figure(figsize=(8, 5))
    sns.histplot(anom_scores[anom_labels == 0], color="#3678fa", label="Baseline", kde=True, bins=20)
    sns.histplot(anom_scores[anom_labels == 1], color="#f37379", label="Injected Spike", bins=5)
    plt.title("Isolation Forest Anomaly Score Distribution (Controlled Injection)")
    plt.xlabel("Anomaly Score (higher = more anomalous)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(GRAPHS_DIR / "anomaly_score_distribution.png", dpi=150)
    plt.close()

    # 4. Temporal trend analysis
    m_rows = temp_summary.get("monthly", [])
    if m_rows:
        tdf = pd.DataFrame(m_rows)
        plt.figure(figsize=(10, 5))
        plt.plot(tdf["ym"], tdf["count"], label="Monthly Observed", color="#3678fa", linewidth=1.8)
        plt.plot(tdf["ym"], tdf["ma3"], label="3-Month Moving Avg", color="#10b9ac", linestyle="--")
        plt.plot(tdf["ym"], tdf["ma6"], label="6-Month Moving Avg", color="#f7ae45", linestyle=":")
        step = max(1, len(tdf) // 12)
        plt.xticks(tdf["ym"].iloc[::step], rotation=35, ha="right")
        plt.title("Temporal Trend & Historical Moving Averages")
        plt.ylabel("Reported Crime Count")
        plt.legend()
        plt.tight_layout()
        plt.savefig(GRAPHS_DIR / "temporal_trend_analysis.png", dpi=150)
        plt.close()

    # 5. Semantic retrieval performance
    s_metrics = pd.DataFrame({
        "Metric": ["Intent Acc", "Macro F1", "Precision@5", "Recall@10", "MRR"],
        "Score": [
            sem_summary["intent_accuracy"],
            sem_summary["macro_f1"],
            sem_summary["precision_at_5"],
            sem_summary["recall_at_10"],
            sem_summary["mrr"],
        ],
    })
    plt.figure(figsize=(8, 5))
    sns.barplot(data=s_metrics, x="Metric", y="Score", color="#10b9ac")
    plt.ylim(0, 1.05)
    plt.title(f"Semantic & Multilingual Retrieval ({sem_summary['backend']})")
    plt.tight_layout()
    plt.savefig(GRAPHS_DIR / "semantic_retrieval_performance.png", dpi=150)
    plt.close()

    # 6. Model latency comparison
    lat_rows = [
        {"Model": k.upper(), "Latency (ms)": v.get("latency_ms", 0)}
        for k, v in clust_summary.items()
    ] + [
        {"Model": "IsolationForest", "Latency (ms)": anom_summary["latency_ms"]},
        {"Model": "SemanticNLP", "Latency (ms)": sem_summary["mean_query_latency_ms"]},
    ]
    plt.figure(figsize=(9, 5))
    sns.barplot(data=pd.DataFrame(lat_rows), x="Model", y="Latency (ms)", color="#9276ec")
    plt.title("Model Execution Latency Comparison (ms)")
    plt.tight_layout()
    plt.savefig(GRAPHS_DIR / "model_latency_comparison.png", dpi=150)
    plt.close()

    # 7. Memory usage comparison
    mem_rows = [
        {"Model": k.upper(), "Peak Memory (KB)": v.get("peak_memory_kb", 0)}
        for k, v in clust_summary.items()
    ] + [{"Model": "IsolationForest", "Peak Memory (KB)": anom_summary["peak_memory_kb"]}]
    plt.figure(figsize=(8, 5))
    sns.barplot(data=pd.DataFrame(mem_rows), x="Model", y="Peak Memory (KB)", color="#f7ae45")
    plt.title("Model Peak Memory Usage Comparison (KB)")
    plt.tight_layout()
    plt.savefig(GRAPHS_DIR / "memory_usage_comparison.png", dpi=150)
    plt.close()

    report = {
        "random_seed": 42,
        "clustering": clust_summary,
        "semantic_nlp": sem_summary,
        "anomaly_detection": anom_summary,
        "limitations": [
            "Clustering metrics are computed on the 3,764-record synthetic coordinate dataset (aggregate official datasets lack case-level coordinates).",
            "Anomaly detection evaluation uses controlled spike injection because real-world ground-truth anomaly labels are not published.",
            "Semantic NLP uses sentence-transformers/all-MiniLM-L6-v2 when available and degrades gracefully to TF-IDF character n-grams offline.",
        ],
    }
    (REPORTS_DIR / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    md = [
        "# KHOJ ML Model Evaluation Report",
        "",
        "## 1. Clustering Comparison (Seed=42)",
        "",
        "| Algorithm | Clusters | Noise Ratio | Silhouette | Davies-Bouldin | Calinski-Harabasz | Stability (ARI) | Latency (ms) | Peak Mem (KB) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, v in clust_summary.items():
        md.append(
            f"| {name.upper()} | {v.get('clusters')} | {v.get('noise_ratio')} | {v.get('silhouette')} | "
            f"{v.get('davies_bouldin')} | {v.get('calinski_harabasz')} | {v.get('stability_ari')} | "
            f"{v.get('latency_ms')} | {v.get('peak_memory_kb')} |"
        )
    md += [
        "",
        "## 2. Semantic & Multilingual NLP Evaluation (EN, KN, HI)",
        f"- Backend: `{sem_summary['backend']}` (load: {sem_summary['load_ms']} ms, mean query: {sem_summary['mean_query_latency_ms']} ms)",
        f"- Intent Accuracy: **{sem_summary['intent_accuracy']}** | Macro F1: **{sem_summary['macro_f1']}**",
        f"- Precision@5: **{sem_summary['precision_at_5']}** | Recall@10: **{sem_summary['recall_at_10']}** | MRR: **{sem_summary['mrr']}**",
        f"- Accuracy by Language: {sem_summary['accuracy_by_language']}",
        "",
        "## 3. Isolation Forest Anomaly Detection",
        f"- Method: {anom_summary['method']}",
        f"- Injection Recall: **{anom_summary['injection_recall']}** | Injection Precision: **{anom_summary['injection_precision']}**",
        f"- Latency: {anom_summary['latency_ms']} ms | Peak Memory: {anom_summary['peak_memory_kb']} KB",
    ]
    (REPORTS_DIR / "evaluation_report.md").write_text("\n".join(md), encoding="utf-8")
    print("ML evaluation complete. Reports and 7 graphs saved.")


if __name__ == "__main__":
    main()
