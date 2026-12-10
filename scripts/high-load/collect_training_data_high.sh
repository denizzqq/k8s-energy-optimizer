#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/../.." || exit 1
# scripts/high-load/collect_training_data_high.sh - For high load conditions

echo "=========================================================="
echo "TeaStore HIGH LOAD Configuration Data Collection"
echo "=========================================================="

# Same parameter ranges as original
BUFFER_SIZES=(1024 2048 4096 8192 16384 32768 65536 131072 262144 524288 1048576)
THREAD_POOLS=(1 2 3 4 6 8 10 12 16)
CACHE_SIZES=(524288 786432 1048576 1572864 2097152 3145728 4194304)
IO_TIMEOUTS=(100 200 300 400 500 600 700 800 900 1000)
CONN_POOLS=(1 3 5 7 10 12 15 18 20)

# Function to check if a configuration is already in the high load historical data
check_config_exists() {
    local buffer=$1
    local threads=$2
    local cache=$3
    local timeout=$4
    local conn=$5
    
    # Skip check if historical file doesn't exist
    if [ ! -f "data/high-load/teastore_historical_combined_high_metrics.csv" ]; then
        return 1  # Return false (configuration doesn't exist)
    fi
    
    # Search for the configuration in the historical data with tolerance
    buffer_lower=$((buffer * 9 / 10))
    buffer_upper=$((buffer * 11 / 10))
    cache_lower=$((cache * 9 / 10))
    cache_upper=$((cache * 11 / 10))
    
    # Check if configuration exists with 10% tolerance
    if grep -q ",$buffer_lower,$threads,$cache_lower,$timeout,$conn," data/high-load/teastore_historical_combined_high_metrics.csv || \
       grep -q ",$buffer_upper,$threads,$cache_upper,$timeout,$conn," data/high-load/teastore_historical_combined_high_metrics.csv || \
       grep -q ",$buffer,$threads,$cache,$timeout,$conn," data/high-load/teastore_historical_combined_high_metrics.csv; then
        echo "Configuration exists in HIGH LOAD data: buf=$buffer, threads=$threads, cache=$cache, timeout=$timeout, conn=$conn"
        return 0  # Return true (configuration exists)
    fi
    
    return 1  # Return false (configuration doesn't exist)
}

echo "Checking existing HIGH LOAD historical data..."
if [ -f "data/high-load/teastore_historical_combined_high_metrics.csv" ]; then
    NUM_EXISTING=$(wc -l < "data/high-load/teastore_historical_combined_high_metrics.csv")
    NUM_EXISTING=$((NUM_EXISTING - 1))  # Subtract 1 for header row
    echo "Found $NUM_EXISTING data points in HIGH LOAD historical data"
    echo "Will only test new configurations not already covered"
else
    echo "No HIGH LOAD historical data found. Will collect fresh data points."
fi

# Generate combinations, avoiding duplicates
COMBINATIONS=()
MAX_ATTEMPTS=200
NUM_DESIRED=50

echo "Generating unique HIGH LOAD configuration combinations..."
attempts=0
while [ ${#COMBINATIONS[@]} -lt $NUM_DESIRED ] && [ $attempts -lt $MAX_ATTEMPTS ]; do
    # Use more sophisticated selection to ensure good distribution
    if [ $((attempts % 4)) -eq 0 ]; then
        # Pick from lower end of ranges
        buffer_idx=$((RANDOM % (${#BUFFER_SIZES[@]} / 3)))
        thread_idx=$((RANDOM % (${#THREAD_POOLS[@]} / 3)))
        cache_idx=$((RANDOM % (${#CACHE_SIZES[@]} / 3)))
        timeout_idx=$((RANDOM % (${#IO_TIMEOUTS[@]} / 3)))
        conn_idx=$((RANDOM % (${#CONN_POOLS[@]} / 3)))
    elif [ $((attempts % 4)) -eq 1 ]; then
        # Pick from middle of ranges
        buffer_idx=$(((${#BUFFER_SIZES[@]} / 3) + RANDOM % (${#BUFFER_SIZES[@]} / 3)))
        thread_idx=$(((${#THREAD_POOLS[@]} / 3) + RANDOM % (${#THREAD_POOLS[@]} / 3)))
        cache_idx=$(((${#CACHE_SIZES[@]} / 3) + RANDOM % (${#CACHE_SIZES[@]} / 3)))
        timeout_idx=$(((${#IO_TIMEOUTS[@]} / 3) + RANDOM % (${#IO_TIMEOUTS[@]} / 3)))
        conn_idx=$(((${#CONN_POOLS[@]} / 3) + RANDOM % (${#CONN_POOLS[@]} / 3)))
    elif [ $((attempts % 4)) -eq 2 ]; then
        # Pick from higher end of ranges
        buffer_idx=$(((${#BUFFER_SIZES[@]} * 2 / 3) + RANDOM % (${#BUFFER_SIZES[@]} / 3)))
        thread_idx=$(((${#THREAD_POOLS[@]} * 2 / 3) + RANDOM % (${#THREAD_POOLS[@]} / 3)))
        cache_idx=$(((${#CACHE_SIZES[@]} * 2 / 3) + RANDOM % (${#CACHE_SIZES[@]} / 3)))
        timeout_idx=$(((${#IO_TIMEOUTS[@]} * 2 / 3) + RANDOM % (${#IO_TIMEOUTS[@]} / 3)))
        conn_idx=$(((${#CONN_POOLS[@]} * 2 / 3) + RANDOM % (${#CONN_POOLS[@]} / 3)))
    else:
        # Completely random
        buffer_idx=$((RANDOM % ${#BUFFER_SIZES[@]}))
        thread_idx=$((RANDOM % ${#THREAD_POOLS[@]}))
        cache_idx=$((RANDOM % ${#CACHE_SIZES[@]}))
        timeout_idx=$((RANDOM % ${#IO_TIMEOUTS[@]}))
        conn_idx=$((RANDOM % ${#CONN_POOLS[@]}))
    fi
    
    # Handling potential out-of-range issues for small arrays
    buffer_idx=$((buffer_idx < ${#BUFFER_SIZES[@]} ? buffer_idx : ${#BUFFER_SIZES[@]} - 1))
    thread_idx=$((thread_idx < ${#THREAD_POOLS[@]} ? thread_idx : ${#THREAD_POOLS[@]} - 1))
    cache_idx=$((cache_idx < ${#CACHE_SIZES[@]} ? cache_idx : ${#CACHE_SIZES[@]} - 1))
    timeout_idx=$((timeout_idx < ${#IO_TIMEOUTS[@]} ? timeout_idx : ${#IO_TIMEOUTS[@]} - 1))
    conn_idx=$((conn_idx < ${#CONN_POOLS[@]} ? conn_idx : ${#CONN_POOLS[@]} - 1))
    
    buffer=${BUFFER_SIZES[$buffer_idx]}
    threads=${THREAD_POOLS[$thread_idx]}
    cache=${CACHE_SIZES[$cache_idx]}
    timeout=${IO_TIMEOUTS[$timeout_idx]}
    conn=${CONN_POOLS[$conn_idx]}
    
    # Check if this configuration already exists in high load historical data
    if ! check_config_exists $buffer $threads $cache $timeout $conn; then
        # Check if it's already in our new combinations
        is_duplicate=0
        for existing_combo in "${COMBINATIONS[@]}"; do
            if [[ "$existing_combo" == "$buffer $threads $cache $timeout $conn" ]]; then
                is_duplicate=1
                break
            fi
        done
        
        if [ $is_duplicate -eq 0 ]; then
            COMBINATIONS+=("$buffer $threads $cache $timeout $conn")
            echo "Added new HIGH LOAD config: buf=$buffer, threads=$threads, cache=$cache, timeout=$timeout, conn=$conn"
        fi
    fi
    
    attempts=$((attempts + 1))
done

echo "Generated ${#COMBINATIONS[@]} unique HIGH LOAD configurations after $attempts attempts"

if [ ${#COMBINATIONS[@]} -eq 0 ]; then
    echo "No new HIGH LOAD configurations to test. Exiting."
    exit 0
fi

echo "Will test ${#COMBINATIONS[@]} different HIGH LOAD configurations"
echo "This will take approximately $(( (${#COMBINATIONS[@]} * 7) / 60 )) hours $(( (${#COMBINATIONS[@]} * 7) % 60 )) minutes to complete"
echo "Each configuration requires pod restarts and stabilization time"
echo ""

read -p "Continue with HIGH LOAD data collection? (y/n): " confirm
if [[ "$confirm" != "y" ]]; then
  echo "HIGH LOAD data collection cancelled"
  exit 0
fi

echo "Checking if load generators are running..."
# Clean up any existing load generators
for i in {1..5}; do
  kubectl delete pod curl-load-generator-$i --grace-period=0 --force --ignore-not-found
done
sleep 5

# Create multiple load generators for high load
echo "Starting HIGH LOAD generators (5 pods)..."
for i in {1..5}; do
  cat <<EOF | kubectl apply -f -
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
      SERVICE_HOST="teastore-webui"
      echo "Target TeaStore host: \$SERVICE_HOST"
      
      while true; do
        echo "Browsing TeaStore catalog..."
        curl -s -H "uber-trace-id: \$(date +%s):1:0:1" "http://\$SERVICE_HOST/tools.descartes.teastore.webui/category?category=1&page=1" > /dev/null
        sleep 0.2
        
        echo "Viewing product details..."
        curl -s -H "uber-trace-id: \$(date +%s):2:0:1" "http://\$SERVICE_HOST/tools.descartes.teastore.webui/product?id=2" > /dev/null
        sleep 0.2
        
        echo "Login attempt..."
        curl -s -X POST -H "uber-trace-id: \$(date +%s):3:0:1" "http://\$SERVICE_HOST/tools.descartes.teastore.webui/loginAction" -d "username=user&password=password" > /dev/null
        sleep 0.2
        
        echo "Adding product to cart..."
        curl -s -H "uber-trace-id: \$(date +%s):4:0:1" "http://\$SERVICE_HOST/tools.descartes.teastore.webui/cartAction?addToCart=&productid=3" > /dev/null
        sleep 0.2
        
        # Generate more requests for HIGH LOAD
        for j in {1..20}; do
          echo "Making additional request \$j..."
          curl -s -H "uber-trace-id: \$(date +%s):\$j:0:1" "http://\$SERVICE_HOST/tools.descartes.teastore.webui/category?category=\$((\$j % 5 + 1))&page=1" > /dev/null
          sleep 0.1
        done
        
        sleep 0.5
      done
EOF
done

echo "Waiting for HIGH LOAD generators to start..."
sleep 10

for ((i=0; i<${#COMBINATIONS[@]}; i++)); do
  combo=(${COMBINATIONS[$i]})
  buffer=${combo[0]}
  threads=${combo[1]}
  cache=${combo[2]}
  timeout=${combo[3]}
  conn=${combo[4]}
  
  echo ""
  echo "[$((i+1))/${#COMBINATIONS[@]}] Testing HIGH LOAD configuration:"
  echo "  - Buffer size: $buffer bytes"
  echo "  - Thread pool size: $threads"
  echo "  - Cache size: $cache bytes"
  echo "  - I/O timeout: $timeout ms"
  echo "  - Connection pool size: $conn"
  
  cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: teastore-balanced-config
data:
  CATALINA_OPTS: -Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT=$timeout -Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT=$((timeout*10)) -Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE=$buffer -Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE=$threads -Djersey.config.client.connectionPoolSize=$conn -Djersey.config.client.cacheSize=$cache -Xms$((cache/2))k -Xmx${cache}k
  JAEGER_ENDPOINT: http://jaeger-query.observability.svc:14268/api/traces
  JAEGER_REPORTER_LOG_SPANS: "true"
  JAEGER_SAMPLER_PARAM: "1"
  JAEGER_SAMPLER_TYPE: const
  JAEGER_SERVICE_NAME: teastore
  JAVA_OPTS: -Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT=$timeout -Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT=$((timeout*10)) -Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE=$buffer -Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE=$threads -Djersey.config.client.connectionPoolSize=$conn -Djersey.config.client.cacheSize=$cache -Xms$((cache/2))k -Xmx${cache}k -javaagent:/otel/opentelemetry-javaagent.jar
  OTEL_EXPORTER_JAEGER_ENDPOINT: http://jaeger-query.observability.svc:14268/api/traces
  OTEL_SERVICE_NAME: teastore
  OTEL_TRACES_EXPORTER: jaeger
  TEASTORE_BUFFER_SIZE: "$buffer"
  TEASTORE_CACHE_SIZE: "$cache"
  TEASTORE_CONNECTION_POOL_SIZE: "$conn"
  TEASTORE_IO_TIMEOUT: "$timeout"
  TEASTORE_THREAD_POOL_SIZE: "$threads"
EOF
  
  echo "Applied configuration, restarting pods..."
  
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
  
  echo "Waiting 7 minutes for HIGH LOAD metrics to stabilize..."
  sleep_seconds=420
  for ((s=0; s<sleep_seconds; s+=10)); do
    pct=$((s*100/sleep_seconds))
    echo -ne "Progress: $pct% ($s/$sleep_seconds seconds)\r"
    sleep 10
  done
  echo -ne "Progress: 100% (${sleep_seconds}/${sleep_seconds} seconds)\n"
  
  echo "Collecting HIGH LOAD metrics for this configuration..."
  python optimizer/combined_metrics_collector_high.py
  
  echo "HIGH LOAD configuration tested and metrics collected ✓"
  echo "-----------------------------------------"
done

echo ""
echo "HIGH LOAD data collection complete!"
echo "Collected data for ${#COMBINATIONS[@]} different HIGH LOAD configurations"
echo "Ready to run optimization with enriched HIGH LOAD dataset"