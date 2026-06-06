"""Utility functions for AIMS macro operations"""

import dataiku
import logging
import subprocess
import json
import os
import time

LOGGER = logging.getLogger(__name__)

# Constants for YAML file management
AIMS_YAML_FILENAME = "aims_service.yaml"
AIMS_YAML_DIR = "/tmp/aims-{unix_timestamp}"


def run(cmd, err_msg="", exception=Exception):
    """
    Execute a subprocess command with standardized error handling.

    :param cmd: Command to execute as list of strings
    :param err_msg: Error message template (can include {stderr} placeholder)
    :param exception: Exception class to raise on failure
    :return: CompletedProcess object
    """
    LOGGER.debug(f"Running command: {' '.join(cmd)}")
    try:
        r = subprocess.run(cmd, capture_output=True)
        r.check_returncode()
    except subprocess.CalledProcessError as err:
        LOGGER.error(f"Command failed. Stderr: {r.stderr.decode('utf-8')}")
        raise exception(err_msg.format(stderr=r.stderr.decode('utf-8'))) from err

    return r


def configure_kubeconfig(cluster_name):
    """
    Sets environment variable for kubeconfig of a cluster.

    :param cluster_name: Cluster name/ID from DSS
    """
    client = dataiku.api_client()
    cluster = client.get_cluster(cluster_name)
    cluster_settings = cluster.get_settings().settings

    # Don't set if cluster is unmanaged (uses default kubeconfig location)
    if not cluster_settings["type"] == "manual":
        LOGGER.info(f"Configuring KUBECONFIG for managed cluster '{cluster_name}'.")
        kubeconfig_path = cluster_settings["data"]["kube_config_path"]
        os.environ["KUBECONFIG"] = kubeconfig_path
    else:
        LOGGER.info(f"Cluster '{cluster_name}' is unmanaged, using default kubeconfig.")


def get_gateway_namespace():
    """
    Fetch the namespace of the 'https' gateway from the cluster.
    Uses KUBECONFIG environment variable set by configure_kubeconfig().

    :return: Gateway namespace or None if not found
    """
    try:
        # Build kubectl command (uses KUBECONFIG env var)
        cmd = ['kubectl', 'get', 'gateway', '-A', '-o', 'json']

        # Execute command
        result = run(cmd, err_msg="Failed to get gateway: {stderr}")
        gateways = json.loads(result.stdout.decode('utf-8'))

        # Find https gateway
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

    except json.JSONDecodeError as e:
        LOGGER.error(f"Failed to parse gateway output: {str(e)}")
        return None
    except Exception as e:
        LOGGER.error(f"Error getting gateway namespace: {str(e)}")
        return None


def write_aims_yaml_tmpfile(aims_service_yaml):
    """
    Write AIMS service YAML to a temporary file.

    :param aims_service_yaml: YAML content as string
    :return: Path to the temporary YAML file
    """
    aims_yaml_dir = AIMS_YAML_DIR.format(unix_timestamp=int(time.time()))
    LOGGER.debug(f"Creating temporary directory for AIMS YAML: {aims_yaml_dir}")
    os.mkdir(aims_yaml_dir)

    aims_yaml_path = aims_yaml_dir + "/" + AIMS_YAML_FILENAME
    with open(aims_yaml_path, 'w+') as f:
        f.write(aims_service_yaml)

    LOGGER.debug(f"Wrote AIMS YAML to {aims_yaml_path}")
    return aims_yaml_path


def create_or_update_hf_secret(namespace, secret_name, hf_token):
    """
    Create or update a Kubernetes secret for HuggingFace authentication.

    :param namespace: Kubernetes namespace where secret should be created
    :param secret_name: Name of the secret
    :param hf_token: HuggingFace authentication token
    :return: True if successful, raises exception otherwise
    """
    LOGGER.info(f"Creating/updating HuggingFace secret '{secret_name}' in namespace '{namespace}'")

    # Check if secret already exists
    check_cmd = ["kubectl", "get", "secret", secret_name, "-n", namespace]
    try:
        run(check_cmd, err_msg="Secret does not exist: {stderr}")
        secret_exists = True
        LOGGER.debug(f"Secret '{secret_name}' already exists, will update it")
    except Exception:
        secret_exists = False
        LOGGER.debug(f"Secret '{secret_name}' does not exist, will create it")

    # Delete existing secret if it exists (easier than patching)
    if secret_exists:
        delete_cmd = ["kubectl", "delete", "secret", secret_name, "-n", namespace]
        try:
            run(delete_cmd, err_msg="Failed to delete existing secret: {stderr}")
            LOGGER.debug(f"Deleted existing secret '{secret_name}'")
        except Exception as e:
            LOGGER.warning(f"Could not delete existing secret: {str(e)}")

    # Create new secret with the token
    create_cmd = [
        "kubectl", "create", "secret", "generic", secret_name,
        f"--from-literal=token={hf_token}",
        "-n", namespace
    ]

    try:
        run(create_cmd, err_msg="Failed to create HuggingFace secret: {stderr}")
        LOGGER.info(f"Successfully created HuggingFace secret '{secret_name}' in namespace '{namespace}'")
        return True
    except Exception as e:
        LOGGER.error(f"Failed to create HuggingFace secret: {str(e)}")
        raise
