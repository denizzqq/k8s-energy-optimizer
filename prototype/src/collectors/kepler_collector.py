from kubernetes import client, config
from datetime import datetime, timedelta
import logging
from typing import Dict, Any

class KeplerCollector:
    def __init__(self, namespace: str):
        """
        Initialize Kepler metrics collector.
        
        Args:
            namespace: Kubernetes namespace where Kepler is deployed
        """
        try:
            config.load_incluster_config()
        except config.ConfigException:
            config.load_kube_config()
            
        self.namespace = namespace
        self.api = client.CustomObjectsApi()
        self.logger = logging.getLogger(__name__)

    def get_energy_metrics(self, service_name: str, time_window: int = 3600) -> Dict[str, Any]:
        """
        Collect energy metrics from Kepler for a specific service.
        
        Args:
            service_name: Name of the service to collect metrics for
            time_window: Time window in seconds for metric collection
            
        Returns:
            Dictionary containing energy metrics
        """
        try:
            # Get Kepler metrics
            metrics = self.api.get_namespaced_custom_object(
                group="metrics.k8s.io",
                version="v1beta1",
                namespace=self.namespace,
                plural="pods",
                name=f"{service_name}-metrics"
            )
            
            # Extract relevant metrics
            return self._process_kepler_metrics(metrics, time_window)
            
        except Exception as e:
            self.logger.error(f"Error collecting Kepler metrics: {str(e)}")
            raise

    def _process_kepler_metrics(self, raw_metrics: Dict, time_window: int) -> Dict[str, Any]:
        """Process raw Kepler metrics into structured format"""
        end_time = datetime.now()
        start_time = end_time - timedelta(seconds=time_window)
        
        processed_metrics = {
            'timestamp': [],
            'energy_consumption': [],
            'power_usage': []
        }
        
        # Extract and process metrics
        for container in raw_metrics.get('containers', []):
            for metric in container.get('metrics', []):
                timestamp = datetime.fromtimestamp(metric['timestamp'])
                if start_time <= timestamp <= end_time:
                    processed_metrics['timestamp'].append(timestamp)
                    processed_metrics['energy_consumption'].append(metric['value'])
                    processed_metrics['power_usage'].append(
                        metric.get('power_usage', 0)
                    )
        
        return processed_metrics