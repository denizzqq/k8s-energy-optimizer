import pandas as pd
import numpy as np
import logging
import os
import yaml
import json
from src.models.bayesian_network import EnergyOptimizingBN

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ServiceOptimizer:
    def __init__(self):
        logger.info("Initialized ServiceOptimizer")
        self.bn_model = EnergyOptimizingBN()
        
    def load_data(self):
        """Load historical metrics data"""
        try:
            file_path = "historical_teastore_metrics.csv"
            if not os.path.exists(file_path):
                logger.error(f"Historical metrics file not found: {file_path}")
                logger.error("Please run historical_metrics_collector.py first")
                return None
                
            data = pd.read_csv(file_path)
            logger.info(f"Loaded {len(data)} data points from {file_path}")
            
            # Check if we have energy consumption data
            if 'energy_consumption' not in data.columns:
                logger.error("No energy consumption data found in the metrics file")
                return None
                
            return data
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            return None
    
    def prepare_data_for_bn(self, data):
        """Prepare data for Bayesian Network training"""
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
            
            # Handle any missing columns with defaults
            for param in config_params + metrics:
                if param not in bn_data.columns:
                    if param == 'cpu_usage':
                        bn_data[param] = 0.5  # Default CPU usage
                    elif param == 'memory_usage':
                        bn_data[param] = 1024 * 1024 * 1024  # Default 1GB
                    elif param == 'energy_consumption':
                        bn_data[param] = 0.05  # Default energy
                    else:
                        # Configuration parameters
                        defaults = {
                            'buffer_size': 8192,
                            'thread_pool_size': 4,
                            'cache_size': 1024 * 1024,
                            'io_timeout': 600,
                            'connection_pool_size': 10
                        }
                        bn_data[param] = defaults.get(param, 0)
            
            # Log the data
            logger.info(f"Prepared {len(bn_data)} data points for Bayesian Network")
            
            return bn_data
        except Exception as e:
            logger.error(f"Error preparing data: {e}")
            return None
            
    def train_model(self, data):
        """Train the Bayesian Network model with real data"""
        try:
            logger.info("Training Bayesian Network model with real data")
            self.bn_model.train(data)
            logger.info("Bayesian Network model trained successfully")
            return True
        except Exception as e:
            logger.error(f"Error training Bayesian Network model: {e}")
            return False
    
    def get_optimal_config(self):
        """Get optimal configuration from the Bayesian Network model"""
        try:
            logger.info("Getting optimal configuration from Bayesian Network")
            # Target the lowest energy consumption level
            optimal_config = self.bn_model.predict_optimal_config('energy_consumption_0')
            
            logger.info("Optimal configuration:")
            for param, value in optimal_config.items():
                if param in ['buffer_size', 'cache_size']:
                    if value >= 1024*1024:
                        logger.info(f"  {param}: {value/(1024*1024):.2f} MB")
                    elif value >= 1024:
                        logger.info(f"  {param}: {value/1024:.2f} KB")
                    else:
                        logger.info(f"  {param}: {value:.0f} bytes")
                elif param == 'io_timeout':
                    logger.info(f"  {param}: {value:.0f} ms")
                else:
                    logger.info(f"  {param}: {value:.0f}")
            
            return optimal_config
        except Exception as e:
            logger.error(f"Error getting optimal configuration: {e}")
            return None
    
    def save_recommended_config(self, config):
        """Save recommended configuration to CSV"""
        try:
            config_df = pd.DataFrame([config])
            config_df.to_csv("teastore_recommended_config.csv", index=False)
            logger.info("Saved recommended configuration to teastore_recommended_config.csv")
            return True
        except Exception as e:
            logger.error(f"Error saving recommended configuration: {e}")
            return False

    def create_config_files(self, config):
        """Generate Kubernetes ConfigMap for the optimized configuration"""
        try:
            # Create ConfigMap with recommended configuration
            logger.info("Creating ConfigMap with recommended configuration...")
            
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
                    f"-Xms{int(config['cache_size'])//2}k -Xmx{int(config['cache_size'])}k"
                ),
                # Add the actual numeric values for logging
                "TEASTORE_BUFFER_SIZE": str(int(config['buffer_size'])),
                "TEASTORE_THREAD_POOL_SIZE": str(int(config['thread_pool_size'])),
                "TEASTORE_CACHE_SIZE": str(int(config['cache_size'])),
                "TEASTORE_IO_TIMEOUT": str(int(config['io_timeout'])),
                "TEASTORE_CONNECTION_POOL_SIZE": str(int(config['connection_pool_size']))
            }
            
            # Create ConfigMap YAML
            config_map = {
                "apiVersion": "v1",
                "kind": "ConfigMap",
                "metadata": {
                    "name": "teastore-optimized-config",
                    "namespace": "default"
                },
                "data": env_vars
            }
            
            # Save ConfigMap YAML
            with open("teastore-optimized-config.yaml", "w") as f:
                yaml.dump(config_map, f)
            
            logger.info("ConfigMap YAML file created: teastore-optimized-config.yaml")
            return True
        except Exception as e:
            logger.error(f"Error creating configuration files: {e}")
            return False

    def run(self):
        """Main execution flow"""
        # Load data
        data = self.load_data()
        if data is None:
            return False
            
        # Prepare data for Bayesian Network
        bn_data = self.prepare_data_for_bn(data)
        if bn_data is None:
            return False
            
        # Train model
        if not self.train_model(bn_data):
            return False
            
        # Get optimal configuration
        optimal_config = self.get_optimal_config()
        if optimal_config is None:
            return False
            
        # Save recommended configuration
        if not self.save_recommended_config(optimal_config):
            return False
            
        # Create Kubernetes configuration files
        if not self.create_config_files(optimal_config):
            return False
            
        return True

if __name__ == "__main__":
    optimizer = ServiceOptimizer()
    success = optimizer.run()
    
    if success:
        logger.info("Service optimization completed successfully!")
    else:
        logger.error("Service optimization failed")