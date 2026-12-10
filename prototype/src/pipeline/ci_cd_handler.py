import yaml
import logging
from typing import Dict, Any
from kubernetes import client, config

class CICDHandler:
    def __init__(self, namespace: str):
        """
        Initialize CI/CD pipeline handler.
        
        Args:
            namespace: Kubernetes namespace for deployments
        """
        try:
            config.load_incluster_config()
        except config.ConfigException:
            config.load_kube_config()
            
        self.namespace = namespace
        self.api = client.AppsV1Api()
        self.core_api = client.CoreV1Api()
        self.logger = logging.getLogger(__name__)

    def apply_configuration(self, service_name: str, new_config: Dict[str, Any]) -> None:
        """
        Apply new configuration to a service.
        
        Args:
            service_name: Name of the service to update
            new_config: Dictionary containing new configuration parameters
        """
        try:
            # Update ConfigMap
            self._update_config_map(service_name, new_config)
            
            # Trigger rolling update
            self._trigger_deployment_update(service_name)
            
        except Exception as e:
            self.logger.error(f"Error applying configuration: {str(e)}")
            raise

    def _update_config_map(self, service_name: str, new_config: Dict[str, Any]) -> None:
        """Update service ConfigMap with new configuration"""
        config_map_name = f"{service_name}-config"
        
        try:
            # Get existing ConfigMap
            config_map = self.core_api.read_namespaced_config_map(
                name=config_map_name,
                namespace=self.namespace
            )
            
            # Update configuration
            config_map.data.update({
                'config.yaml': yaml.dump(new_config)
            })
            
            # Apply update
            self.core_api.replace_namespaced_config_map(
                name=config_map_name,
                namespace=self.namespace,
                body=config_map
            )
            
        except client.exceptions.ApiException as e:
            if e.status == 404:
                # Create new ConfigMap if it doesn't exist
                config_map = client.V1ConfigMap(
                    metadata=client.V1ObjectMeta(name=config_map_name),
                    data={'config.yaml': yaml.dump(new_config)}
                )
                self.core_api.create_namespaced_config_map(
                    namespace=self.namespace,
                    body=config_map
                )
            else:
                raise

    def _trigger_deployment_update(self, service_name: str) -> None:
        """Trigger rolling update of deployment"""
        try:
            # Get deployment
            deployment = self.api.read_namespaced_deployment(
                name=service_name,
                namespace=self.namespace
            )
            
            # Add/update annotation to trigger rolling update
            if deployment.spec.template.metadata.annotations is None:
                deployment.spec.template.metadata.annotations = {}
            
            deployment.spec.template.metadata.annotations.update({
                'kubernetes.io/config-updated': datetime.now().isoformat()
            })
            
            # Apply update
            self.api.patch_namespaced_deployment(
                name=service_name,
                namespace=self.namespace,
                body=deployment
            )
            
        except Exception as e:
            self.logger.error(f"Error updating deployment: {str(e)}")
            raise