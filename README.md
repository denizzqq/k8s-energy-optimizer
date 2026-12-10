# Energy Optimization for Kubernetes Microservices

An automated tool that **reduces the energy consumption of cloud-native applications by tuning code-level configuration parameters** (buffer size, thread pool size, cache size, I/O timeout, connection pool size). It measures energy with Kepler and latency with Jaeger, learns how the parameters interact with a **Bayesian network**, recommends a configuration for a user-chosen energy/performance trade-off, deploys it to Kubernetes and validates the result.

> **Bachelor thesis**, TU Berlin, Information Systems Engineering (ISE), 2025:
> *Evaluating the Impact of Code-Level Configuration on Energy Efficiency in Cloud-Native Applications*

**Stack:** Python · pgmpy · pandas · Kubernetes · Kepler (eBPF) · Prometheus · Grafana · Jaeger / OpenTelemetry · Bash · TeaStore benchmark

## Results

![Energy consumption before and after optimization: 55.12 J/s baseline vs 37.76 J/s optimized](results/bayesian/bayes_30_100.png)

- **Up to 31.5% lower energy consumption** under normal load (55.12 → 37.76 J/s), while response time also **improved by 12.4%** (Bayesian estimation, energy weight 0.7, 100 training data points).
- **Under high load, every Bayesian-estimation run reduced energy, by 13.8% to 34.3%**, and every run also responded faster than the baseline.
- With the small datasets that real measurements allow (50–200 data points), **Bayesian estimation gave more consistent recommendations than Maximum Likelihood Estimation**: the Dirichlet priors handle combinations that were never observed.

30 runs in total (2 estimators × 3 energy/performance weights × 3 dataset sizes, plus a high-load scenario). The full table, with a report and chart for every run, is in [`results/summary.md`](results/summary.md).

## How it works

```mermaid
flowchart LR
    A["1 Metric collection<br/>Kepler + Prometheus (energy, CPU, memory)<br/>Jaeger (response times)"] --> B["2 Data preparation<br/>merge, clean, normalize"]
    B --> C["3 Bayesian network<br/>discretize + learn CPDs<br/>(Bayesian estimation / MLE)"]
    C --> D["4 Optimization engine<br/>weighted energy vs. performance<br/>recommendation"]
    D --> E["5 Deployment + validation<br/>ConfigMap → rollout →<br/>stabilize → re-measure"]
    E --> F["6 Visualization<br/>report + charts"]
    E -. new measurements .-> A
```

1. **Metric collection.** A load generator sends traced requests to TeaStore. Energy per container comes from Kepler via PromQL, CPU and memory from Prometheus, average and p95 response times from Jaeger traces.
2. **Data preparation.** Each measurement is stored together with the configuration the pods actually ran with, building a historical dataset.
3. **Bayesian network.** A hand-designed three-layer network: configuration parameters → system metrics (CPU, memory, I/O) → energy and normalized response time. Data is discretized (quantile bins, with fallbacks) and the conditional probability tables are learned with Bayesian estimation or MLE.
4. **Optimization engine.** Inference finds the most energy-efficient and the most performant configurations, and blends them using one `performance_weight` (0 = energy only, 1 = performance only).
5. **Deployment and validation.** The recommendation is written as a ConfigMap (JVM flags such as Jersey's `CHUNKED_ENCODING_SIZE` and `ASYNC_THREADPOOL_SIZE`), rolled out, given time to stabilize, and measured again against the baseline.
6. **Visualization.** A before/after chart and a text report of every parameter change.

### Tuned parameters

| Parameter | What it controls | Range | Set in TeaStore as |
|-----------|------------------|-------|--------------------|
| Buffer size | Size of data transmission buffers | 1 KB – 1 MB | `ClientProperties.CHUNKED_ENCODING_SIZE` |
| Thread pool size | Threads in the client thread pool | 1 – 16 | `ClientProperties.ASYNC_THREADPOOL_SIZE` |
| Cache size | Size of the client cache | 512 KB – 4 MB | `jersey.config.client.cacheSize` |
| I/O timeout | Connect timeout (read timeout = 10×) | 100 – 1000 ms | `ClientProperties.CONNECT_TIMEOUT` / `READ_TIMEOUT` |
| Connection pool size | Size of the HTTP connection pool | 1 – 20 | `jersey.config.client.connectionPoolSize` |

The values are passed to the pods as JVM flags in `JAVA_OPTS` / `CATALINA_OPTS` and as `TEASTORE_*` environment variables, both via the generated ConfigMap (see [`k8s/teastore-balanced-config.yaml`](k8s/teastore-balanced-config.yaml)).

## Repository structure

```
├── optimizer/          Python: Bayesian network, optimization engine, metric collectors, visualization
├── scripts/
│   ├── normal-load/    end-to-end workflow, baseline and training-data collection, apply + validate
│   ├── high-load/      the same workflow for the high-load scenario (5 load-generator pods)
│   └── load_generator.sh
├── k8s/                TeaStore deployment and generated ConfigMaps
├── data/               collected datasets (normal load, high load, Jaeger traces)
├── results/            the 30 thesis experiment runs (Bayesian estimation and MLE) + summary
└── prototype/          earlier iterations, kept for reference (not part of the final pipeline)
```

## Running it

### Prerequisites

- A Kubernetes cluster (a local one such as Docker Desktop is enough)
- [Kepler](https://github.com/sustainable-computing-io/kepler) and Prometheus for energy metrics
- Jaeger for tracing
- [TeaStore](https://github.com/DescartesResearch/TeaStore), with the OpenTelemetry Java agent exporting to Jaeger (an init-container example is in [`prototype/teastore-webui-backup.yaml`](prototype/teastore-webui-backup.yaml))
- Python 3.9–3.12 and `pip install -r requirements.txt` (Python 3.13 is not supported by the pinned numpy/pandas versions)

<details>
<summary>Installing Kepler, Prometheus and Jaeger</summary>

```bash
# Kepler
kubectl apply -f https://raw.githubusercontent.com/sustainable-computing-io/kepler/main/manifests/deployment.yaml

# Prometheus
kubectl create namespace monitoring
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install prometheus prometheus-community/prometheus --namespace monitoring

# Jaeger operator
kubectl create namespace observability
kubectl apply -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/crds/jaegertracing.io_jaegers_crd.yaml
kubectl apply -n observability -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/service_account.yaml
kubectl apply -n observability -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/role.yaml
kubectl apply -n observability -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/role_binding.yaml
kubectl apply -n observability -f https://raw.githubusercontent.com/jaegertracing/jaeger-operator/main/deploy/operator.yaml

# Jaeger instance (all-in-one, in-memory)
cat <<EOF | kubectl apply -f -
apiVersion: jaegertracing.io/v1
kind: Jaeger
metadata:
  name: jaeger
  namespace: observability
spec:
  strategy: allInOne
  storage:
    type: memory
    options:
      memory:
        max-traces: 100000
EOF
```
</details>

### Usage

All scripts can be started from any directory; they switch to the repository root themselves.

```bash
# Point the tool at Prometheus and Jaeger (defaults shown)
export PROMETHEUS_URL="http://localhost:9090"
export JAEGER_QUERY_URL="http://localhost:16686"
kubectl port-forward svc/prometheus-server 9090:80 -n monitoring &
kubectl port-forward svc/jaeger-query 16686:16686 -n observability &

# 1. Build the training dataset: deploys many configurations and measures each one
#    (takes hours: every configuration waits for the system to stabilize)
bash scripts/normal-load/collect_training_data.sh

# 2. Run the full workflow: baseline → Bayesian network → apply → re-measure → report
bash scripts/normal-load/run_optimization_workflow.sh
#    You are asked for the performance weight (0.0 = energy only, 1.0 = performance only, default 0.3)
```

The output is written to `results/energy_optimization_comparison.png` and `results/optimization_report.txt`. For the high-load scenario, use the matching scripts in `scripts/high-load/`.

The estimator is chosen in `optimizer/bayesian_network.py`: `BayesianEstimator` is the default, and the `MaximumLikelihoodEstimator` lines are there commented out.

## Troubleshooting

**Prometheus or Jaeger cannot be reached**
- Check that the pods are running: `kubectl get pods -n monitoring` and `kubectl get pods -n observability`
- Check that the port-forwards are still alive: `ps aux | grep port-forward`
- Make sure `PROMETHEUS_URL` and `JAEGER_QUERY_URL` match your setup

**No energy metrics**
- Check that Kepler is running: `kubectl get pods -n kepler`
- In the Prometheus UI, search for `kepler_` metrics to confirm they are being scraped

**Pods do not pick up a new configuration**
- Check the ConfigMap: `kubectl get configmap teastore-balanced-config -o yaml` (high load: `teastore-high-load-config`)
- Check a pod's environment: `kubectl exec <pod-name> -- env | grep TEASTORE`
- Restart if needed: `kubectl rollout restart deployment <deployment-name>`

**Poor or inconsistent recommendations**
- Collect more training data with more diverse configurations
- Try a different performance weight
- Make sure the stabilization time is long enough (default: 7 minutes)

## Limitations

- Evaluated on one benchmark application (TeaStore) on a local Kubernetes cluster.
- The datasets are small (50–200 measurements), because every data point needs a deployment and a stabilization period. Results vary between dataset sizes, especially for MLE.
- The collectors and ConfigMap generation are written for TeaStore's services and JVM flags. Another application needs changes in `optimizer/combined_metrics_collector.py`, `optimizer/jaeger_metrics_collector.py` and the ConfigMap templates.

## Contact

Cem Deniz Dolanmaz · [github.com/denizzqq](https://github.com/denizzqq) · deniz.dolanmaz@campus.tu-berlin.de

## License

[MIT](LICENSE)
