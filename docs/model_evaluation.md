# ML Model Evaluation

Reproducible evaluation script: `python -m backend.ml.evaluate` (`random_seed=42`).

Full metrics and 7 generated graphs are stored in `backend/ml/reports/` and `backend/ml/graphs/`:
- `algorithm_comparison.png`
- `cluster_distribution.png`
- `anomaly_score_distribution.png`
- `temporal_trend_analysis.png`
- `semantic_retrieval_performance.png`
- `model_latency_comparison.png`
- `memory_usage_comparison.png`

See `backend/ml/reports/evaluation_report.md` for the latest measured metrics (Silhouette, Davies-Bouldin, Calinski-Harabasz, Bootstrap ARI stability, Precision@5, Recall@10, MRR, Macro F1, controlled spike-injection recall/precision, latency, and peak memory).
