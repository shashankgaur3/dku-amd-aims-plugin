import dataiku
import logging
from dataiku.runnables import Runnable, utils

import dku_amd_aims.aims_macro.aims_services as aims_services

from dku_amd_aims.aims_macro.utils import (
    configure_kubeconfig,
    get_helm_cmd,
    get_gateway_namespace
)
from dku_amd_aims.aims_macro.exceptions import (
    ClusterNotRunningError,
    ActionNotDefinedError
)

import os
import time
import subprocess
import json
import tempfile

LOGGER = logging.getLogger(__name__)


class MyRunnable(Runnable):
    """AMD AIMS Services Deployer Runnable"""

    def __init__(self, project_key, config, plugin_config):
        self.project_key = project_key
        self.config = config
        self.plugin_config = plugin_config
        LOGGER.info("AIMS Services Runnable instantiated")
        LOGGER.debug(f"Configuration: {self.config}")

    def get_progress_target(self):
        return None

    def run(self, progress_callback):
        macro_action = self.config.get("macro_action")

        LOGGER.info(f"Running action: {macro_action}")

        try:
            if macro_action == "aims_services_add":
                result = self._add_aims_services()
            elif macro_action == "aims_services_list":
                result = self._inspect_aims_services()
            elif macro_action == "aims_services_rm":
                result = self._remove_aims_services()
            else:
                raise ActionNotDefinedError(f"Action {macro_action} is not defined")

            return result
        except Exception as e:
            LOGGER.error(f"Error during execution: {str(e)}", exc_info=True)
            return f"<h2 style='color:red;'>Error</h2><p>{str(e)}</p>"

    def _add_aims_services(self):
        """Deploy AIMS Services to cluster"""
        kubeconfig_path = None
        try:
            # Extract model info from parameter value (format: "model_name|image_uri")
            aims_model_name = self.config.get("aims_model_name", "")
            aims_image_custom_tag = self.config.get("aims_image_custom_tag", "").strip()
            service_name = self.config.get("aims_service_name", "")
            namespace = self.config.get("aims_services_namespace", "default")
            cluster_id = self.config.get("cluster_id", "")

            # Use custom image if provided, otherwise parse from model selection
            if aims_image_custom_tag:
                image = aims_image_custom_tag
            else:
                if not aims_model_name or "|" not in aims_model_name:
                    return "<h2 style='color:red;'>Error</h2><p>Please select an image or provide a custom image tag</p>"

                model_name, image = aims_model_name.split("|", 1)

            # Get gateway namespace from cluster
            gateway_namespace = None
            if cluster_id:
                try:
                    cluster = dataiku.Cluster(cluster_id)
                    cluster_config = cluster.get_definition()

                    if cluster_config and 'config' in cluster_config:
                        kubeconfig = cluster_config['config'].get('kubeconfig', '')
                        if kubeconfig:
                            # Write kubeconfig to temp file
                            kubeconfig_file = tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False)
                            kubeconfig_file.write(kubeconfig)
                            kubeconfig_file.close()
                            kubeconfig_path = kubeconfig_file.name

                            # Fetch gateway namespace
                            gateway_namespace = get_gateway_namespace(kubeconfig_path)
                            LOGGER.info(f"Gateway namespace: {gateway_namespace}")
                except Exception as e:
                    LOGGER.warning(f"Could not fetch gateway namespace: {str(e)}")

            # Generate service YAML
            service_yaml = aims_services.AIMMSServices.generate_service_yaml(
                service_name=service_name,
                image=image,
                namespace=namespace,
                gateway_namespace=gateway_namespace
            )

            LOGGER.info(f"Generated service YAML for {service_name}")
            LOGGER.debug(f"Service YAML:\n{service_yaml}")

            # Build response with gateway info
            gateway_info = ""
            if gateway_namespace:
                gateway_info = f"<p><strong>Gateway Namespace:</strong> {gateway_namespace}</p>"
            else:
                gateway_info = "<p style='color:orange;'><strong>Warning:</strong> No 'https' gateway found in cluster. Routing will not be enabled.</p>"

            # Return YAML preview for user
            return f"""<h2>AIMS Service Configuration</h2>
<p><strong>Service Name:</strong> {service_name}</p>
<p><strong>Image:</strong> {image}</p>
<p><strong>Namespace:</strong> {namespace}</p>
{gateway_info}
<h3>Generated service.yaml:</h3>
<pre>{service_yaml}</pre>
<p style='color:green;'><strong>Ready for deployment</strong></p>"""

        except Exception as e:
            LOGGER.error(f"Error adding AIMS services: {str(e)}", exc_info=True)
            return f"<h2 style='color:red;'>Error</h2><p>{str(e)}</p>"
        finally:
            # Clean up temp kubeconfig file
            if kubeconfig_path:
                try:
                    os.unlink(kubeconfig_path)
                except:
                    pass

    def _inspect_aims_services(self):
        return "<h2>Inspecting AIMS Services...</h2><p>Implementation pending</p>"

    def _remove_aims_services(self):
        return "<h2>Removing AIMS Services...</h2><p>Implementation pending</p>"

