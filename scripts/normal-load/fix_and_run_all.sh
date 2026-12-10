#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/../.." || exit 1
set -e

echo "Starting TeaStore Energy and Performance Optimization Process"
echo "============================================================="

# First, verify the TeaStore deployment
echo "Verifying TeaStore deployment..."
kubectl get pods -l app=teastore
kubectl get svc -l app=teastore

# Get the WebUI service details - same approach as in scripts/normal-load/collect_baseline_metric.sh
WEBUI_SERVICE="teastore-webui" 
WEBUI_CLUSTER_IP=$(kubectl get svc $WEBUI_SERVICE -o jsonpath='{.spec.clusterIP}')
WEBUI_PORT="8080"

echo "WebUI service info:"
echo "Service name: $WEBUI_SERVICE"
echo "Service internal port: $WEBUI_PORT"
echo "Service ClusterIP: $WEBUI_CLUSTER_IP"

echo "Applying ConfigMap..."
kubectl apply -f k8s/teastore-balanced-config.yaml || { echo "Failed to apply ConfigMap"; exit 1; }

echo "Applying ConfigMap and restarting pods..."
services=("webui" "auth" "image" "persistence" "recommender")

echo "Recommended configuration values from balanced optimization:"
if [ -f "data/normal-load/teastore_recommended_config.csv" ]; then
    cat data/normal-load/teastore_recommended_config.csv
else
    echo "Warning: No recommended configuration file found!"
fi

echo "Applied ConfigMap content:"
kubectl get configmap teastore-balanced-config -o yaml

for service in "${services[@]}"; do
  echo "Patching $service deployment..."
  kubectl patch deployment teastore-$service -p '{
    "spec": {
      "template": {
        "spec": {
          "containers": [
            {
              "name": "teastore-'$service'",
              "envFrom": [
                {
                  "configMapRef": {
                    "name": "teastore-balanced-config"
                  }
                }
              ]
            }
          ]
        }
      }
    }
  }'
  
  echo "Restarting $service deployment..."
  kubectl rollout restart deployment teastore-$service
done

echo "Waiting for deployments to stabilize..."
for service in "${services[@]}"; do
  echo "Waiting for teastore-$service deployment to roll out..."
  kubectl rollout status deployment/teastore-$service
done

# Get the current WebUI pod name - this is dynamic and changes with restarts
WEBUI_POD=$(kubectl get pod -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}')
if [ -z "$WEBUI_POD" ]; then
    echo "Error: Could not find TeaStore WebUI pod!"
    exit 1
else
    echo "Found WebUI pod: $WEBUI_POD"
    echo "Current configuration values:"
    kubectl exec $WEBUI_POD -- env | grep TEASTORE | grep -E "BUFFER_SIZE|THREAD_POOL_SIZE|CACHE_SIZE|IO_TIMEOUT|CONNECTION_POOL_SIZE"
fi

# Allow 1 minute for initial JVM warmup
echo "Allowing 1 minute for initial JVM warmup before sending traffic..."
sleep 60

echo "Cleaning up any existing load generators..."
kubectl delete pod -l app=curl-load-generator --grace-period=0 --force --ignore-not-found

echo "Creating continuous load generator pod..."
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: curl-load-generator
  labels:
    app: curl-load-generator
spec:
  containers:
  - name: load-generator
    image: curlimages/curl:latest
    command:
    - /bin/sh
    - -c
    - |
      SERVICE_HOST="$WEBUI_CLUSTER_IP"
      SERVICE_PORT="$WEBUI_PORT"
      echo "Target TeaStore host: \$SERVICE_HOST:\$SERVICE_PORT"
      
      while true; do
        echo "Browsing TeaStore catalog..."
        curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/category?category=1&page=1" > /dev/null
        sleep 1
        
        echo "Viewing product details..."
        curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/product?id=2" > /dev/null
        sleep 1
        
        echo "Login attempt..."
        curl -s -X POST "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/loginAction" -d "username=user&password=password" > /dev/null
        sleep 1
        
        echo "Adding product to cart..."
        curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/cartAction?addToCart=&productid=3" > /dev/null
        sleep 1
        
        # Generate enough requests to produce meaningful traces
        for i in {1..10}; do
          echo "Making additional request $i..."
          curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/category?category=$((i % 5 + 1))&page=1" > /dev/null
          sleep 0.5
        done
        
        sleep 2
      done
EOF

echo "Load generator started. It will run continuously."
echo "Checking if load generator is able to connect to TeaStore WebUI..."
sleep 10
kubectl logs curl-load-generator --tail=10

echo "Waiting for 2 minutes to warm up caches and JIT compilation..."
# Track and display progress for JVM warmup
warmup_seconds=120
for ((i=1; i<=warmup_seconds; i+=10)); do
  sleep 10
  percent=$((i * 100 / warmup_seconds))
  echo -ne "Warmup progress: $percent%\r"
done
echo -e "Warmup progress: 100%"

echo "Waiting 5 minutes (300 seconds) for metrics to stabilize and collect enough data..."
echo "This is a shorter stabilization time than before, focusing on steady-state metrics."
echo "Progress: 0%"
for i in {1..30}; do
    sleep 10
    percentage=$((i * 100 / 30))
    echo -ne "Progress: $percentage%\r"
done
echo "Progress: 100% - Stabilization complete"

# Get the updated WebUI pod name after restarts
NEW_WEBUI_POD=$(kubectl get pod -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}')
echo "Current WebUI pod is: $NEW_WEBUI_POD"

echo "Collecting energy and performance metrics with new configuration..."
python optimizer/combined_metrics_collector.py

echo "Visualizing results..."
python optimizer/visualize.py

echo "Energy Optimization Process Complete!"
echo "Check the visualization results in results/energy_optimization_comparison.png"
echo "A detailed report is available in results/optimization_report.txt"

read -p "Do you want to stop the load generator? (y/n): " stop_load
if [[ $stop_load == "y" ]]; then
    echo "Stopping load generator..."
    kubectl delete pod curl-load-generator
    echo "Load generator stopped."
else
    echo "Load generator continues running. To stop it later, run:"
    echo "kubectl delete pod curl-load-generator"
fi