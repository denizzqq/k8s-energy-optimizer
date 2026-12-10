#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/../.." || exit 1
set -e

echo "Starting TeaStore Energy and Performance Optimization Process for HIGH LOAD"
echo "============================================================="

# First, verify the TeaStore deployment
echo "Verifying TeaStore deployment..."
kubectl get pods -l app=teastore
kubectl get svc -l app=teastore

# Get the WebUI service details
WEBUI_SERVICE="teastore-webui" 
WEBUI_CLUSTER_IP=$(kubectl get svc $WEBUI_SERVICE -o jsonpath='{.spec.clusterIP}')
WEBUI_PORT="8080"

echo "WebUI service info:"
echo "Service name: $WEBUI_SERVICE"
echo "Service internal port: $WEBUI_PORT"
echo "Service ClusterIP: $WEBUI_CLUSTER_IP"

echo "Applying HIGH LOAD ConfigMap..."
kubectl apply -f k8s/teastore-high-load-config.yaml || { echo "Failed to apply HIGH LOAD ConfigMap"; exit 1; }

echo "Applying ConfigMap and restarting pods..."
services=("webui" "auth" "image" "persistence" "recommender")

echo "Recommended HIGH LOAD configuration values:"
if [ -f "data/high-load/teastore_recommended_high_config.csv" ]; then
    cat data/high-load/teastore_recommended_high_config.csv
else
    echo "Warning: No recommended HIGH LOAD configuration file found!"
fi

echo "Applied HIGH LOAD ConfigMap content:"
kubectl get configmap teastore-high-load-config -o yaml

for service in "${services[@]}"; do
  echo "Patching $service deployment for HIGH LOAD..."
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
                    "name": "teastore-high-load-config"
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

# Get the current WebUI pod name
WEBUI_POD=$(kubectl get pod -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}')
if [ -z "$WEBUI_POD" ]; then
    echo "Error: Could not find TeaStore WebUI pod!"
    exit 1
else
    echo "Found WebUI pod: $WEBUI_POD"
    echo "Current HIGH LOAD configuration values:"
    kubectl exec $WEBUI_POD -- env | grep TEASTORE | grep -E "BUFFER_SIZE|THREAD_POOL_SIZE|CACHE_SIZE|IO_TIMEOUT|CONNECTION_POOL_SIZE"
fi

# Allow 1 minute for initial JVM warmup
echo "Allowing 1 minute for initial JVM warmup before sending HIGH LOAD traffic..."
sleep 60

echo "Cleaning up any existing load generators..."
for i in {1..5}; do
  kubectl delete pod curl-load-generator-$i --grace-period=0 --force --ignore-not-found
done
sleep 5

# Create multiple load generators for high load
echo "Starting HIGH LOAD generators (5 pods)..."
for i in {1..5}; do
  cat <<EOG | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: curl-load-generator-$i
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
        sleep 0.2
        
        echo "Viewing product details..."
        curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/product?id=2" > /dev/null
        sleep 0.2
        
        echo "Login attempt..."
        curl -s -X POST "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/loginAction" -d "username=user&password=password" > /dev/null
        sleep 0.2
        
        echo "Adding product to cart..."
        curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/cartAction?addToCart=&productid=3" > /dev/null
        sleep 0.2
        
        # Generate more requests for HIGH LOAD
        for j in {1..20}; do
          echo "Making additional request \$j..."
          curl -s "http://\$SERVICE_HOST:\$SERVICE_PORT/tools.descartes.teastore.webui/category?category=\$((\$j % 5 + 1))&page=1" > /dev/null
          sleep 0.1
        done
        
        sleep 0.5
      done
EOG
done

echo "HIGH LOAD generators started. They will run continuously."
echo "Waiting for HIGH LOAD generators to be ready..."
for retry in {1..12}; do
  all_ready=true
  for i in {1..5}; do
    pod_status=$(kubectl get pod curl-load-generator-$i -o jsonpath='{.status.phase}' 2>/dev/null)
    if [ "$pod_status" != "Running" ]; then
      all_ready=false
      break
    fi
  done
  
  if [ "$all_ready" = true ]; then
    echo "All HIGH LOAD generators are now running!"
    break
  else
    echo "Waiting for pods to be ready (attempt $retry/12)..."
    sleep 10
  fi
done

# Now try to get logs from a running pod
for i in {1..5}; do
  echo "Checking logs from curl-load-generator-$i..."
  kubectl logs curl-load-generator-$i --tail=5 && break
  sleep 2
done

echo "Checking if load generators are able to connect to TeaStore WebUI..."
echo "Checking if load generators are able to connect to TeaStore WebUI..."
sleep 10
kubectl logs curl-load-generator-1 --tail=10

echo "Waiting for 2 minutes to warm up caches and JIT compilation under HIGH LOAD..."
# Track and display progress for JVM warmup
warmup_seconds=120
for ((i=1; i<=warmup_seconds; i+=10)); do
  sleep 10
  percent=$((i * 100 / warmup_seconds))
  echo -ne "Warmup progress: $percent%\r"
done
echo -e "Warmup progress: 100%"

echo "Waiting 5 minutes (300 seconds) for HIGH LOAD metrics to stabilize and collect enough data..."
echo "Progress: 0%"
for i in {1..30}; do
    sleep 10
    percentage=$((i * 100 / 30))
    echo -ne "Progress: $percentage%\r"
done
echo "Progress: 100% - HIGH LOAD stabilization complete"

# Get the updated WebUI pod name after restarts
NEW_WEBUI_POD=$(kubectl get pod -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}')
echo "Current WebUI pod is: $NEW_WEBUI_POD"

echo "Collecting energy and performance metrics with new HIGH LOAD configuration..."
python optimizer/combined_metrics_collector_high.py

echo "HIGH LOAD Energy Optimization Process Complete!"
echo "Check the visualization results in results/energy_optimization_high_comparison.png"
echo "A detailed report is available in results/optimization_report_high.txt"

read -p "Do you want to stop the HIGH LOAD generators? (y/n): " stop_load
if [[ $stop_load == "y" ]]; then
    echo "Stopping HIGH LOAD generators..."
    for i in {1..5}; do
      kubectl delete pod curl-load-generator-$i --ignore-not-found
    done
    echo "HIGH LOAD generators stopped."
else
    echo "HIGH LOAD generators continue running. To stop them later, run:"
    echo "kubectl delete pod -l app=curl-load-generator"
fi
