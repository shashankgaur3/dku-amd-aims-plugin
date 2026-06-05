"""Parameter choices setup for AIMS deployer"""

import logging
import json

from dku_amd_aims.aims_macro.utils import configure_kubeconfig, run

LOGGER = logging.getLogger(__name__)


def fetch_models_from_cluster(cluster_id):
    """
    Fetch available AIMS images from the cluster.

    :param cluster_id: Cluster ID
    :return: List of image choices with model info
    """
    try:
        # Configure kubeconfig as environment variable
        configure_kubeconfig(cluster_id)
        LOGGER.info(f"Kubeconfig configured for cluster {cluster_id}")
    except Exception as e:
        LOGGER.error(f"Could not configure kubeconfig for cluster {cluster_id}: {str(e)}")
        return []

    try:
        cmd = ['kubectl', 'get', 'aimclustermodels', '-o', 'json']
        result = run(cmd, err_msg="Failed to get cluster models: {stderr}")
        models_json = json.loads(result.stdout.decode('utf-8'))

        images = []
        seen_images = set()

        if 'items' in models_json:
            for item in models_json['items']:
                # Check if model status is Ready
                status = item.get('status', {}).get('status', '')
                if status != 'Ready':
                    LOGGER.debug(f"Skipping model with status: {status}")
                    continue

                # Extract image path from spec.image
                spec = item.get('spec', {})
                image_uri = spec.get('image', '')

                # Extract model title for better display (optional)
                status_detail = item.get('status', {})
                image_metadata = status_detail.get('imageMetadata', {})
                model_info = image_metadata.get('model', {})
                model_title = model_info.get('title', '')

                # Only add if image exists and not already seen
                if image_uri and image_uri not in seen_images:
                    # Create display label: use title if available, otherwise just image
                    display_label = f"{model_title} - {image_uri}" if model_title else image_uri

                    images.append({
                        'value': image_uri,
                        'label': display_label
                    })
                    seen_images.add(image_uri)
                    LOGGER.debug(f"Added image: {image_uri}")
                else:
                    if not image_uri:
                        LOGGER.warning(f"Skipping model - no image URI found in spec.image")
                    elif image_uri in seen_images:
                        LOGGER.debug(f"Skipping duplicate image: {image_uri}")

        LOGGER.info(f"Found {len(images)} ready AIMS images in cluster {cluster_id}")
        return sorted(images, key=lambda x: x['label'])

    except json.JSONDecodeError as e:
        LOGGER.error(f"Failed to parse kubectl output: {str(e)}")
        return []
    except Exception as e:
        LOGGER.error(f"Error fetching images from cluster: {str(e)}")
        return []


def do(payload, config, plugin_config, inputs):
    """
    Main entry point for parameter choices loading.
    Called by Dataiku's parameter loading mechanism.

    :param payload: Payload containing parameter metadata
    :param config: Current configuration values
    :param plugin_config: Plugin configuration
    :param inputs: Plugin inputs
    :return: Dictionary with choices list
    """
    parameter_name = payload.get("parameterName")
    LOGGER.info(f"Getting choices for parameter: {parameter_name}")

    # Extract cluster_id from config
    cluster_id = config.get("cluster_id")

    if not cluster_id:
        LOGGER.warning("No cluster_id provided in config")
        return {"choices": []}

    if parameter_name == "aims_model_name":
        images = fetch_models_from_cluster(cluster_id)
        return {"choices": images}
    else:
        LOGGER.warning(f"Unhandled parameter name: {parameter_name}")
        return {"choices": []}



