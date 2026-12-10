# Create a file called collect_after_metrics.py
import pandas as pd
import requests
import logging
import subprocess
import time

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def collect_metrics():
    try:
        # Load recommended configuration
        recommended_df = pd.read_csv("teastore_recommended_config.csv")
        
        # Generate some load to measure energy consumption
        logger.info("Generating load for measurement...")
        
        # Get TeaStore WebUI service IP
        cmd = ["kubectl", "get", "service", "teastore-webui", "-o", "jsonpath={.spec.clusterIP}"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        service_ip = result.stdout.strip()
        logger.info(f"TeaStore WebUI service IP: {service_ip}")
        
        # Send requests to generate load
        for i in range(10):
            try:
                url = f"http://{service_ip}:8080/tools.descartes.teastore.webui/"
                logger.info(f"Sending request {i+1}/10 to {url}")
                subprocess.run(["curl", "-s", "--max-time", "5", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(1)
            except Exception as e:
                logger.error(f"Error generating load: {e}")
        
        # Give time for metrics to be captured
        logger.info("Waiting 30 seconds for metrics to be collected...")
        time.sleep(30)
        
        # Use Prometheus to get current metrics
        logger.info("Querying Prometheus for current metrics...")
        
        # Energy metrics
        response = requests.get("http://localhost:9090/api/v1/query?query=sum(rate(kepler_container_joules_total{pod_name=~%22teastore.*%22}[5m]))")
        energy_data = response.json()
        
        # CPU metrics
        cpu_response = requests.get("http://localhost:9090/api/v1/query?query=sum(rate(container_cpu_usage_seconds_total{pod=~%22teastore.*%22}[5m]))")
        cpu_data = cpu_response.json()
        
        # Memory metrics
        memory_response = requests.get("http://localhost:9090/api/v1/query?query=sum(container_memory_usage_bytes{pod=~%22teastore.*%22})")
        memory_data = memory_response.json()
        
        # Create metrics dictionary
        metrics = {
            'config_id': 'optimized',
            'buffer_size': float(recommended_df.iloc[0]['buffer_size']),
            'thread_pool_size': float(recommended_df.iloc[0]['thread_pool_size']),
            'cache_size': float(recommended_df.iloc[0]['cache_size']),
            'io_timeout': float(recommended_df.iloc[0]['io_timeout']),
            'connection_pool_size': float(recommended_df.iloc[0]['connection_pool_size'])
        }
        
        # Extract energy consumption
        if energy_data['status'] == 'success' and energy_data['data']['result']:
            metrics['energy_consumption'] = float(energy_data['data']['result'][0]['value'][1])
            logger.info(f"Energy consumption: {metrics['energy_consumption']} joules/s")
        else:
            logger.warning("No energy metrics found")
            metrics['energy_consumption'] = 0  # Placeholder
        
        # Extract CPU usage
        if cpu_data['status'] == 'success' and cpu_data['data']['result']:
            metrics['cpu_usage'] = float(cpu_data['data']['result'][0]['value'][1])
            logger.info(f"CPU usage: {metrics['cpu_usage']}")
        else:
            logger.warning("No CPU metrics found")
        
        # Extract memory usage
        if memory_data['status'] == 'success' and memory_data['data']['result']:
            metrics['memory_usage'] = float(memory_data['data']['result'][0]['value'][1])
            logger.info(f"Memory usage: {metrics['memory_usage']} bytes")
        else:
            logger.warning("No memory metrics found")
        
        # Save to CSV
        pd.DataFrame([metrics]).to_csv("teastore_after_metrics.csv", index=False)
        logger.info("Saved post-optimization metrics to teastore_after_metrics.csv")
        
        return metrics
    
    except Exception as e:
        logger.error(f"Error collecting metrics: {e}", exc_info=True)
        return None

if __name__ == "__main__":
    collect_metrics()