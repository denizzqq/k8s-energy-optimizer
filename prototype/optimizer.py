import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from src.models.bayesian_network import EnergyOptimizingBN
from src.collectors.prometheus_client import PrometheusClient
#from src.collectors.kepler_collector import KeplerCollector
from src.models.metric_processor import MetricProcessor

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def collect_teastore_metrics(prometheus_url, namespace="default"):
    """
    Collect metrics specifically for TeaStore application from both Prometheus and Kepler
    """
    try:
        # Initialize collectors
        prometheus_client = PrometheusClient(prometheus_url)
        #kepler_collector = KeplerCollector(namespace)
        
        logger.info(f"Collecting metrics from Prometheus at {prometheus_url}")
        
        # Collect CPU and memory metrics from Prometheus
        metrics = prometheus_client.collect_service_metrics(
            service_name="teastore",
            time_window=3600  # 1 hour of historical data
        )
        
        logger.info(f"Collected basic metrics: {list(metrics.keys())}")
        
        # Try to collect energy metrics from Kepler if available
        try:
            # Query for energy metrics from Kepler via Prometheus
            energy_query = 'kepler_container_joules_total{pod_name=~"teastore.*"}'
            energy_metrics = prometheus_client.collect_custom_metrics(
                query=energy_query,
                time_window=3600
            )
            
            if energy_metrics:
                logger.info(f"Collected energy metrics: {list(energy_metrics.keys())}")
                # Add energy metrics to the combined metrics
                metrics['energy_consumption'] = next(iter(energy_metrics.values()), [])
            else:
                logger.warning("No energy metrics found from Kepler")
        except Exception as e:
            logger.error(f"Error collecting energy metrics: {str(e)}")
        
        # Create a DataFrame with consistent length
        # Find the minimum length across all metrics to ensure consistency
        lengths = [len(v) for v in metrics.values() if isinstance(v, list)]
        if not lengths:
            raise ValueError("No valid metrics collected")
        
        min_length = min(lengths)
        logger.info(f"Minimum length of metrics: {min_length}")
        
        # Trim lists to minimum length and create DataFrame
        clean_metrics = {}
        for key, values in metrics.items():
            if isinstance(values, list) and len(values) > 0:
                clean_metrics[key] = values[:min_length]
        
        return pd.DataFrame(clean_metrics)
        
    except Exception as e:
        logger.error(f"Error in collect_teastore_metrics: {str(e)}")
        raise

def add_synthetic_config_parameters(metrics_df):
    """
    Add synthetic configuration parameters for training purposes
    In a real scenario, these would be collected from actual configuration changes
    """
    # Get the number of data points
    n = len(metrics_df)
    
    # Add synthetic configuration parameters with random values
    # These configurations should match the ones defined in your Bayesian Network
    metrics_df['buffer_size'] = np.random.randint(1024, 1024*1024, size=n)
    metrics_df['thread_pool_size'] = np.random.randint(1, 16, size=n)
    metrics_df['cache_size'] = np.random.randint(512*1024, 4*1024*1024, size=n)
    metrics_df['io_timeout'] = np.random.randint(100, 1000, size=n)
    metrics_df['connection_pool_size'] = np.random.randint(1, 20, size=n)
    
    return metrics_df

def denormalize_recommendations(normalized_config):
    """Convert normalized 0-1 values to actual configuration values"""
    actual_config = {}
    
    # Define min and max ranges for each parameter
    ranges = {
        'buffer_size': (1024, 1024*1024),  # 1KB to 1MB
        'thread_pool_size': (1, 16),       # 1 to 16 threads
        'cache_size': (512*1024, 4*1024*1024),  # 512KB to 4MB
        'io_timeout': (100, 1000),         # 100ms to 1000ms
        'connection_pool_size': (1, 20)    # 1 to 20 connections
    }
    
    # Convert each normalized value to its actual range
    for param, norm_value in normalized_config.items():
        if param in ranges:
            min_val, max_val = ranges[param]
            actual_value = min_val + norm_value * (max_val - min_val)
            
            # Round to integers for certain parameters
            if param in ['thread_pool_size', 'connection_pool_size']:
                actual_value = round(actual_value)
            else:
                actual_value = round(actual_value)
                
            actual_config[param] = actual_value
        else:
            actual_config[param] = norm_value  # Keep as is if no range defined
    
    return actual_config

def main():
    # Prometheus URL
    prometheus_url = "http://localhost:9090"
    
    try:
        # 1. Collect metrics
        logger.info("Step 1: Collecting TeaStore metrics...")
        metrics_data = collect_teastore_metrics(prometheus_url)
        
        # If we don't have energy consumption metrics yet, add synthetic ones for testing
        if 'energy_consumption' not in metrics_data.columns:
            logger.warning("No energy consumption metrics found, adding synthetic ones")
            # Create synthetic energy consumption data correlated with CPU and memory usage
            cpu_values = metrics_data.get('cpu_usage', np.zeros(len(metrics_data)))
            memory_values = metrics_data.get('memory_usage', np.zeros(len(metrics_data)))
            
            # Simple model: energy ~ cpu * 0.7 + memory * 0.3 + noise
            if isinstance(cpu_values, list) and isinstance(memory_values, list):
                cpu_values = np.array(cpu_values)
                memory_values = np.array(memory_values)
            
            metrics_data['energy_consumption'] = (
                0.7 * cpu_values + 
                0.3 * memory_values + 
                np.random.normal(0, 0.1, size=len(metrics_data))
            )
        
        # 2. Add configuration parameters (in a real scenario, these would be actual configurations)
        logger.info("Step 2: Adding configuration parameters...")
        metrics_data = add_synthetic_config_parameters(metrics_data)
        
        # Log the collected data
        logger.info(f"Collected data shape: {metrics_data.shape}")
        logger.info(f"Columns: {metrics_data.columns.tolist()}")
        
        # 3. Initialize the Bayesian Network model
        logger.info("Step 3: Initializing Bayesian Network model...")
        bn_model = EnergyOptimizingBN()
        
        # 4. Process metrics
        logger.info("Step 4: Processing metrics...")
        processor = MetricProcessor()
        processed_data = processor.preprocess_metrics(metrics_data)
        
        # 5. Train the model
        logger.info("Step 5: Training the model...")
        bn_model.train(processed_data)
        
        # 6. Get optimal configuration focusing on lowest energy consumption
        logger.info("Step 6: Generating configuration recommendations...")
        optimal_config = bn_model.predict_optimal_config(target_energy_level='energy_consumption_0')

        # Convert normalized values to actual configuration values
        actual_config = denormalize_recommendations(optimal_config)

        print("\nRecommended Configuration:")
        for param, value in optimal_config.items():
            print(f"{param}: {value}")

        print("\nActual Configuration Values:")
        for param, value in actual_config.items():
            # Format buffer_size and cache_size in KB or MB for readability
            if param in ['buffer_size', 'cache_size']:
                if value >= 1024*1024:
                    print(f"{param}: {value/(1024*1024):.2f} MB")
                else:
                    print(f"{param}: {value/1024:.2f} KB")
            elif param == 'io_timeout':
                print(f"{param}: {value} ms")
            else:
                print(f"{param}: {value}")
        
        # 7. Evaluate the configuration
        config_evaluation = bn_model.evaluate_config(optimal_config)
        print("\nConfiguration Evaluation:")
        print(f"Estimated Energy Consumption Level: {config_evaluation}")
        
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()