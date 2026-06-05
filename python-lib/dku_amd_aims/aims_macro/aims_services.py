"""AIMS Services management module"""

import logging
from dku_amd_aims.aims_macro.utils import run

LOGGER = logging.getLogger(__name__)

# YAML template for AIMService
AIMS_SERVICE_YAML_TEMPLATE = """
apiVersion: aim.eai.amd.com/v1alpha1
kind: AIMService
metadata:
  name: {service_name}
  namespace: {namespace}
spec:
  model:
    image: {image}
  {routing_yaml}
"""

ROUTING_YAML_TEMPLATE = """routing:
    enabled: true
    gatewayRef:
      name: https
      namespace: {gateway_namespace}"""


def generate_service_yaml(service_name, image, namespace, gateway_namespace=None):
    """
    Generate AIMService YAML for deploying a model.

    :param service_name: Name of the service (model name)
    :param image: Container image URI
    :param namespace: Kubernetes namespace
    :param gateway_namespace: Gateway namespace for routing (optional)
    :return: YAML content as string
    """
    LOGGER.info(f"Generating AIMS service YAML for {service_name}")

    # Generate routing configuration if gateway namespace is available
    routing_yaml = ""
    if gateway_namespace:
        routing_yaml = ROUTING_YAML_TEMPLATE.format(gateway_namespace=gateway_namespace)
        LOGGER.debug(f"Adding routing configuration with gateway namespace: {gateway_namespace}")

    # Format the complete YAML
    aims_service_yaml = AIMS_SERVICE_YAML_TEMPLATE.format(
        service_name=service_name,
        namespace=namespace,
        image=image,
        routing_yaml=routing_yaml
    )

    LOGGER.debug(f"Generated YAML:\n{aims_service_yaml}")
    return aims_service_yaml


#### ------------------------------------ ####
####    AIMS Service helper functions     ####
#### ------------------------------------ ####

def get_service_endpoint(service_name, namespace):
    """
    Get the endpoint URL for an AIMS service.

    :param service_name: Name of the AIMS service
    :param namespace: Namespace where the service is deployed
    :return: Endpoint URL or error message
    """
    try:
        # Get gateway IP
        gateway_cmd = [
            "kubectl", "get", "gateway", "https",
            "-n", "kgateway-system",
            "-o", "jsonpath={.status.addresses[0].value}"
        ]
        gateway_result = run(gateway_cmd, err_msg="Failed to get gateway IP: {stderr}")
        gateway_ip = gateway_result.stdout.decode('utf-8').strip()

        if not gateway_ip:
            return "No gateway IP available"

        # Get route path for the service
        route_cmd = [
            "kubectl", "get", "httproute",
            "-n", namespace,
            "-l", f"aim.eai.amd.com/service.name={service_name}",
            "-o", "jsonpath={.items[0].spec.rules[0].matches[0].path.value}"
        ]
        route_result = run(route_cmd, err_msg="Failed to get route path: {stderr}")
        route_path = route_result.stdout.decode('utf-8').strip()

        if not route_path:
            return "No route configured"

        # Construct endpoint URL
        endpoint = f"https://aim.{gateway_ip}.nip.io{route_path}/v1"
        LOGGER.debug(f"Endpoint for {service_name}: {endpoint}")
        return endpoint

    except Exception as e:
        LOGGER.error(f"Error getting endpoint for {service_name}: {str(e)}")
        return "Error"

