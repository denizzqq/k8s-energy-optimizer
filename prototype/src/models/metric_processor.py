import pandas as pd
import numpy as np
import logging
from typing import Dict, Any

class MetricProcessor:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Define the metrics we expect to have
        self.required_metrics = [
            'buffer_size', 
            'thread_pool_size', 
            'cache_size',
            'io_timeout', 
            'connection_pool_size', 
            'memory_usage',
            'cpu_usage', 
            'energy_consumption'
        ]

    def preprocess_metrics(self, raw_metrics: pd.DataFrame) -> pd.DataFrame:
        """
        Preprocess raw metrics from collectors into a format suitable for the Bayesian Network.
        
        Args:
            raw_metrics: DataFrame containing the raw metrics
            
        Returns:
            DataFrame with preprocessed metrics
        """
        self.logger.info("Preprocessing raw metrics")
        
        # Log what we received
        self.logger.info(f"Raw metrics shape: {raw_metrics.shape}")
        self.logger.info(f"Raw metrics columns: {raw_metrics.columns.tolist()}")
        
        # Check which required metrics are missing
        missing_metrics = [metric for metric in self.required_metrics 
                          if metric not in raw_metrics.columns]
        
        if missing_metrics:
            self.logger.warning(f"Missing required metrics: {missing_metrics}")
        
        # Create a copy of the input data
        processed_data = raw_metrics.copy()
        
        # Handle any missing columns by filling them with default values
        for metric in self.required_metrics:
            if metric not in processed_data.columns:
                self.logger.warning(f"Adding default values for missing metric: {metric}")
                
                # Add default values based on the metric type
                if metric == 'buffer_size':
                    processed_data[metric] = np.random.randint(1024, 1024*1024, size=len(processed_data))
                elif metric == 'thread_pool_size':
                    processed_data[metric] = np.random.randint(1, 16, size=len(processed_data))
                elif metric == 'cache_size':
                    processed_data[metric] = np.random.randint(512*1024, 4*1024*1024, size=len(processed_data))
                elif metric == 'io_timeout':
                    processed_data[metric] = np.random.randint(100, 1000, size=len(processed_data))
                elif metric == 'connection_pool_size':
                    processed_data[metric] = np.random.randint(1, 20, size=len(processed_data))
                elif metric == 'energy_consumption':
                    # Create synthetic energy consumption correlated with CPU and memory if available
                    cpu_values = processed_data.get('cpu_usage', np.random.rand(len(processed_data)))
                    memory_values = processed_data.get('memory_usage', np.random.rand(len(processed_data)))
                    processed_data[metric] = 0.7 * cpu_values + 0.3 * memory_values + np.random.normal(0, 0.1, size=len(processed_data))
                else:
                    # For other metrics, use random values between 0 and 1
                    processed_data[metric] = np.random.rand(len(processed_data))
        
        # Normalize all metrics to 0-1 range
        for column in processed_data.columns:
            processed_data[column] = self._normalize_metric(processed_data[column].values)
        
        self.logger.info(f"Preprocessed data shape: {processed_data.shape}")
        return processed_data

    def _normalize_metric(self, values: np.ndarray) -> np.ndarray:
        """
        Normalize metric values to a 0-1 range
        
        Args:
            values: Array of metric values
            
        Returns:
            Normalized values between 0 and 1
        """
        if len(values) == 0:
            return values
            
        min_val = np.min(values)
        max_val = np.max(values)
        
        # If min and max are the same, return array of 0.5
        if max_val == min_val:
            return np.ones_like(values) * 0.5
            
        return (values - min_val) / (max_val - min_val)