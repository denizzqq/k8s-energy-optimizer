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
