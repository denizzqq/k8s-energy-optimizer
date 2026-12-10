import subprocess
import pandas as pd
import yaml
import json
import logging
import time
import os

# Set up logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def apply_optimized_config():
    """Apply optimized configuration to TeaStore services"""
    try:
        # Check if recommended configuration exists
        config_file = "teastore_recommended_config.csv"
        if not os.path.exists(config_file):
            logger.error(f"Recommended configuration file not found: {config_file}")
            logger.error("Please run service_optimizer.py first")
            return False
            
        # Load recommended configuration
        logger.info("Loading recommended configuration...")
        config_df = pd.read_csv(config_file)
        config = config_df.iloc[0].to_dict()
        
        logger.info("Recommended configuration:")
        for param, value in config.items():
            logger.info(f"  {param}: {value}")
        
        # Check if ConfigMap YAML exists
        yaml_file = "teastore-optimized-config.yaml"
        if not os.path.exists(yaml_file):
            logger.info("ConfigMap YAML file not found, creating it...")
            
            # Create ConfigMap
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
            with open(yaml_file, "w") as f:
                yaml.dump(config_map, f)
            
        # Apply ConfigMap
        logger.info("Applying ConfigMap...")
        try:
            result = subprocess.run(["kubectl", "apply", "-f", yaml_file], 
                                   check=True, capture_output=True, text=True)
            logger.info(f"ConfigMap applied successfully: {result.stdout}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to apply ConfigMap: {e}")
            logger.error(f"Error output: {e.stderr}")
            return False
        
        # Update deployments to use the ConfigMap
        services = ["webui", "auth", "image", "persistence", "recommender"]
        for service in services:
            try:
                logger.info(f"Updating {service} deployment...")
                
                # Create patch for adding environment variables
                patch = {
                    "spec": {
                        "template": {
                            "spec": {
                                "containers": [
                                    {
                                        "name": f"teastore-{service}",
                                        "envFrom": [
                                            {"configMapRef": {"name": "teastore-optimized-config"}}
                                        ]
                                    }
                                ]
                            }
                        }
                    }
                }
                
                # Save patch to file
                patch_file = f"{service}-patch.json"
                with open(patch_file, "w") as f:
                    json.dump(patch, f)
                
                # Apply patch
                result = subprocess.run([
                    "kubectl", "patch", "deployment", f"teastore-{service}", 
                    "--patch-file", patch_file
                ], check=True, capture_output=True, text=True)
                
                logger.info(f"Successfully patched {service} deployment: {result.stdout}")
            except subprocess.CalledProcessError as e:
                logger.error(f"Failed to patch {service} deployment: {e}")
                logger.error(f"Error output: {e.stderr}")
                # Continue with other services
            except Exception as e:
                logger.error(f"Error updating {service} deployment: {e}")
                # Continue with other services
        
        # Wait for deployments to update
        logger.info("Waiting for deployments to restart (30 seconds)...")
        time.sleep(30)
        
        # Check pod status
        logger.info("Checking pod status...")
        try:
            result = subprocess.run(["kubectl", "get", "pods", "-l", "app=teastore"], 
                                  check=True, capture_output=True, text=True)
            logger.info(f"Pod status:\n{result.stdout}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to get pod status: {e}")
            logger.error(f"Error output: {e.stderr}")
        
        logger.info("Optimized configuration applied successfully!")
        logger.info("\nTo verify the configuration, run:")
        logger.info("kubectl exec -it $(kubectl get pods -l app=teastore,run=teastore-webui -o jsonpath='{.items[0].metadata.name}') -- env | grep TEASTORE")
        
        return True
    except Exception as e:
        logger.error(f"Error applying optimized configuration: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    apply_optimized_config()