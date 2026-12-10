# Prototype

Early iterations of the tool, kept for reference. They are **not** part of the final
pipeline described in the thesis and are not maintained; the code that produced the
thesis results lives in [`optimizer/`](../optimizer) and [`scripts/`](../scripts).

What is in here:

| Files | What it was |
|---|---|
| `optimizer.py`, `service_optimizer.py`, `historical_metrics_collector.py`, `src/` | First optimizer design with separate Prometheus/Kepler collector classes |
| `generate_synthetic_data.py`, `train_model.py`, `update_model.py` | Training loop on synthetic data (replaced by real historical measurements) |
| `apply_recommended_config.py`, `apply_service_configs.py`, `*-patch.json` | Applying configurations by patching individual deployments |
| `kubernetes/`, `src/pipeline/ci_cd_handler.py` | Sketch for running the optimizer itself inside the cluster |
| `collect_baseline.py`, `collect_after_metrics.py`, `visualize_*.py`, `test_*` | Early collection, visualization and connection tests |
| `teastore-webui-backup.yaml` | TeaStore WebUI deployment with the OpenTelemetry Java agent injected via an init container |
| `*.csv`, `*.yaml`, `optimization_results.png` | Data and outputs of these early runs |

`src/models/bayesian_network.py` forwards to `optimizer/bayesian_network.py`.
