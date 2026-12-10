#!/bin/bash

# Run from the repository root so relative paths resolve
cd "$(dirname "$0")/../.." || exit 1

set -e  # Exit on error

echo "========================================================"
echo "TeaStore Energy and Performance Optimization Workflow - HIGH LOAD"
echo "========================================================"

echo "[1/5] Checking if TeaStore is running..."
kubectl get pods -l app=teastore > /dev/null 2>&1
if [ $? -ne 0 ]; then
    echo "Error: TeaStore pods not found. Please ensure TeaStore is deployed."
    exit 1
fi
echo "✓ TeaStore is running."

# Verify service information
echo "Verifying TeaStore services..."
kubectl get svc -l app=teastore
WEBUI_SERVICE="teastore-webui" 
WEBUI_CLUSTER_IP=$(kubectl get svc $WEBUI_SERVICE -o jsonpath='{.spec.clusterIP}')
if [ -z "$WEBUI_CLUSTER_IP" ]; then
    echo "Error: Could not get TeaStore WebUI service IP!"
    exit 1
fi
echo "✓ TeaStore services verified."

echo "[2/5] Checking for existing HIGH LOAD baseline and historical metrics..."
if [ -f "data/high-load/teastore_baseline_high_metrics.csv" ]; then
    echo "✓ HIGH LOAD baseline metrics found."
    echo "Using existing baseline metrics from data/high-load/teastore_baseline_high_metrics.csv"
else
    echo "Error: No HIGH LOAD baseline metrics found."
    echo "Please run scripts/high-load/collect_baseline_high_metrics.sh first or restore your saved metrics files."
    exit 1
fi

if [ -f "data/high-load/teastore_historical_combined_high_metrics.csv" ]; then
    NUM_RECORDS=$(wc -l < "data/high-load/teastore_historical_combined_high_metrics.csv")
    NUM_RECORDS=$((NUM_RECORDS - 1))  # Subtract header row
    echo "✓ HIGH LOAD historical metrics found with $NUM_RECORDS data points."
else
    echo "Error: No HIGH LOAD historical metrics found."
    echo "Please run scripts/high-load/collect_training_data_high.sh first or restore your saved metrics files."
    exit 1
fi

echo "[3/5] Running balanced optimizer to determine optimal configuration for HIGH LOAD..."
echo "This step builds a Bayesian Network model to find optimal configurations."
echo "You can adjust the performance weight (0-1) to prioritize performance vs energy."

read -p "Enter performance weight (0.0-1.0, default 0.3): " perf_weight
if [ -z "$perf_weight" ]; then
    perf_weight=0.3
fi

echo "Running optimizer with performance_weight=$perf_weight for HIGH LOAD scenario"

# Create a modified optimizer/balanced_optimizer_high.py script if it doesn't exist
if [ ! -f "optimizer/balanced_optimizer_high.py" ]; then
    echo "Creating optimizer/balanced_optimizer_high.py script..."
    cat << 'EOF' > optimizer/balanced_optimizer_high.py
import pandas as pd
import numpy as np
import logging
import os
import yaml
import json
import sys

# Add the parent directory to the path to import local modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from bayesian_network import EnergyOptimizingBN
except ImportError:
    # If the module is in the same directory
    from bayesian_network import EnergyOptimizingBN
    
# The following is a mock function to simulate running optimizer/combined_metrics_collector_high.py
def combine_metrics_high():
    """
    Collect combined energy and performance metrics for HIGH LOAD
    """
    try:
        if os.path.exists("data/high-load/teastore_combined_high_metrics.csv"):
            return pd.read_csv("data/high-load/teastore_combined_high_metrics.csv").iloc[0].to_dict()
        else:
            logging.error("No HIGH LOAD combined metrics file found")
            return None
    except Exception as e:
        logging.error(f"Error collecting combined HIGH LOAD metrics: {e}")
        return None

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BalancedOptimizerHigh:
    def __init__(self, performance_weight=0.3):
        """
        Initialize the balanced optimizer for HIGH LOAD scenarios
        
        Args:
            performance_weight: Weight for performance in optimization (0-1)
                                0 = optimize only for energy
                                1 = optimize only for performance
        """
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Initializing BalancedOptimizerHigh with performance_weight={performance_weight}")
        self.performance_weight = performance_weight
        self.energy_weight = 1.0 - performance_weight
        self.bn_model = EnergyOptimizingBN()
        
    def collect_metrics(self):
        """
        Collect combined energy and performance metrics for HIGH LOAD
        """
        try:
            logger.info("Using existing combined HIGH LOAD metrics")
            # Try to use the baseline metrics if combined metrics don't exist
            if os.path.exists("data/high-load/teastore_combined_high_metrics.csv"):
                return pd.read_csv("data/high-load/teastore_combined_high_metrics.csv").iloc[0].to_dict()
            elif os.path.exists("data/high-load/teastore_baseline_high_metrics.csv"):
                logger.info("Using baseline metrics as current metrics")
                return pd.read_csv("data/high-load/teastore_baseline_high_metrics.csv").iloc[0].to_dict()
            else:
                logger.error("No HIGH LOAD metrics files found")
                return None
        except Exception as e:
            logger.error(f"Error collecting combined HIGH LOAD metrics: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
            
    def load_historical_data(self):
        """
        Load historical combined metrics data for HIGH LOAD
        """
        try:
            file_path = "data/high-load/teastore_historical_combined_high_metrics.csv"
            if not os.path.exists(file_path):
                logger.error(f"Historical combined HIGH LOAD metrics file not found: {file_path}")
                return None
                
            data = pd.read_csv(file_path)
            logger.info(f"Loaded {len(data)} rows of historical combined HIGH LOAD metrics data")
            
            # Check if we have both energy and performance metrics
            required_cols = ['energy_consumption', 'avg_response_time_ms', 
                           'buffer_size', 'thread_pool_size', 'cache_size', 
                           'io_timeout', 'connection_pool_size']
            
            missing_cols = [col for col in required_cols if col not in data.columns]
            if missing_cols:
                logger.warning(f"Missing columns in historical data: {missing_cols}")
                # Fill missing columns with defaults
                for col in missing_cols:
                    if col == 'avg_response_time_ms':
                        data[col] = 500  # Default avg response time
                    elif col == 'energy_consumption':
                        data[col] = 0.05  # Default energy consumption
                    else:
                        # Default configuration values
                        defaults = {
                            'buffer_size': 8192,
                            'thread_pool_size': 4,
                            'cache_size': 1048576,
                            'io_timeout': 600,
                            'connection_pool_size': 10
                        }
                        data[col] = defaults.get(col, 0)
            
            return data
        except Exception as e:
            logger.error(f"Error loading historical HIGH LOAD data: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
            
    def prepare_data_for_bn(self, data):
        """
        Prepare combined data for Bayesian Network training
        """
        try:
            # Extract required columns for the Bayesian network
            config_params = [
                'buffer_size', 
                'thread_pool_size', 
                'cache_size', 
                'io_timeout', 
                'connection_pool_size'
            ]
            
            metrics = ['cpu_usage', 'memory_usage', 'energy_consumption']
            
            # Select only the columns needed for the Bayesian Network
            bn_data = data[config_params + metrics].copy()
            
            # Add performance metrics as additional node in the network
            # Improved normalization for response time - ensuring smaller is better (0-1 range)
            if 'avg_response_time_ms' in data.columns:
                max_resp_time = data['avg_response_time_ms'].max()
                min_resp_time = data['avg_response_time_ms'].min()
                
                if max_resp_time > min_resp_time:
                    # Normalize to 0-1 and invert so 0 represents best performance
                    bn_data['normalized_response_time'] = 1 - ((data['avg_response_time_ms'] - min_resp_time) / 
                                                              (max_resp_time - min_resp_time))
                else:
                    bn_data['normalized_response_time'] = 0.5  # All values are equal
            else:
                bn_data['normalized_response_time'] = 0.5  # Default value
            
            # Add error rate directly
            bn_data['error_rate'] = data['error_rate'] if 'error_rate' in data.columns else 0.0
            
            # Add synthetic io_operations column if needed for the Bayesian network
            if 'io_operations' not in bn_data.columns:
                # Create a synthetic feature that combines cache size and IO timeout
                bn_data['io_operations'] = (data['cache_size'] / 1048576) * (600 / data['io_timeout'])
                logger.info("Added synthetic io_operations based on cache size and IO timeout")
            
            # Log the data
            logger.info(f"Prepared {len(bn_data)} data points for Bayesian Network")
            logger.info(f"Columns in prepared data: {bn_data.columns.tolist()}")
            
            return bn_data
        except Exception as e:
            logger.error(f"Error preparing data: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
            
    def train_model(self, data):
        """
        Train the Bayesian Network model with combined data
        """
        try:
            logger.info("Training Bayesian Network model with combined HIGH LOAD energy and performance data")
            self.bn_model.train(data)
            logger.info("Bayesian Network model trained successfully")
            return True
        except Exception as e:
            logger.error(f"Error training Bayesian Network model: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def get_balanced_optimal_config(self):
        """
        Get balanced optimal configuration optimizing both energy and performance
        for HIGH LOAD scenarios
        """
        try:
            self.logger.info("Getting balanced optimal configuration for HIGH LOAD")
            
            # Get the configuration that minimizes energy consumption
            energy_config = self.bn_model.predict_optimal_config('energy_consumption_0')
            self.logger.info(f"Energy-optimized configuration for HIGH LOAD: {energy_config}")
            
            # Get the configuration that minimizes response time
            try:
                # Try to get performance-optimized configuration directly
                perf_config = self.bn_model.predict_optimal_config('normalized_response_time_0')
                self.logger.info(f"Performance-optimized configuration for HIGH LOAD: {perf_config}")
            except Exception as e:
                self.logger.error(f"Error getting performance configuration: {e}")
                # Use a more robust approach - try each possible target for normalized_response_time
                try:
                    # Identify possible states for normalized_response_time
                    if hasattr(self.bn_model, 'discretized_data') and 'normalized_response_time' in self.bn_model.discretized_data.columns:
                        possible_states = self.bn_model.discretized_data['normalized_response_time'].unique()
                        self.logger.info(f"Found normalized_response_time states: {possible_states}")
                        
                        # Try with the first state found
                        if len(possible_states) > 0:
                            perf_config = self.bn_model.predict_optimal_config(possible_states[0])
                            self.logger.info(f"Performance-optimized configuration using {possible_states[0]}: {perf_config}")
                        else:
                            raise ValueError("No states found for normalized_response_time")
                    else:
                        raise ValueError("No discretized data available for normalized_response_time")
                except Exception as sub_e:
                    self.logger.error(f"Error using alternative performance optimization approach: {sub_e}")
                    # Fallback to using a sensible default
                    perf_config = {
                        'buffer_size': 102400,
                        'thread_pool_size': 8,
                        'cache_size': 1048576,
                        'io_timeout': 500,
                        'connection_pool_size': 10
                    }
                    self.logger.info(f"Using fallback performance configuration: {perf_config}")
            
            # Create a balanced configuration based on weights
            balanced_config = {}
            for param in energy_config.keys():
                # Calculate weighted value - prioritize energy over performance
                # We're using a non-linear weighting to emphasize energy more
                energy_weight_factor = 1 - self.performance_weight
                performance_weight_factor = self.performance_weight
                
                balanced_config[param] = (
                    energy_config[param] * energy_weight_factor + 
                    perf_config[param] * performance_weight_factor
                )
                # Round to nearest integer for configuration values
                balanced_config[param] = int(round(balanced_config[param]))
            
            # Ensure values are within reasonable bounds
            # These bounds are based on the typical ranges mentioned in the research paper
            bounds = {
                'buffer_size': (1024, 1024*1024),  # 1KB to 1MB
                'thread_pool_size': (1, 16),       # 1 to 16 threads
                'cache_size': (512*1024, 4*1024*1024),  # 512KB to 4MB
                'io_timeout': (100, 1000),         # 100ms to 1000ms
                'connection_pool_size': (1, 20)    # 1 to 20 connections
            }
            
            # Apply bounds to each parameter
            for param, (min_val, max_val) in bounds.items():
                if param in balanced_config:
                    balanced_config[param] = max(min_val, min(balanced_config[param], max_val))
                    
            self.logger.info("Balanced optimal configuration for HIGH LOAD (after applying bounds):")
            for param, value in balanced_config.items():
                if param in ['buffer_size', 'cache_size']:
                    if value >= 1024*1024:
                        self.logger.info(f"  {param}: {value/(1024*1024):.2f} MB")
                    elif value >= 1024:
                        self.logger.info(f"  {param}: {value/1024:.2f} KB")
                    else:
                        self.logger.info(f"  {param}: {value:.0f} bytes")
                elif param == 'io_timeout':
                    self.logger.info(f"  {param}: {value:.0f} ms")
                else:
                    self.logger.info(f"  {param}: {value:.0f}")
            
            # Evaluate the balanced configuration
            energy_level = self.bn_model.evaluate_config(balanced_config)
            self.logger.info(f"Predicted energy consumption level for HIGH LOAD: {energy_level}")
            
            return balanced_config
        except Exception as e:
            self.logger.error(f"Error getting balanced optimal configuration for HIGH LOAD: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    def save_recommended_config(self, config):
        """
        Save recommended HIGH LOAD configuration to CSV
        """
        try:
            config_df = pd.DataFrame([config])
            config_df.to_csv("data/high-load/teastore_recommended_high_config.csv", index=False)
            logger.info("Saved balanced recommended HIGH LOAD configuration to data/high-load/teastore_recommended_high_config.csv")
            return True
        except Exception as e:
            logger.error(f"Error saving recommended HIGH LOAD configuration: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def create_config_files(self, config):
        """
        Generate Kubernetes ConfigMap for the optimized HIGH LOAD configuration
        """
        try:
            # Create ConfigMap with recommended configuration
            logger.info("Creating ConfigMap with balanced recommended HIGH LOAD configuration...")
            
            env_vars = {
                # Format values for environment variables
                "CATALINA_OPTS": (
                    f"-Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT={int(config['io_timeout'])} "
                    f"-Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT={int(config['io_timeout'])*10} "
                    f"-Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE={int(config['buffer_size'])} "
                    f"-Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE={int(config['thread_pool_size'])} "
                    f"-Djersey.config.client.connectionPoolSize={int(config['connection_pool_size'])} "
                    f"-Djersey.config.client.cacheSize={int(config['cache_size'])} "
                    f"-Xms{int(config['cache_size'])//2}k -Xmx{int(config['cache_size'])}k"
                ),
                # Same values for JAVA_OPTS
                "JAVA_OPTS": (
                    f"-Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT={int(config['io_timeout'])} "
                    f"-Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT={int(config['io_timeout'])*10} "
                    f"-Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE={int(config['buffer_size'])} "
                    f"-Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE={int(config['thread_pool_size'])} "
                    f"-Djersey.config.client.connectionPoolSize={int(config['connection_pool_size'])} "
                    f"-Djersey.config.client.cacheSize={int(config['cache_size'])} "
                    f"-Xms{int(config['cache_size'])//2}k -Xmx{int(config['cache_size'])}k "
                    f"-javaagent:/otel/opentelemetry-javaagent.jar" # Keep the Jaeger agent
                ),
                # Add the actual numeric values for logging and direct environment variable usage
                "TEASTORE_BUFFER_SIZE": str(int(config['buffer_size'])),
                "TEASTORE_THREAD_POOL_SIZE": str(int(config['thread_pool_size'])),
                "TEASTORE_CACHE_SIZE": str(int(config['cache_size'])),
                "TEASTORE_IO_TIMEOUT": str(int(config['io_timeout'])),
                "TEASTORE_CONNECTION_POOL_SIZE": str(int(config['connection_pool_size'])),
                
                # Jaeger configuration
                "JAEGER_SERVICE_NAME": "teastore",
                "JAEGER_SAMPLER_TYPE": "const",
                "JAEGER_SAMPLER_PARAM": "1",
                "JAEGER_ENDPOINT": "http://jaeger-query.observability.svc:14268/api/traces",
                "JAEGER_REPORTER_LOG_SPANS": "true",
                "OTEL_TRACES_EXPORTER": "jaeger",
                "OTEL_EXPORTER_JAEGER_ENDPOINT": "http://jaeger-query.observability.svc:14268/api/traces",
                "OTEL_SERVICE_NAME": "teastore"
            }
            
            # Create ConfigMap YAML
            config_map = {
                "apiVersion": "v1",
                "kind": "ConfigMap",
                "metadata": {
                    "name": "teastore-high-load-config",
                    "namespace": "default"
                },
                "data": env_vars
            }
            
            # Save ConfigMap YAML
            with open("k8s/teastore-high-load-config.yaml", "w") as f:
                yaml.dump(config_map, f)
            
            logger.info("HIGH LOAD ConfigMap YAML file created: k8s/teastore-high-load-config.yaml")
            logger.info("To apply HIGH LOAD configuration, run: kubectl apply -f k8s/teastore-high-load-config.yaml")
            
            return True
        except Exception as e:
            logger.error(f"Error creating HIGH LOAD configuration files: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def run(self):
        """Main execution flow for HIGH LOAD optimization"""
        # Step 1: Use existing metrics data instead of collecting new data
        combined_metrics = self.collect_metrics()
        if combined_metrics is None:
            logger.error("Failed to load existing HIGH LOAD metrics")
            return False
            
        # Step 2: Load historical HIGH LOAD data
        historical_data = self.load_historical_data()
        if historical_data is None:
            logger.error("Failed to load historical HIGH LOAD data")
            return False
            
        # Step 3: Prepare data for Bayesian Network
        bn_data = self.prepare_data_for_bn(historical_data)
        if bn_data is None:
            logger.error("Failed to prepare HIGH LOAD data for Bayesian Network")
            return False
            
        # Step 4: Train model
        if not self.train_model(bn_data):
            logger.error("Failed to train HIGH LOAD model")
            return False
            
        # Step 5: Get balanced optimal configuration for HIGH LOAD
        optimal_config = self.get_balanced_optimal_config()
        if optimal_config is None:
            logger.error("Failed to get optimal HIGH LOAD configuration")
            return False
            
        # Step 6: Save recommended configuration
        if not self.save_recommended_config(optimal_config):
            logger.error("Failed to save recommended HIGH LOAD configuration")
            return False
            
        # Step 7: Create Kubernetes configuration files
        if not self.create_config_files(optimal_config):
            logger.error("Failed to create HIGH LOAD configuration files")
            return False
            
        logger.info("Balanced HIGH LOAD optimization completed successfully!")
        return True


if __name__ == "__main__":
    # Add code to handle command line arguments for performance weight
    import argparse
    
    parser = argparse.ArgumentParser(description='Balanced optimization for energy and performance in HIGH LOAD scenarios')
    parser.add_argument('--performance-weight', type=float, default=0.3,
                        help='Weight for performance in optimization (0-1)')
    args = parser.parse_args()
    
    # Run the balanced HIGH LOAD optimizer
    optimizer = BalancedOptimizerHigh(performance_weight=args.performance_weight)
    success = optimizer.run()
    
    if success:
        logger.info(f"Balanced HIGH LOAD optimization completed successfully with performance_weight={args.performance_weight}")
    else:
        logger.error("Balanced HIGH LOAD optimization failed")
EOF
fi

python -X faulthandler optimizer/balanced_optimizer_high.py --performance-weight $perf_weight
exit_code=$?

if [ $exit_code -ne 0 ]; then
    echo "Error: Failed to run balanced HIGH LOAD optimizer (exit code: $exit_code)."
    exit 1
fi

echo "✓ Optimal HIGH LOAD configuration generated."

echo "[4/5] Applying optimal HIGH LOAD configuration and collecting new metrics..."
echo "This step applies the new HIGH LOAD configuration to TeaStore and measures the impact."

# Create the scripts/high-load/fix_and_run_all_high.sh script if it doesn't exist
if [ ! -f "scripts/high-load/fix_and_run_all_high.sh" ]; then
    echo "Creating scripts/high-load/fix_and_run_all_high.sh script..."
    cat << 'EOF' > scripts/high-load/fix_and_run_all_high.sh
#!/bin/bash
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
EOF

    # Make the script executable
    chmod +x scripts/high-load/fix_and_run_all_high.sh
fi

# Now create a proper visualization script that uses actual collected metrics
cat << 'EOFVIS' > optimizer/visualize_high.py
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os
import logging
from datetime import datetime

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def create_visualization():
    """Create visualization comparing original and optimized HIGH LOAD configurations"""
    try:
        # Check if we have baseline metrics for HIGH LOAD
        if not os.path.exists("data/high-load/teastore_baseline_high_metrics.csv"):
            logger.warning("No dedicated HIGH LOAD baseline metrics file found, looking for historical data")
            
            if not os.path.exists("data/high-load/teastore_historical_combined_high_metrics.csv"):
                logger.error("No historical HIGH LOAD metrics found either")
                return False
                
            # Use first entry in historical data as baseline
            historical_df = pd.read_csv("data/high-load/teastore_historical_combined_high_metrics.csv")
            if len(historical_df) < 1:
                logger.error("Historical HIGH LOAD data file is empty")
                return False
                
            baseline = historical_df.iloc[0]
            logger.info("Using first entry in historical HIGH LOAD data as baseline")
        else:
            # Load baseline metrics from dedicated file
            baseline_df = pd.read_csv("data/high-load/teastore_baseline_high_metrics.csv")
            if baseline_df.empty:
                logger.error("HIGH LOAD baseline metrics file is empty")
                return False
                
            baseline = baseline_df.iloc[0]
            logger.info("Using dedicated HIGH LOAD baseline metrics file")
            
        # Check for recently collected metrics after optimization
        if os.path.exists("data/high-load/teastore_combined_high_metrics.csv"):
            # Use the most recently collected metrics for optimization result
            optimized_df = pd.read_csv("data/high-load/teastore_combined_high_metrics.csv")
            if optimized_df.empty:
                logger.error("Optimized HIGH LOAD metrics file is empty")
                return False
                
            optimized = optimized_df.iloc[0]
            logger.info("Using most recent metrics collection for optimized HIGH LOAD configuration")
        else:
            # Fall back to using the last entry in historical data
            if not os.path.exists("data/high-load/teastore_historical_combined_high_metrics.csv"):
                logger.error("No historical HIGH LOAD metrics found for optimization comparison")
                return False
                
            historical_df = pd.read_csv("data/high-load/teastore_historical_combined_high_metrics.csv")
            if len(historical_df) < 2:
                logger.error("Not enough historical HIGH LOAD data points for comparison")
                return False
                
            optimized = historical_df.iloc[-1]
            logger.info("Using last entry in historical HIGH LOAD data for optimized configuration")
            
        # Print comparison details to console
        print("\n" + "="*80)
        print("HIGH LOAD CONFIGURATION COMPARISON (ORIGINAL VALUES)")
        print("="*80)
        print(f"{'Parameter':<20} {'Baseline':<15} {'Optimized':<15} {'Change':<15} {'% Change':<15}")
        print("-"*80)
        
        config_params = ['buffer_size', 'thread_pool_size', 'cache_size', 
                        'io_timeout', 'connection_pool_size']
        
        for param in config_params:
            baseline_val = baseline[param]
            optimized_val = optimized[param]
            
            if baseline_val > 0:
                change = optimized_val - baseline_val
                percent_change = (change / baseline_val) * 100
                print(f"{param:<20} {baseline_val:<15.2f} {optimized_val:<15.2f} {change:<+15.2f} {percent_change:<+15.2f}%")
            else:
                print(f"{param:<20} {baseline_val:<15.2f} {optimized_val:<15.2f} {'-':<15} {'-':<15}")
        
        print("-"*80)
        print("HIGH LOAD PERFORMANCE AND ENERGY METRICS")
        print("-"*80)
        
        energy_baseline = baseline['energy_consumption']
        energy_optimized = optimized['energy_consumption']
        energy_change = energy_optimized - energy_baseline
        
        if energy_baseline > 0:
            energy_percent = (energy_change / energy_baseline) * 100
        else:
            energy_percent = 0
            
        print(f"{'Energy Consumption':<20} {energy_baseline:<15.2f} {energy_optimized:<15.2f} " + 
              f"{energy_change:<+15.2f} {energy_percent:<+15.2f}%")
        
        rt_baseline = baseline['avg_response_time_ms']
        rt_optimized = optimized['avg_response_time_ms']
        rt_change = rt_optimized - rt_baseline
        
        if rt_baseline > 0:
            rt_percent = (rt_change / rt_baseline) * 100
        else:
            rt_percent = 0
            
        print(f"{'Response Time (ms)':<20} {rt_baseline:<15.2f} {rt_optimized:<15.2f} " + 
              f"{rt_change:<+15.2f} {rt_percent:<+15.2f}%")
        
        print("="*80)
        
        # Calculate improvement percentage for energy
        if energy_baseline > 0:
            improvement = ((energy_baseline - energy_optimized) / energy_baseline) * 100
        else:
            improvement = 0
        
        # Create figure with two subplots
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))
        
        # Plot 1: Energy consumption comparison
        labels = ['Baseline', 'Optimized']
        energy_values = [energy_baseline, energy_optimized]
            
        ax1.bar(labels, energy_values, color='steelblue')
        ax1.set_ylabel('Energy Consumption (joules/s)')
        ax1.set_title(f'HIGH LOAD Energy Consumption (joules/s)\nImprovement: {improvement:.2f}%')
        
        # Add values on top of bars
        for i, v in enumerate(energy_values):
            ax1.text(i, v + 0.01*max(energy_values), f'{v:.2f}', ha='center')
        
        # Plot a bar chart comparing configurations
        x = np.arange(len(config_params))
        width = 0.35
        
        # Get values from baseline and optimized configs
        baseline_values = [baseline[param] for param in config_params]
        optimized_values = [optimized[param] for param in config_params]
        
        # Normalize values for better visualization
        max_values = {}
        for param in config_params:
            max_values[param] = max(baseline[param], optimized[param], 1)  # Ensure non-zero
        
        baseline_normalized = [baseline[param] / max_values[param] for param in config_params]
        optimized_normalized = [optimized[param] / max_values[param] for param in config_params]
        
        # Create the bar chart
        ax2.bar(x - width/2, baseline_normalized, width, label='Baseline', color='blue', alpha=0.6)
        ax2.bar(x + width/2, optimized_normalized, width, label='Optimized', color='red', alpha=0.6)
        
        # Add labels and title
        ax2.set_xticks(x)
        ax2.set_xticklabels(config_params, rotation=45, ha='right')
        ax2.set_ylim(0, 1.2)
        ax2.set_title('HIGH LOAD Configuration Comparison\n(Normalized Values)')
        ax2.legend()
        
        plt.tight_layout()
        plt.savefig('results/energy_optimization_high_comparison.png', dpi=300)
        logger.info("HIGH LOAD visualization saved to results/energy_optimization_high_comparison.png")
        
        # Also save a text report
        with open('results/optimization_report_high.txt', 'w') as f:
            f.write("TeaStore Energy Optimization Report - HIGH LOAD\n")
            f.write("=================================\n\n")
            f.write(f"Energy Consumption Improvement: {improvement:.2f}%\n")
            f.write(f"Baseline Energy: {energy_baseline:.4f} joules/s\n")
            f.write(f"Optimized Energy: {energy_optimized:.4f} joules/s\n\n")
            
            f.write("Configuration Changes:\n")
            f.write("-----------------------\n")
            for param in config_params:
                f.write(f"{param}: {baseline[param]} → {optimized[param]} ")
                
                if baseline[param] > 0:
                    change = ((optimized[param] - baseline[param]) / baseline[param]) * 100
                    f.write(f"({change:+.2f}%)\n")
                else:
                    f.write("(N/A)\n")
                    
            f.write("\nPerformance Metrics:\n")
            f.write("-------------------\n")
            f.write(f"Baseline Response Time: {baseline['avg_response_time_ms']:.2f} ms\n")
            f.write(f"Optimized Response Time: {optimized['avg_response_time_ms']:.2f} ms\n")
            if baseline['avg_response_time_ms'] > 0:
                perf_change = ((optimized['avg_response_time_ms'] - baseline['avg_response_time_ms']) / 
                              baseline['avg_response_time_ms']) * 100
                f.write(f"Response Time Change: {perf_change:+.2f}%\n")
                
            # Add timestamp to report
            f.write(f"\nReport generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            
        logger.info("HIGH LOAD report saved to results/optimization_report_high.txt")
        return True
        
    except Exception as e:
        logger.error(f"Error creating HIGH LOAD visualization: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

if __name__ == "__main__":
    logger.info("Creating HIGH LOAD energy optimization visualization")
    success = create_visualization()
    
    if success:
        logger.info("HIGH LOAD visualization completed successfully")
    else:
        logger.error("Failed to create HIGH LOAD visualization")
EOFVIS

# Make sure the scripts/high-load/fix_and_run_all_high.sh script is executable
chmod +x scripts/high-load/fix_and_run_all_high.sh

# Now actually run the script to apply the high load configuration and collect metrics
bash scripts/high-load/fix_and_run_all_high.sh
if [ $? -ne 0 ]; then
    echo "Error: Failed to apply HIGH LOAD configuration and collect new metrics."
    exit 1
fi
echo "✓ HIGH LOAD configuration applied and new metrics collected."

echo "[5/5] Visualizing HIGH LOAD optimization results..."
python optimizer/visualize_high.py

echo "HIGH LOAD optimization process complete!"
echo "========================================================"
echo "HIGH LOAD RESULTS SUMMARY"
echo "========================================================"

if [ -f "results/optimization_report_high.txt" ]; then
    cat results/optimization_report_high.txt
else
    echo "No detailed HIGH LOAD report found. Check logs for more information."
fi

echo ""
echo "HIGH LOAD energy consumption visualization saved to results/energy_optimization_high_comparison.png"
echo ""
echo "NEXT STEPS:"
echo "1. Review the HIGH LOAD optimization results."
echo "2. The HIGH LOAD generators are still running to provide consistent traffic."
echo "   To stop them, run: kubectl delete pod -l app=curl-load-generator"
echo "3. If you're satisfied with the results, keep the new HIGH LOAD configuration."
echo "   If not, you can try again with a different performance weight."
echo ""
echo "For more information, see the TeaStore Energy Optimization documentation."
echo "========================================================"