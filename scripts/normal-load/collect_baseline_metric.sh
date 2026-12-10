#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/../.." || exit 1
# collect_baseline_metrics.sh - Fixed version for TeaStore deployment

echo "=========================================================="
echo "TeaStore Baseline Metrics Collection"
echo "=========================================================="

# First, verify the TeaStore deployment
echo "Verifying TeaStore deployment..."
kubectl get pods -l app=teastore
kubectl get svc -l app=teastore

# Get the current WebUI pod name - this is dynamic and changes with restarts
WEBUI_POD=$(kubectl get pod -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}')
echo "Current WebUI pod is: $WEBUI_POD"

BUFFER_SIZE=8192
THREAD_POOL_SIZE=4
CACHE_SIZE=1048576
IO_TIMEOUT=300
CONN_POOL_SIZE=10

echo "Applying default configuration:"
echo "  - Buffer size: $BUFFER_SIZE bytes"
echo "  - Thread pool size: $THREAD_POOL_SIZE"
echo "  - Cache size: $CACHE_SIZE bytes"
echo "  - I/O timeout: $IO_TIMEOUT ms"
echo "  - Connection pool size: $CONN_POOL_SIZE"

cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: teastore-balanced-config
data:
  CATALINA_OPTS: -Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT=$IO_TIMEOUT -Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT=$((IO_TIMEOUT*10)) -Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE=$BUFFER_SIZE -Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE=$THREAD_POOL_SIZE -Djersey.config.client.connectionPoolSize=$CONN_POOL_SIZE -Djersey.config.client.cacheSize=$CACHE_SIZE -Xms$((CACHE_SIZE/2))k -Xmx${CACHE_SIZE}k
  JAEGER_ENDPOINT: http://jaeger-query.observability.svc:14268/api/traces
  JAEGER_REPORTER_LOG_SPANS: "true"
  JAEGER_SAMPLER_PARAM: "1"
  JAEGER_SAMPLER_TYPE: const
  JAEGER_SERVICE_NAME: teastore
  JAVA_OPTS: -Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT=$IO_TIMEOUT -Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT=$((IO_TIMEOUT*10)) -Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE=$BUFFER_SIZE -Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE=$THREAD_POOL_SIZE -Djersey.config.client.connectionPoolSize=$CONN_POOL_SIZE -Djersey.config.client.cacheSize=$CACHE_SIZE -Xms$((CACHE_SIZE/2))k -Xmx${CACHE_SIZE}k -javaagent:/otel/opentelemetry-javaagent.jar
  OTEL_EXPORTER_JAEGER_ENDPOINT: http://jaeger-query.observability.svc:14268/api/traces
  OTEL_SERVICE_NAME: teastore
  OTEL_TRACES_EXPORTER: jaeger
  TEASTORE_BUFFER_SIZE: "$BUFFER_SIZE"
  TEASTORE_CACHE_SIZE: "$CACHE_SIZE"
  TEASTORE_CONNECTION_POOL_SIZE: "$CONN_POOL_SIZE"
  TEASTORE_IO_TIMEOUT: "$IO_TIMEOUT"
  TEASTORE_THREAD_POOL_SIZE: "$THREAD_POOL_SIZE"
EOF

echo "Applied baseline configuration, restarting pods..."

kubectl rollout restart deployment teastore-webui
kubectl rollout restart deployment teastore-auth
kubectl rollout restart deployment teastore-image
kubectl rollout restart deployment teastore-persistence
kubectl rollout restart deployment teastore-recommender

echo "Waiting for deployments to roll out..."
kubectl rollout status deployment/teastore-webui
kubectl rollout status deployment/teastore-auth
kubectl rollout status deployment/teastore-image
kubectl rollout status deployment/teastore-persistence
kubectl rollout status deployment/teastore-recommender

# Get the WebUI service details
WEBUI_SERVICE="teastore-webui"  # This is the service name from your output
WEBUI_CLUSTER_IP=$(kubectl get svc $WEBUI_SERVICE -o jsonpath='{.spec.clusterIP}')
WEBUI_PORT="8080"  # Internal port from your service output

echo "WebUI service info:"
echo "Service name: $WEBUI_SERVICE"
echo "Service internal port: $WEBUI_PORT"
echo "Service ClusterIP: $WEBUI_CLUSTER_IP"
echo "Service NodePort: 30080"  # From your output

echo "Checking if load generator is running..."
# Delete any existing load generator
if kubectl get pod curl-load-generator &>/dev/null; then
  echo "Removing existing load generator..."
  kubectl delete pod curl-load-generator --grace-period=0 --force
  sleep 5
fi

echo "Starting load generator..."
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

echo "Waiting for load generator to start..."
sleep 10

# Try to check if load generator is actually making successful requests
echo "Checking if load generator is able to connect to TeaStore WebUI..."
kubectl logs curl-load-generator --tail=10

echo "Allowing 2 minutes for JVM warmup..."
# Track and display progress for JVM warmup
warmup_seconds=120
for ((i=1; i<=warmup_seconds; i+=10)); do
  sleep 10
  percent=$((i * 100 / warmup_seconds))
  echo -ne "Warmup progress: $percent%\r"
done
echo -e "Warmup progress: 100%"

echo "Waiting 5 minutes for metrics to stabilize..."
echo "This will generate enough traffic for Jaeger to collect meaningful trace data."
echo "Progress: 0%"

# Track and display progress
total_seconds=300
for ((i=1; i<=total_seconds; i+=10)); do
  sleep 10
  percent=$((i * 100 / total_seconds))
  echo -ne "Progress: $percent%\r"
done
echo "Progress: 100%"

# Get the updated WebUI pod name after restarts
NEW_WEBUI_POD=$(kubectl get pod -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}')
echo "Current WebUI pod is: $NEW_WEBUI_POD"

echo "Collecting baseline metrics..."
python optimizer/combined_metrics_collector.py

echo "Saving baseline metrics..."
if [ -f "data/normal-load/teastore_combined_metrics.csv" ]; then
  cp data/normal-load/teastore_combined_metrics.csv data/normal-load/teastore_baseline_metrics.csv
  echo "Baseline metrics saved to data/normal-load/teastore_baseline_metrics.csv"
else
  echo "Error: Combined metrics file not found"
fi

echo "Baseline metrics collection complete!"
echo "Please verify the Jaeger UI has collected trace data: http://localhost:16686"

# Check the load generator logs again to verify it's still working
echo "Final check of load generator logs:"
kubectl logs curl-load-generator --tail=5