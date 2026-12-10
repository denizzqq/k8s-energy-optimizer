import pandas as pd
import numpy as np
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def generate_synthetic_data():
    """Generate synthetic data based on baseline metrics"""
    try:
        # Load baseline metrics
        try:
            baseline = pd.read_csv("teastore_after_metrics.csv")
            logger.info(f"Loaded baseline metrics: {baseline.iloc[0].to_dict()}")
        except FileNotFoundError:
            logger.error("Baseline metrics file not found. Please run collect_baseline.py first.")
            return
        
        # Extract baseline values
        baseline_metrics = baseline.iloc[0].to_dict()
        
        # Configuration ranges
        config_ranges = {
            'buffer_size': [4096, 8192, 16384],                   # 4KB, 8KB, 16KB
            'thread_pool_size': [4, 8, 12],                       # 4, 8, 12 threads
            'cache_size': [262144, 524288, 1048576],              # 256KB, 512KB, 1MB
            'io_timeout': [200, 400, 600],                        # 200ms, 400ms, 600ms
            'connection_pool_size': [5, 10, 15]                   # 5, 10, 15 connections
        }
        
        # Generate all combinations of configurations
        import itertools
        configs = []
        for values in itertools.product(*config_ranges.values()):
            config = dict(zip(config_ranges.keys(), values))
            configs.append(config)
        
        logger.info(f"Generated {len(configs)} configuration combinations")
        
        # Create synthetic data with realistic metrics
        synthetic_data = []
        
        # Use baseline for the first entry (real data)
        synthetic_data.append(baseline_metrics)
        
        # Generate synthetic metrics for other configurations
        for i, config in enumerate(configs):
            # Skip baseline config which we already have
            if (config['buffer_size'] == baseline_metrics['buffer_size'] and
                config['thread_pool_size'] == baseline_metrics['thread_pool_size'] and
                config['cache_size'] == baseline_metrics['cache_size'] and
                config['io_timeout'] == baseline_metrics['io_timeout'] and
                config['connection_pool_size'] == baseline_metrics['connection_pool_size']):
                continue
            
            # Create entry with this configuration
            entry = config.copy()
            
            # Synthetic model: how configuration affects metrics
            # These are simplified models based on general principles
            
            # CPU usage model:
            # - Higher thread_pool_size increases CPU
            # - Higher connection_pool_size increases CPU
            cpu_factor = 1.0
            cpu_factor *= 0.8 + 0.4 * (config['thread_pool_size'] / 12)      # Higher threads = higher CPU
            cpu_factor *= 0.9 + 0.2 * (config['connection_pool_size'] / 15)  # Higher connections = higher CPU
            
            # Memory usage model:
            # - Higher buffer_size increases memory
            # - Higher cache_size increases memory
            memory_factor = 1.0
            memory_factor *= 0.9 + 0.2 * (config['buffer_size'] / 16384)     # Higher buffer = higher memory
            memory_factor *= 0.7 + 0.6 * (config['cache_size'] / 1048576)    # Higher cache = higher memory
            
            # Energy consumption model:
            # - Combination of CPU and memory effects
            # - Optimal values in the middle tend to be more efficient
            energy_factor = 1.0
            energy_factor *= 0.8 + 0.4 * (config['thread_pool_size'] / 12)   # Higher threads = higher energy
            
            # Buffer size sweet spot (medium values are most efficient)
            buffer_efficiency = 1.0 - 0.1 * abs((config['buffer_size'] - 8192) / 8192)
            energy_factor *= buffer_efficiency
            
            # Cache size sweet spot (medium values are most efficient)
            cache_efficiency = 1.0 - 0.1 * abs((config['cache_size'] - 524288) / 524288)
            energy_factor *= cache_efficiency
            
            # IO timeout sweet spot (medium values are most efficient)
            timeout_efficiency = 1.0 - 0.05 * abs((config['io_timeout'] - 400) / 200)
            energy_factor *= timeout_efficiency
            
            # Add some randomness for realism
            random_factor_cpu = np.random.uniform(0.95, 1.05)
            random_factor_memory = np.random.uniform(0.95, 1.05)
            random_factor_energy = np.random.uniform(0.95, 1.05)
            
            # Calculate synthetic metrics
            entry['cpu_usage'] = baseline_metrics['cpu_usage'] * cpu_factor * random_factor_cpu
            entry['memory_usage'] = baseline_metrics['memory_usage'] * memory_factor * random_factor_memory
            entry['energy_consumption'] = baseline_metrics['energy_consumption'] * energy_factor * random_factor_energy
            
            entry['config_id'] = f"synthetic_{i+1}"
            synthetic_data.append(entry)
        
        # Convert to DataFrame
        df = pd.DataFrame(synthetic_data)
        
        # Save to CSV
        df.to_csv("teastore_synthetic_data.csv", index=False)
        logger.info(f"Saved {len(df)} synthetic data points to teastore_synthetic_data.csv")
        
        return df
    except Exception as e:
        logger.error(f"Error generating synthetic data: {e}", exc_info=True)
        return None

if __name__ == "__main__":
    generate_synthetic_data()