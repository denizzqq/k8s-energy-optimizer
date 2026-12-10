from prometheus_api_client import PrometheusConnect
from datetime import datetime, timedelta
import logging
from typing import Dict, Any

class PrometheusClient:
    def __init__(self, url: str):
        """
        Initialize Prometheus client.
        
        Args:
            url: Prometheus server URL
        """
        self.prom = PrometheusConnect(url=url)
        self.logger = logging.getLogger(__name__)

    def collect_service_metrics(self, service_name: str, time_window: int = 3600) -> Dict[str, Any]:
        """
        Collect all relevant metrics for a service from Prometheus.
        
        Args:
            service_name: Name of the service to collect metrics for
            time_window: Time window in seconds for metric collection
            
        Returns:
            Dictionary containing service metrics
        """
        end_time = datetime.now()
        start_time = end_time - timedelta(seconds=time_window)

        metrics = {}
        metric_queries = {
            'cpu_usage': 'container_cpu_usage_seconds_total{pod=~"teastore.*"}',
            'memory_usage': 'container_memory_usage_bytes{pod=~"teastore.*"}'
            #'io_operations': 'container_fs_io_current{pod=~"teastore.*"}'
        }


        try:
            for metric_name, query in metric_queries.items():
                result = self.prom.custom_query_range(
                    query=query,
                    start_time=start_time,
                    end_time=end_time,
                    step='1m'
                )
                metrics[metric_name] = self._process_prometheus_results(result)
                print(f"Query: {query} -> Result: {result}")
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Error collecting Prometheus metrics: {str(e)}")
            raise


    def collect_custom_metrics(self, query, time_window=3600):
        """
        Collect custom metrics using a specific PromQL query
        """
        end_time = datetime.now()
        start_time = end_time - timedelta(seconds=time_window)

        try:
            result = self.prom.custom_query_range(
                query=query,
                start_time=start_time,
                end_time=end_time,
                step='1m'
            )
            
            # Process the result into a dictionary of metrics
            processed_metrics = {}
            for series in result:
                metric_name = series.get('metric', {}).get('__name__', 'unknown')
                values = [float(value[1]) for value in series.get('values', [])]
                processed_metrics[metric_name] = values
            
            return processed_metrics
                
        except Exception as e:
            self.logger.error(f"Error collecting custom metrics: {str(e)}")
            raise


    def _process_prometheus_results(self, results: list) -> list:
        """Process raw Prometheus results into a list of values"""
        if not results:
            return []
            
        # Extract values from the first result (assuming single time series)
        values = []
        for result in results[0].get('values', []):
            try:
                values.append(float(result[1]))
            except (ValueError, TypeError):
                self.logger.warning(f"Invalid metric value: {result[1]}")
                continue
                
        return values

#class Performance: