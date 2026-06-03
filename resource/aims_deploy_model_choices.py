"""Parameter choices setup for AIMS deployer"""

import dataiku
import logging
import json
import subprocess
import tempfile
import os

LOGGER = logging.getLogger(__name__)


def get_cluster_kubeconfig(cluster_id):
    """
    Get kubeconfig for the specified cluster.

    :param cluster_id: Cluster ID from DSS
    :return: Path to kubeconfig file or None
    """
    try:
        cluster = dataiku.Cluster(cluster_id)
        cluster_config = cluster.get_definition()

        if not cluster_config or 'config' not in cluster_config:
            LOGGER.warning(f"No kubeconfig found for cluster {cluster_id}")
            return None

        kubeconfig = cluster_config['config'].get('kubeconfig', '')
        if not kubeconfig:
            LOGGER.warning(f"Kubeconfig is empty for cluster {cluster_id}")
            return None

        # Write kubeconfig to temp file
        kubeconfig_file = tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False)
        kubeconfig_file.write(kubeconfig)
        kubeconfig_file.close()

        LOGGER.info(f"Kubeconfig prepared for cluster {cluster_id}")
        return kubeconfig_file.name
    except Exception as e:
        LOGGER.error(f"Error getting kubeconfig for cluster {cluster_id}: {str(e)}")
        return None


def fetch_models_from_cluster(cluster_id):
    """
    Fetch available AIMS images from the cluster.

    :param cluster_id: Cluster ID
    :return: List of image choices with model info
    """
    kubeconfig_path = get_cluster_kubeconfig(cluster_id)
    if not kubeconfig_path:
        LOGGER.error(f"Could not get kubeconfig for cluster {cluster_id}")
        return []

    try:
        cmd = ['kubectl', '--kubeconfig', kubeconfig_path, 'get', 'aimclustermodels', '-o', 'json']
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

        if result.returncode != 0:
            LOGGER.error(f"kubectl command failed: {result.stderr}")
            return []

        models_json = json.loads(result.stdout)
        images = []
        seen_images = set()

        if 'items' in models_json:
            for item in models_json['items']:
                status = item.get('status', {}).get('status', '')

                # Only include Ready models
                if status != 'Ready':
                    continue

                metadata = item.get('metadata', {})
                model_name = metadata.get('labels', {}).get('model', '')

                status_detail = item.get('status', {})
                image_uri = status_detail.get('image', '')

                if image_uri and model_name and image_uri not in seen_images:
                    images.append({
                        'value': f"{model_name}|{image_uri}",
                        'label': image_uri
                    })
                    seen_images.add(image_uri)

        LOGGER.info(f"Found {len(images)} ready AIMS images in cluster {cluster_id}")
        return sorted(images, key=lambda x: x['label'])

    except subprocess.TimeoutExpired:
        LOGGER.error("kubectl command timed out")
        return []
    except json.JSONDecodeError as e:
        LOGGER.error(f"Failed to parse kubectl output: {str(e)}")
        return []
    except Exception as e:
        LOGGER.error(f"Error fetching images from cluster: {str(e)}")
        return []
    finally:
        # Clean up temp kubeconfig file
        if kubeconfig_path:
            try:
                os.unlink(kubeconfig_path)
            except:
                pass


def get_aims_model_name_choices(cluster_id):
    """
    Get available AIMS image choices for the parameter selection.
    Called by Dataiku when parameter has getChoicesFromPython: true

    Returns choices with format: "model_name|image_uri" as value, display full image URI

    :param cluster_id: Selected cluster ID
    :return: List of image choices with embedded model info
    """
    if not cluster_id:
        LOGGER.warning("No cluster_id provided")
        return []

    return fetch_models_from_cluster(cluster_id)


def do(cluster_id):
    """
    Main entry point for parameter choices loading.
    Called by Dataiku's parameter loading mechanism.

    :param cluster_id: Selected cluster ID
    :return: List of image choices
    """
    return get_aims_model_name_choices(cluster_id)



