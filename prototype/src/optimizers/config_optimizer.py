from typing import Dict, Any
import logging
from ..models.bayesian_network import EnergyOptimizingBN

class ConfigurationOptimizer:
    def __init__(self, bn_model: EnergyOptimizingBN):
        """
        Initialize configuration optimizer.
        
        Args:
            bn_model: Trained Bayesian Network model
        """
        self.bn_model = bn_model
        self.logger = logging.getLogger(__name__)

    def optimize_service_config(self, service_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate optimized configuration based on service metrics.
        
        Args:
            service_metrics: Dictionary containing service metrics
            
        Returns:
            Dictionary containing optimized configuration parameters
        """
        try:
            # Train/update model with new metrics
            self.bn_model.train(service_metrics)
            
            # Get optimal configuration
            optimal_config = self.bn_model.predict_optimal_config('energy_consumption_0')
            
            # Validate configuration
            self._validate_configuration(optimal_config)
            
            return optimal_config
            
        except Exception as e:
            self.logger.error(f"Error optimizing configuration: {str(e)}")
            raise

    def _validate_configuration(self, config: Dict[str, Any]) -> None:
        """
        Validate configuration parameters are within acceptable ranges.
        
        Args:
            config: Dictionary containing configuration parameters
        """
        # Define parameter constraints
        constraints = {
            'buffer_size': (1024, 1024*1024),  # 1KB to 1MB
            'thread_pool_size': (1, 100),
            'cache_size': (1024*1024, 1024*1024*1024),  # 1MB to 1GB
            'io_timeout': (1000, 60000),  # 1s to 60s
            'connection_pool_size': (1, 1000)
        }
        
        for param, (min_val, max_val) in constraints.items():
            if param in config:
                if not min_val <= config[param] <= max_val:
                    raise ValueError(
                        f"Parameter {param} value {config[param]} outside valid range "
                        f"[{min_val}, {max_val}]"
                    )
