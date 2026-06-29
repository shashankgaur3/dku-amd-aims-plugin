import logging
import os
import json
from dataiku.runnables import Runnable

import dku_amd_aims.aims_macro.aims_services as aims_services
from dku_amd_aims.aims_macro.utils import configure_kubeconfig, get_gateway_namespace, write_aims_yaml_tmpfile, run, is_dummy_run_enabled
from dku_amd_aims.aims_macro.exceptions import ActionNotDefinedError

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
        try:
            # Extract parameters
            image_source = self.config.get("image_source", "available_models")
            service_name = self.config.get("aims_service_name", "")
            namespace = self.config.get("aims_services_namespace", "default")
            cluster_id = self.config.get("cluster_id", "")

            # Determine image based on selected source
            if image_source == "custom_image":
                # User provided custom image path
                image = self.config.get("aims_image_custom_tag", "").strip()
                if not image:
                    return "<h2 style='color:red;'>Error</h2><p>Please provide a custom image path</p>"
                LOGGER.info(f"Using custom image: {image}")
            else:
                # User selected from available models (value is just the image path)
                image = self.config.get("aims_model_name", "")
                if not image:
                    return "<h2 style='color:red;'>Error</h2><p>Please select an image from available models</p>"
                LOGGER.info(f"Using selected image: {image}")

            # Check if dummy run mode is enabled
            if is_dummy_run_enabled(self.config):
                LOGGER.info("Dummy run mode enabled - simulating service deployment")
                gateway_namespace = "kgateway-system"

                # Generate service YAML for display
                service_yaml = aims_services.generate_service_yaml(
                    service_name=service_name,
                    image=image,
                    namespace=namespace,
                    gateway_namespace=gateway_namespace
                )

                # Simulate successful deployment
                return f"""<h2>AIMS Service Deployment</h2>
<p><strong>Service Name:</strong> {service_name}</p>
<p><strong>Image Source:</strong> {'Custom Image' if image_source == 'custom_image' else 'Cluster Available Model'}</p>
<p><strong>Image:</strong> {image}</p>
<p><strong>Namespace:</strong> {namespace}</p>
<p><strong>Gateway Namespace:</strong> {gateway_namespace}</p>
<p style='color:green;'><strong>✓ Deployment Status:</strong> Successfully deployed!</p>
<p><strong>kubectl output:</strong> <code>aimservice.aim.eai.amd.com/{service_name} created</code></p>
<h3>Generated service.yaml:</h3>
<pre>{service_yaml}</pre>"""

            # Configure kubeconfig and get gateway namespace from cluster
            gateway_namespace = None
            if cluster_id:
                try:
                    # Set kubeconfig as environment variable
                    configure_kubeconfig(cluster_id)
                    LOGGER.info(f"Configured kubeconfig for cluster {cluster_id}")

                    # Fetch gateway namespace
                    gateway_namespace = get_gateway_namespace()
                    LOGGER.info(f"Gateway namespace: {gateway_namespace}")
                except Exception as e:
                    LOGGER.warning(f"Could not fetch gateway namespace: {str(e)}")

            # Generate service YAML
            service_yaml = aims_services.generate_service_yaml(
                service_name=service_name,
                image=image,
                namespace=namespace,
                gateway_namespace=gateway_namespace
            )

            LOGGER.info(f"Generated service YAML for {service_name}")
            LOGGER.debug(f"Service YAML:\n{service_yaml}")

            # Write YAML to temporary file
            aims_yaml_path = write_aims_yaml_tmpfile(service_yaml)
            LOGGER.info(f"YAML written to temporary file: {aims_yaml_path}")

            # Apply YAML to cluster using kubectl
            LOGGER.info(f"Applying AIMS service YAML to cluster")
            cmd = ["kubectl", "apply", "-f", aims_yaml_path]

            try:
                result = run(cmd, err_msg="Failed to apply AIMS service: {stderr}")
                LOGGER.info(f"kubectl apply successful: {result.stdout.decode('utf-8')}")
                apply_status = "success"
                apply_message = result.stdout.decode('utf-8').strip()
            except Exception as e:
                LOGGER.error(f"Error applying YAML: {str(e)}")
                apply_status = "error"
                apply_message = str(e)

            # Clean up temporary file
            try:
                os.remove(aims_yaml_path)
                os.rmdir(os.path.dirname(aims_yaml_path))
                LOGGER.debug(f"Cleaned up temporary files")
            except Exception as e:
                LOGGER.warning(f"Failed to clean up temporary files: {str(e)}")

            # Build response with gateway info
            gateway_info = ""
            if gateway_namespace:
                gateway_info = f"<p><strong>Gateway Namespace:</strong> {gateway_namespace}</p>"
            else:
                gateway_info = "<p style='color:orange;'><strong>Warning:</strong> No 'https' gateway found in cluster. Routing will not be enabled.</p>"

            # Build image source info
            image_source_label = "Custom Image" if image_source == "custom_image" else "Cluster Available Model"

            # Build deployment status
            if apply_status == "success":
                deployment_status = f"""<p style='color:green;'><strong>✓ Deployment Status:</strong> Successfully deployed!</p>
<p><strong>kubectl output:</strong> <code>{apply_message}</code></p>"""
            else:
                deployment_status = f"""<p style='color:red;'><strong>✗ Deployment Status:</strong> Failed to deploy</p>
<p><strong>Error:</strong> <code>{apply_message}</code></p>"""

            # Return deployment result
            return f"""<h2>AIMS Service Deployment</h2>
<p><strong>Service Name:</strong> {service_name}</p>
<p><strong>Image Source:</strong> {image_source_label}</p>
<p><strong>Image:</strong> {image}</p>
<p><strong>Namespace:</strong> {namespace}</p>
{gateway_info}
{deployment_status}
<h3>Generated service.yaml:</h3>
<pre>{service_yaml}</pre>"""

        except Exception as e:
            LOGGER.error(f"Error adding AIMS services: {str(e)}", exc_info=True)
            return f"<h2 style='color:red;'>Error</h2><p>{str(e)}</p>"

    def _inspect_aims_services(self):
        """List AIMS Services in the specified namespace"""
        try:
            namespace = self.config.get("aims_services_namespace", "aims-services")
            cluster_id = self.config.get("cluster_id", "")

            # Check if dummy run mode is enabled
            if is_dummy_run_enabled(self.config):
                LOGGER.info("Dummy run mode enabled - returning dummy service inspection")

                # Create a dummy service entry for Qwen3 32B
                dummy_endpoint = "https://aim.192.168.1.100.nip.io/qwen3-32b-service/v1"
                dummy_service = {
                    'name': 'qwen3-32b-service',
                    'namespace': namespace,
                    'model': 'amdenterprise/aim-qwen-qwen3-32b',
                    'status': 'Running',
                    'endpoint': dummy_endpoint
                }

                # Format endpoint as clickable link
                endpoint_display = f"<a href='{dummy_endpoint}' target='_blank'>{dummy_endpoint}</a>"

                table_rows = f"""
                <tr>
                    <td>{dummy_service['name']}</td>
                    <td>{dummy_service['namespace']}</td>
                    <td style='color:green;'><strong>{dummy_service['status']}</strong></td>
                    <td><code style='font-size: 0.9em;'>{dummy_service['model']}</code></td>
                    <td>{endpoint_display}</td>
                </tr>"""

                return f"""<h2>AIMS Services</h2>
<p><strong>Cluster:</strong> {cluster_id if cluster_id else 'demo-cluster'}</p>
<p><strong>Namespace:</strong> {namespace}</p>
<p><strong>Total Services:</strong> 1</p>
<table border='1' cellpadding='10' cellspacing='0' style='border-collapse: collapse; width: 100%;'>
    <thead style='background-color: #f0f0f0;'>
        <tr>
            <th>Service Name</th>
            <th>Namespace</th>
            <th>Status</th>
            <th>Image</th>
            <th>Endpoint</th>
        </tr>
    </thead>
    <tbody>
        {table_rows}
    </tbody>
</table>"""

            # Configure kubeconfig
            if cluster_id:
                try:
                    configure_kubeconfig(cluster_id)
                    LOGGER.info(f"Configured kubeconfig for cluster {cluster_id}")
                except Exception as e:
                    return f"<h2 style='color:red;'>Error</h2><p>Could not configure kubeconfig: {str(e)}</p>"

            LOGGER.info(f"Listing AIMS services in namespace: {namespace}")

            # Get list of AIMS services
            cmd = ["kubectl", "get", "aimservice", "-n", namespace, "-o", "json"]

            try:
                result = run(cmd, err_msg="Failed to list AIMS services: {stderr}")
                services_data = json.loads(result.stdout.decode('utf-8'))
            except json.JSONDecodeError as e:
                return f"<h2 style='color:red;'>Error</h2><p>Failed to parse kubectl output: {str(e)}</p>"
            except Exception as e:
                return f"<h2 style='color:red;'>Error</h2><p>Failed to list services: {str(e)}</p>"

            # Extract service information
            services = []
            if 'items' in services_data:
                for item in services_data['items']:
                    metadata = item.get('metadata', {})
                    spec = item.get('spec', {})
                    status = item.get('status', {})

                    service_name = metadata.get('name', 'Unknown')
                    service_namespace = metadata.get('namespace', namespace)
                    model = spec.get('model', {}).get('image', 'Unknown')
                    service_status = status.get('status', 'Unknown')

                    # Get endpoint only for Running services
                    endpoint = "N/A"
                    if service_status == "Running":
                        endpoint = aims_services.get_service_endpoint(service_name, service_namespace)
                        LOGGER.debug(f"Fetched endpoint for {service_name}: {endpoint}")

                    services.append({
                        'name': service_name,
                        'namespace': service_namespace,
                        'model': model,
                        'status': service_status,
                        'endpoint': endpoint
                    })

                    LOGGER.debug(f"Parsed service: {service_name}, status: {service_status}")

            LOGGER.info(f"Found {len(services)} AIMS services")

            # Build HTML table
            if not services:
                return f"""<h2>AIMS Services in namespace: {namespace}</h2>
<p style='color:orange;'>No AIMS services found in this namespace.</p>"""

            # Create table rows
            table_rows = ""
            for svc in services:
                # Color code status
                if svc['status'] == 'Running':
                    status_style = "color:green;"
                elif svc['status'] in ['Pending', 'Starting']:
                    status_style = "color:orange;"
                else:
                    status_style = "color:red;"

                # Format endpoint as clickable link if available
                if svc['endpoint'].startswith('http'):
                    endpoint_display = f"<a href='{svc['endpoint']}' target='_blank'>{svc['endpoint']}</a>"
                else:
                    endpoint_display = svc['endpoint']

                table_rows += f"""
                <tr>
                    <td>{svc['name']}</td>
                    <td>{svc['namespace']}</td>
                    <td style='{status_style}'><strong>{svc['status']}</strong></td>
                    <td><code style='font-size: 0.9em;'>{svc['model']}</code></td>
                    <td>{endpoint_display}</td>
                </tr>"""

            return f"""<h2>AIMS Services</h2>
<p><strong>Cluster:</strong> {cluster_id}</p>
<p><strong>Namespace:</strong> {namespace}</p>
<p><strong>Total Services:</strong> {len(services)}</p>
<table border='1' cellpadding='10' cellspacing='0' style='border-collapse: collapse; width: 100%;'>
    <thead style='background-color: #f0f0f0;'>
        <tr>
            <th>Service Name</th>
            <th>Namespace</th>
            <th>Status</th>
            <th>Image</th>
            <th>Endpoint</th>
        </tr>
    </thead>
    <tbody>
        {table_rows}
    </tbody>
</table>"""

        except Exception as e:
            LOGGER.error(f"Error inspecting AIMS services: {str(e)}", exc_info=True)
            return f"<h2 style='color:red;'>Error</h2><p>{str(e)}</p>"

    def _remove_aims_services(self):
        """Remove AIMS Service from the cluster"""
        try:
            service_name = self.config.get("aims_service_name", "")
            namespace = self.config.get("aims_services_namespace", "aims-services")
            cluster_id = self.config.get("cluster_id", "")

            # Validate inputs
            if not service_name:
                return f"<h2 style='color:red;'>Error</h2><p>Please provide a service name to remove</p>"

            # Check if dummy run mode is enabled
            if is_dummy_run_enabled(self.config):
                LOGGER.info("Dummy run mode enabled - simulating service removal")

                return f"""<h2>AIMS Service Removal</h2>
<p style='color:green;'><strong>✓ Success:</strong> Service removed successfully!</p>
<p><strong>Cluster:</strong> {cluster_id if cluster_id else 'demo-cluster'}</p>
<p><strong>Namespace:</strong> {namespace}</p>
<p><strong>Service Name:</strong> {service_name}</p>
<p><strong>kubectl output:</strong> <code>aimservice.aim.eai.amd.com "{service_name}" deleted</code></p>"""

            # Configure kubeconfig
            if cluster_id:
                try:
                    configure_kubeconfig(cluster_id)
                    LOGGER.info(f"Configured kubeconfig for cluster {cluster_id}")
                except Exception as e:
                    return f"<h2 style='color:red;'>Error</h2><p>Could not configure kubeconfig: {str(e)}</p>"

            LOGGER.info(f"Removing AIMS service '{service_name}' from namespace '{namespace}'")

            # Execute kubectl delete command
            cmd = ["kubectl", "delete", "aimservice", service_name, "-n", namespace]

            try:
                result = run(cmd, err_msg="Failed to delete AIMS service: {stderr}")
                LOGGER.info(f"Successfully deleted service {service_name}: {result.stdout.decode('utf-8')}")
                delete_status = "success"
                delete_message = result.stdout.decode('utf-8').strip()
            except Exception as e:
                LOGGER.error(f"Error deleting service {service_name}: {str(e)}")
                delete_status = "error"
                delete_message = str(e)

            # Build response
            if delete_status == "success":
                return f"""<h2>AIMS Service Removal</h2>
<p style='color:green;'><strong>✓ Success:</strong> Service removed successfully!</p>
<p><strong>Cluster:</strong> {cluster_id}</p>
<p><strong>Namespace:</strong> {namespace}</p>
<p><strong>Service Name:</strong> {service_name}</p>
<p><strong>kubectl output:</strong> <code>{delete_message}</code></p>"""
            else:
                return f"""<h2>AIMS Service Removal</h2>
<p style='color:red;'><strong>✗ Failed:</strong> Could not remove service</p>
<p><strong>Cluster:</strong> {cluster_id}</p>
<p><strong>Namespace:</strong> {namespace}</p>
<p><strong>Service Name:</strong> {service_name}</p>
<p><strong>Error:</strong> <code>{delete_message}</code></p>
<p style='color:orange;'><strong>Note:</strong> If the service doesn't exist, this is expected.</p>"""

        except Exception as e:
            LOGGER.error(f"Error removing AIMS service: {str(e)}", exc_info=True)
            return f"<h2 style='color:red;'>Error</h2><p>{str(e)}</p>"

