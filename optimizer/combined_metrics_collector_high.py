# This is a modified version of optimizer/combined_metrics_collector.py for high load
import pandas as pd
import numpy as np
import logging
from datetime import datetime
import os
import subprocess
import time
import requests
import json
import sys
from jaeger_metrics_collector import generate_performance_metrics

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def collect_energy_metrics():
    """
    Collect current energy metrics from Prometheus
    """
    try:
        logger.info("Collecting energy metrics from Prometheus")
        
        # Prometheus endpoint - get from environment or use default
        prometheus_url = os.environ.get("PROMETHEUS_URL", "http://localhost:9090")
        logger.info(f"Using Prometheus URL: {prometheus_url}")
        
        # Use the EXACT query from your Prometheus dashboard that works
        energy_query = 'sum(rate(kepler_container_joules_total{pod_name=~"teastore.*", pod_name!~".*load-generator.*"}[5m]))'
        cpu_query = 'container_cpu_usage_seconds_total{pod=~"teastore.*"}'
        memory_query = 'container_memory_usage_bytes{pod=~"teastore.*"}'
        
        # Try alternative queries if the first one fails
        alt_energy_queries = [
            'sum(rate(kepler_container_joules_total{pod_name=~"teastore.*", pod_name!~".*load-generator.*"}[5m]))',
            'rate(kepler_container_joules_total{pod_name=~"teastore.*", pod_name!~".*load-generator.*"}[5m])',
            'kepler_container_joules_total{pod_name=~"teastore.*", pod_name!~".*load-generator.*"}',
            'sum(kepler_container_joules_total{pod_name=~"teastore.*", pod_name!~".*load-generator.*"})',
            'kepler_container_joules_total'
        ]
        
        metrics = {}
        
        # Get energy metrics
        energy_found = False
        for query in alt_energy_queries:
            if energy_found:
                break
                
            try:
                logger.info(f"Trying energy query: {query}")
                response = requests.get(f"{prometheus_url}/api/v1/query", params={'query': query})
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"Energy query response status: {result.get('status')}")
                    
                    if result['status'] == 'success' and result['data']['result']:
                        logger.info(f"Found {len(result['data']['result'])} results")
                        
                        # For rate queries, take the sum
                        if 'rate' in query:
                            if len(result['data']['result']) > 0:
                                energy_value = float(result['data']['result'][0]['value'][1])
                                metrics['energy_consumption'] = energy_value
                                logger.info(f"Energy consumption (rate): {energy_value} joules/s")
                                energy_found = True
                        # For counter queries, take the latest value or the sum of increases
                        else:
                            # Take the latest value or sum if multiple results
                            if len(result['data']['result']) > 1:
                                energy_values = [float(r['value'][1]) for r in result['data']['result']]
                                energy_value = sum(energy_values)
                                metrics['energy_consumption'] = energy_value
                                logger.info(f"Energy consumption (sum of {len(energy_values)} values): {energy_value} joules")
                                energy_found = True
                            elif len(result['data']['result']) == 1:
                                energy_value = float(result['data']['result'][0]['value'][1])
                                metrics['energy_consumption'] = energy_value
                                logger.info(f"Energy consumption: {energy_value} joules")
                                energy_found = True
                            else:
                                logger.warning(f"Query succeeded but no data points returned")
                    else:
                        logger.warning(f"No results for energy query: {query}")
                else:
                    logger.error(f"Failed to query Prometheus: {response.status_code}")
                    logger.error(f"Response: {response.text}")
                    
            except Exception as e:
                logger.error(f"Error querying energy metrics with {query}: {e}")
                import traceback
                logger.error(traceback.format_exc())
                
        if not energy_found:
            logger.warning("No energy metrics found in any query, using placeholder value")
            metrics['energy_consumption'] = 0.05  # Placeholder value
            
        # Get CPU metrics
        try:
            response = requests.get(f"{prometheus_url}/api/v1/query", params={'query': cpu_query})
            if response.status_code == 200:
                result = response.json()
                if result['status'] == 'success' and result['data']['result']:
                    # Sum up CPU usage across all pods
                    cpu_values = [float(r['value'][1]) for r in result['data']['result']]
                    metrics['cpu_usage'] = sum(cpu_values)
                    logger.info(f"CPU usage: {metrics['cpu_usage']}")
                else:
                    logger.warning("No CPU metrics found, using placeholder value")
                    metrics['cpu_usage'] = 0.5  # Placeholder value
            else:
                logger.error(f"Failed to query Prometheus: {response.status_code}")
                metrics['cpu_usage'] = 0.5  # Placeholder value
        except Exception as e:
            logger.error(f"Error querying CPU metrics: {e}")
            metrics['cpu_usage'] = 0.5  # Placeholder value
            
        # Get memory metrics
        try:
            response = requests.get(f"{prometheus_url}/api/v1/query", params={'query': memory_query})
            if response.status_code == 200:
                result = response.json()
                if result['status'] == 'success' and result['data']['result']:
                    # Sum up memory usage across all pods
                    memory_values = [float(r['value'][1]) for r in result['data']['result']]
                    metrics['memory_usage'] = sum(memory_values)
                    logger.info(f"Memory usage: {metrics['memory_usage']} bytes")
                else:
                    logger.warning("No memory metrics found, using placeholder value")
                    metrics['memory_usage'] = 1000000000  # Placeholder value (1 GB)
            else:
                logger.error(f"Failed to query Prometheus: {response.status_code}")
                metrics['memory_usage'] = 1000000000  # Placeholder value
        except Exception as e:
            logger.error(f"Error querying memory metrics: {e}")
            metrics['memory_usage'] = 1000000000  # Placeholder value
        
        # Add timestamp
        metrics['timestamp'] = datetime.now().isoformat()
        
        # Get current config values
        try:
            # Try to get config values from teastore pods
            logger.info("Attempting to get current configuration from TeaStore pods")
            cmd = ["kubectl", "get", "pod", "-l", "app=teastore,run=teastore-webui", "-o", "jsonpath='{.items[0].metadata.name}'"]
            pod_name_result = subprocess.run(cmd, capture_output=True, text=True)
            pod_name = pod_name_result.stdout.strip().strip("'")
            
            if pod_name:
                logger.info(f"Found pod: {pod_name}")
                config_result = subprocess.run(
                    ["kubectl", "exec", pod_name, "--", "env"], 
                    capture_output=True, text=True
                )
                
                # Parse config values from output
                if config_result.stdout:
                    for line in config_result.stdout.splitlines():
                        if "TEASTORE_BUFFER_SIZE" in line:
                            metrics['buffer_size'] = int(line.split("=")[1])
                            logger.info(f"Found buffer_size: {metrics['buffer_size']}")
                        elif "TEASTORE_THREAD_POOL_SIZE" in line:
                            metrics['thread_pool_size'] = int(line.split("=")[1])
                            logger.info(f"Found thread_pool_size: {metrics['thread_pool_size']}")
                        elif "TEASTORE_CACHE_SIZE" in line:
                            metrics['cache_size'] = int(line.split("=")[1])
                            logger.info(f"Found cache_size: {metrics['cache_size']}")
                        elif "TEASTORE_IO_TIMEOUT" in line:
                            metrics['io_timeout'] = int(line.split("=")[1])
                            logger.info(f"Found io_timeout: {metrics['io_timeout']}")
                        elif "TEASTORE_CONNECTION_POOL_SIZE" in line:
                            metrics['connection_pool_size'] = int(line.split("=")[1])
                            logger.info(f"Found connection_pool_size: {metrics['connection_pool_size']}")
                else:
                    logger.warning("No config output received from pod")
        except Exception as e:
            logger.error(f"Error getting config values: {e}")
            import traceback
            logger.error(traceback.format_exc())
            
        # If config values not found, use defaults or latest from CSV
        if 'buffer_size' not in metrics:
            # Try to load from existing metrics file
            try:
                if os.path.exists("data/high-load/teastore_historical_combined_high_metrics.csv"):
                    latest_metrics = pd.read_csv("data/high-load/teastore_historical_combined_high_metrics.csv")
                    if not latest_metrics.empty:
                        metrics['buffer_size'] = latest_metrics.iloc[-1]['buffer_size']
                        metrics['thread_pool_size'] = latest_metrics.iloc[-1]['thread_pool_size']
                        metrics['cache_size'] = latest_metrics.iloc[-1]['cache_size']
                        metrics['io_timeout'] = latest_metrics.iloc[-1]['io_timeout']
                        metrics['connection_pool_size'] = latest_metrics.iloc[-1]['connection_pool_size']
                        logger.info("Using configuration values from historical metrics file")
                    else:
                        # Use defaults
                        logger.warning("Historical metrics file is empty, using defaults")
                        metrics['buffer_size'] = 8192
                        metrics['thread_pool_size'] = 4
                        metrics['cache_size'] = 1048576
                        metrics['io_timeout'] = 600
                        metrics['connection_pool_size'] = 10
                else:
                    # Use defaults
                    logger.warning("No historical metrics file, using defaults")
                    metrics['buffer_size'] = 8192
                    metrics['thread_pool_size'] = 4
                    metrics['cache_size'] = 1048576
                    metrics['io_timeout'] = 600
                    metrics['connection_pool_size'] = 10
            except Exception as e:
                logger.error(f"Error loading config values from CSV: {e}")
                # Use defaults
                logger.warning("Error loading historical metrics, using defaults")
                metrics['buffer_size'] = 8192
                metrics['thread_pool_size'] = 4
                metrics['cache_size'] = 1048576
                metrics['io_timeout'] = 600
                metrics['connection_pool_size'] = 10
        
        # Save energy metrics to CSV
        pd.DataFrame([metrics]).to_csv("data/high-load/teastore_current_energy_high_metrics.csv", index=False)
        logger.info("Saved energy metrics to data/high-load/teastore_current_energy_high_metrics.csv")
        
        return metrics
    except Exception as e:
        logger.error(f"Error collecting energy metrics: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return {
            'energy_consumption': 0.05,  # Placeholder
            'cpu_usage': 0.05,  # Placeholder
            'memory_usage': 1000000000,  # Placeholder (1 GB)
            'buffer_size': 8192,
            'thread_pool_size': 4,
            'cache_size': 1048576,
            'io_timeout': 600,
            'connection_pool_size': 10,
            'timestamp': datetime.now().isoformat()
        }

def combine_metrics():
    """
    Combine energy and performance metrics into a single dataset
    """
    try:
        logger.info("Combining energy and performance metrics for HIGH LOAD")
        
        # Step 1: Collect performance metrics from Jaeger
        logger.info("Collecting performance metrics from Jaeger")
        perf_metrics = generate_performance_metrics()
        
        if perf_metrics is None:
            logger.warning("Failed to collect performance metrics, using defaults")
            perf_metrics = {
                'avg_response_time_ms': 100,  # Default - reduced from original 500
                'p95_response_time_ms': 200,  # Default - reduced from original 1000
                'error_rate': 0.0,
                'timestamp': datetime.now().isoformat()
            }
        
        # Step 2: Collect energy metrics
        energy_metrics = collect_energy_metrics()
        
        if energy_metrics is None:
            logger.error("Failed to collect energy metrics")
            return None
            
        # Step 3: Create a combined metrics dataset
        combined_metrics = energy_metrics.copy()
        
        # Add performance metrics
        combined_metrics['avg_response_time_ms'] = perf_metrics.get('avg_response_time_ms', 100)
        combined_metrics['p95_response_time_ms'] = perf_metrics.get('p95_response_time_ms', 200)
        combined_metrics['error_rate'] = perf_metrics.get('error_rate', 0.0)
        
        # Step 4: Save combined metrics to CSV
        pd.DataFrame([combined_metrics]).to_csv("data/high-load/teastore_combined_high_metrics.csv", index=False)
        logger.info("Saved combined metrics to data/high-load/teastore_combined_high_metrics.csv")
        
        # Step 5: Append to historical combined metrics
        if os.path.exists("data/high-load/teastore_historical_combined_high_metrics.csv"):
            historical_df = pd.read_csv("data/high-load/teastore_historical_combined_high_metrics.csv")
            updated_df = pd.concat([historical_df, pd.DataFrame([combined_metrics])], ignore_index=True)
            updated_df.to_csv("data/high-load/teastore_historical_combined_high_metrics.csv", index=False)
            logger.info(f"Appended to historical combined HIGH LOAD metrics (now {len(updated_df)} rows)")
        else:
            pd.DataFrame([combined_metrics]).to_csv("data/high-load/teastore_historical_combined_high_metrics.csv", index=False)
            logger.info("Created new historical combined HIGH LOAD metrics file")
        
        return combined_metrics
    except Exception as e:
        logger.error(f"Error combining metrics: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None

if __name__ == "__main__":
    combined_metrics = combine_metrics()
    
    if combined_metrics:
        logger.info("Successfully combined energy and performance metrics for HIGH LOAD")
        logger.info(f"Energy consumption: {combined_metrics['energy_consumption']} joules")
        logger.info(f"Average response time: {combined_metrics['avg_response_time_ms']} ms")
        logger.info(f"CPU usage: {combined_metrics['cpu_usage']}")
        logger.info(f"Memory usage: {combined_metrics['memory_usage']} bytes")
        logger.info(f"Buffer size: {combined_metrics['buffer_size']} bytes")
        logger.info(f"Thread pool size: {combined_metrics['thread_pool_size']}")
        logger.info(f"Cache size: {combined_metrics['cache_size']} bytes")
        logger.info(f"I/O timeout: {combined_metrics['io_timeout']} ms")
        logger.info(f"Connection pool size: {combined_metrics['connection_pool_size']}")
    else:
        logger.error("Failed to combine HIGH LOAD metrics")
