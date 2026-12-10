# Create a file called apply_recommended_config.py
import pandas as pd
import subprocess
import yaml
import json
import logging
import time

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def apply_recommended_config():
    try:
        # Load recommended configuration
        logger.info("Loading recommended configuration...")
        config_df = pd.read_csv("teastore_recommended_config.csv")
        config = config_df.iloc[0].to_dict()
        
        logger.info("Recommended configuration:")
        for param, value in config.items():
            logger.info(f"  {param}: {value}")
        
        # Create ConfigMap
        logger.info("Creating ConfigMap with recommended configuration...")
        
        env_vars = {
            # Format values nicely for the environment variables
            "CATALINA_OPTS": (
                f"-Dorg.glassfish.jersey.client.ClientProperties.CONNECT_TIMEOUT={int(config['io_timeout'])} "
                f"-Dorg.glassfish.jersey.client.ClientProperties.READ_TIMEOUT={int(config['io_timeout'])*10} "
                f"-Dorg.glassfish.jersey.client.ClientProperties.CHUNKED_ENCODING_SIZE={int(config['buffer_size'])} "
                f"-Dorg.glassfish.jersey.client.ClientProperties.ASYNC_THREADPOOL_SIZE={int(config['thread_pool_size'])} "
                f"-Djersey.config.client.connectionPoolSize={int(config['connection_pool_size'])} "
                f"-Djersey.config.client.cacheSize={int(config['cache_size'])} "
                f"-Xms{int(config['cache_size'])//2}k -Xmx{int(config['cache_size'])}k"
            ),
            # Same values for JAVA_OPTS to ensure they're picked up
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
                "name": "teastore-recommended-config",
                "namespace": "default"
            },
            "data": env_vars
        }
        
        # Save ConfigMap YAML
        with open("teastore-recommended-config.yaml", "w") as f:
            yaml.dump(config_map, f)
        
        # Apply ConfigMap
        subprocess.run(["kubectl", "apply", "-f", "teastore-recommended-config.yaml"], check=True)
        logger.info("ConfigMap created successfully")
        
        # Update deployments to use the ConfigMap
        services = ["webui", "auth", "image", "persistence", "recommender"]
        for service in services:
            try:
                # Create patch for adding environment variables
                patch = {
                    "spec": {
                        "template": {
                            "spec": {
                                "containers": [
                                    {
                                        "name": f"teastore-{service}",
                                        "envFrom": [
                                            {"configMapRef": {"name": "teastore-recommended-config"}}
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                }
                
                # Save patch to file
                with open(f"{service}-patch.json", "w") as f:
                    json.dump(patch, f)
                
                # Apply patch
                subprocess.run([
                    "kubectl", "patch", "deployment", f"teastore-{service}", 
                    "--patch-file", f"{service}-patch.json"
                ], check=True)
                
                logger.info(f"Successfully patched {service} deployment")
            except subprocess.CalledProcessError as e:
                logger.error(f"Failed to patch {service} deployment: {e}")
        
        # Wait for deployments to update
        logger.info("Waiting for deployments to update...")
        time.sleep(30)
        
        # Check pod status
        logger.info("Checking pod status...")
        subprocess.run(["kubectl", "get", "pods"], check=True)
        
        logger.info("Recommended configuration applied successfully!")
        logger.info("\nTo verify the configuration, run:")
        logger.info("kubectl exec -it $(kubectl get pods -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}') -- env | grep TEASTORE")
        
    except Exception as e:
        logger.error(f"Error applying recommended configuration: {e}", exc_info=True)

if __name__ == "__main__":
    apply_recommended_config()