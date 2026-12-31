# KHOJ ML Model Evaluation Report

## 1. Clustering Comparison (Seed=42)

| Algorithm | Clusters | Noise Ratio | Silhouette | Davies-Bouldin | Calinski-Harabasz | Stability (ARI) | Latency (ms) | Peak Mem (KB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DBSCAN | 2 | 0.0 | 0.3911 | 0.6737 | 99.82 | 1.0 | 10.93 | 64.0 |
| HDBSCAN | 2 | 0.0745 | 0.3832 | 0.6694 | 85.58 | 0.7538 | 14.78 | 86.8 |
| KMEANS | 5 | 0.0 | 0.4796 | 0.7239 | 322.84 | 1.0 | 65.84 | 34.8 |

## 2. Semantic & Multilingual NLP Evaluation (EN, KN, HI)
- Backend: `tfidf-char-fallback` (load: 7.96 ms, mean query: 1.131 ms)
- Intent Accuracy: **1.0** | Macro F1: **1.0**
- Precision@5: **0.28** | Recall@10: **0.5375** | MRR: **1.0**
- Accuracy by Language: {'en': 1.0, 'kn': 1.0, 'hi': 1.0}

## 3. Isolation Forest Anomaly Detection
- Method: Controlled anomaly injection (+5.5 sigma spikes, n=120, seed=42)
- Injection Recall: **1.0** | Injection Precision: **0.625**
- Latency: 2054.19 ms | Peak Memory: 380.4 KB