"""Utility functions for AIMS macro operations"""

import logging
import subprocess
import os
import tempfile
import json

LOGGER = logging.getLogger(__name__)


def configure_kubeconfig(cluster_config):
    """
    Configure kubeconfig from cluster configuration.

    :param cluster_config: Cluster configuration dict
    :return: Path to kubeconfig file
    """
    if not cluster_config:
        raise ValueError("Cluster config is required")

    kubeconfig_path = tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False)

    # Write kubeconfig content
    kubeconfig_content = cluster_config.get('kubeconfig', '')
    kubeconfig_path.write(kubeconfig_content)
    kubeconfig_path.close()

    LOGGER.info(f"Kubeconfig configured at: {kubeconfig_path.name}")
    return kubeconfig_path.name


def get_helm_cmd(kubeconfig_path=None):
    """
    Build helm command with kubeconfig.

    :param kubeconfig_path: Path to kubeconfig file
    :return: Helm command prefix
    """
    cmd = ['helm']
    if kubeconfig_path:
        cmd.extend(['--kubeconfig', kubeconfig_path])
    return cmd


def execute_kubectl_command(cmd, kubeconfig_path=None):
    """
    Execute kubectl command and return output.

    :param cmd: Command to execute
    :param kubeconfig_path: Path to kubeconfig file
    :return: Command output
    """
    full_cmd = ['kubectl']
    if kubeconfig_path:
        full_cmd.extend(['--kubeconfig', kubeconfig_path])
    full_cmd.extend(cmd)

    try:
        result = subprocess.run(full_cmd, capture_output=True, text=True, check=True)
        LOGGER.info(f"kubectl command executed successfully: {' '.join(cmd)}")
        return result.stdout
    except subprocess.CalledProcessError as e:
        LOGGER.error(f"kubectl command failed: {e.stderr}")
        raise


def execute_helm_command(cmd, kubeconfig_path=None):
    """
    Execute helm command and return output.

    :param cmd: Command to execute
    :param kubeconfig_path: Path to kubeconfig file
    :return: Command output
    """
    full_cmd = get_helm_cmd(kubeconfig_path)
    full_cmd.extend(cmd)

    try:
        result = subprocess.run(full_cmd, capture_output=True, text=True, check=True)
        LOGGER.info(f"helm command executed successfully: {' '.join(cmd)}")
        return result.stdout
    except subprocess.CalledProcessError as e:
        LOGGER.error(f"helm command failed: {e.stderr}")
        raise


def namespace_exists(namespace, kubeconfig_path=None):
    """
    Check if Kubernetes namespace exists.

    :param namespace: Namespace name
    :param kubeconfig_path: Path to kubeconfig file
    :return: True if namespace exists
    """
    try:
        execute_kubectl_command(['get', 'namespace', namespace], kubeconfig_path)
        return True
    except subprocess.CalledProcessError:
        return False


def create_namespace(namespace, kubeconfig_path=None):
    """
    Create Kubernetes namespace.

    :param namespace: Namespace name
    :param kubeconfig_path: Path to kubeconfig file
    """
    if not namespace_exists(namespace, kubeconfig_path):
        execute_kubectl_command(['create', 'namespace', namespace], kubeconfig_path)
        LOGGER.info(f"Namespace {namespace} created")
    else:
        LOGGER.info(f"Namespace {namespace} already exists")


def get_gateway_namespace(kubeconfig_path=None):
    """
    Fetch the namespace of the 'https' gateway from the cluster.
    Runs: kubectl get gateway -A | grep https

    :param kubeconfig_path: Path to kubeconfig file
    :return: Gateway namespace or None if not found
    """
    try:
        output = execute_kubectl_command(
            ['get', 'gateway', '-A', '-o', 'json'],
            kubeconfig_path
        )

        gateways = json.loads(output)
        if 'items' in gateways:
            for item in gateways['items']:
                metadata = item.get('metadata', {})
                gateway_name = metadata.get('name', '')
                gateway_namespace = metadata.get('namespace', '')

                if gateway_name == 'https' and gateway_namespace:
                    LOGGER.info(f"Found https gateway in namespace: {gateway_namespace}")
                    return gateway_namespace

        LOGGER.warning("No 'https' gateway found in cluster")
        return None

    except subprocess.CalledProcessError as e:
        LOGGER.error(f"Error fetching gateway: {str(e)}")
        return None
    except json.JSONDecodeError as e:
        LOGGER.error(f"Failed to parse gateway output: {str(e)}")
        return None
    except Exception as e:
        LOGGER.error(f"Error getting gateway namespace: {str(e)}")
        return None


def get_available_models(kubeconfig_path=None):
    """
    Fetch available AIMS cluster models from the cluster with Ready status.

    :param kubeconfig_path: Path to kubeconfig file
    :return: List of dicts with model info {'value': model_name, 'label': model_name}
    """
    try:
        output = execute_kubectl_command(
            ['get', 'aimclustermodels', '-o', 'json'],
            kubeconfig_path
        )
        models_json = json.loads(output)

        models = []
        if 'items' in models_json:
            for item in models_json['items']:
                status = item.get('status', {}).get('status', '')
                metadata = item.get('metadata', {})
                model_name = metadata.get('labels', {}).get('model', '')

                if status == 'Ready' and model_name:
                    model_entry = {
                        'value': model_name,
                        'label': f"{model_name} (Ready)"
                    }
                    if model_entry not in models:
                        models.append(model_entry)

        LOGGER.info(f"Found {len(models)} ready models")
        return models
    except Exception as e:
        LOGGER.error(f"Error fetching available models: {str(e)}")
        return []
