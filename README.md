# AMD AIMS Plugin for Dataiku

Deploy and manage AMD AI Model Services (AIMS) on Kubernetes clusters directly from Dataiku.

## Features

- **Deploy AIMS Services** - Create new AI model service deployments on your cluster
- **Inspect AIMS Services** - View running services with status, endpoints, and model information
- **Remove AIMS Services** - Delete services from the cluster
- **Dynamic Model Discovery** - Automatically fetches available models with Ready status from the cluster
- **Flexible Image Selection** - Choose between cluster-available models or provide custom image paths
- **HuggingFace Authentication** - Support for gated models requiring HuggingFace tokens
- **Gateway Integration** - Automatic routing configuration with Kubernetes Gateway API
- **Multi-namespace Support** - Deploy services to any namespace on the cluster

## Prerequisites

- **Dataiku Cluster Connection** - Cluster must be configured in Dataiku with valid kubeconfig
- **AIM Engine** - installed on your cluster
- **AMD GPUs** - available in the cluster

## How It Works

### Model Discovery

When deploying AIMS Services, the plugin automatically discovers available models from the cluster:

1. Connects to the selected cluster using its kubeconfig
2. Executes `kubectl get aimclustermodels -o json` to fetch all AIMClusterModel resources
3. Filters to show only models with **Ready** status (Differnt images of models are available for differnt AMD GPUs)
4. Extracts model information from the cluster model definitions:
   - Image URI (e.g., `amdenterpriseai/aim-qwen-qwen3-32b:0.10.0`)
   - Model title (e.g., `Qwen3 32B`)

Alternatively, users can provide a **custom image path** if they want to use an image not listed in the cluster.

### Service Deployment

When deploying an AIMS Service, the plugin:

1. Generates an `AIMService` YAML manifest with routing configuration:
```yaml
apiVersion: aim.eai.amd.com/v1alpha1
kind: AIMService
metadata:
  name: <service_name>
  namespace: <namespace>
spec:
  model:
    image: <image_uri>
  routing:
    enabled: true
    gatewayRef:
      name: https
      namespace: <gateway_namespace>
```

2. Writes the YAML to a temporary file
3. Applies it to the cluster using `kubectl apply -f <yaml_file>`
4. Returns deployment status with success/failure message

### HuggingFace Authentication

For gated models that require HuggingFace authentication:

1. **Enable HF Auth** - Check the "Require HuggingFace Authentication" option when deploying
2. **Provide Credentials** - Select or create a HuggingFace credentials preset containing your HF token
3. **Secret Creation** - The plugin automatically:
   - Creates a Kubernetes secret named `huggingface-creds-{service_name}` in the deployment namespace
   - Stores the HF token securely in the secret
   - Configures the AIMService to use the secret via environment variable:

```yaml
spec:
  model:
    image: <image_uri>
  env:
    - name: HF_TOKEN
      valueFrom:
        secretKeyRef:
          name: huggingface-creds-{service_name}
          key: token
```

4. **Secret Management** - If a secret already exists, it will be updated with the new token

**To obtain a HuggingFace token:**
1. Create an account at https://huggingface.co
2. Navigate to Settings > Access Tokens
3. Create a new token with read permissions
4. Add the token to Dataiku's HuggingFace Credentials parameter set

### Service Inspection

When inspecting services, the plugin:

1. Executes `kubectl get aimservice -n <namespace> -o json` to list all services
2. For each running service, fetches the endpoint URL by:
   - Getting the gateway IP from the `https` gateway in `kgateway-system` namespace
   - Getting the HTTPRoute path configured for the service
   - Constructing the endpoint: `https://aim.<gateway_ip>.nip.io<route_path>/v1`
3. Returns an HTML table with service details:
   - Service name
   - Namespace
   - Model image
   - Status (color-coded)
   - Endpoint URL (clickable for running services)

### Service Removal

When removing a service, the plugin:

1. Executes `kubectl delete aimservice <service_name> -n <namespace>`
2. Returns success/failure status with kubectl output

## Directory Structure

```
dku-amd-aims-plugin/
├── plugin.json                              # Plugin metadata and icon configuration
├── python-lib/
│   └── dku_amd_aims/
│       ├── __init__.py
│       └── aims_macro/
│           ├── __init__.py
│           ├── exceptions.py                # Custom exception classes (ActionNotDefinedError)
│           ├── utils.py                     # Utility functions (run, configure_kubeconfig, etc.)
│           └── aims_services.py             # YAML generation and endpoint helpers
├── python-runnables/
│   └── aims-deployer/
│       ├── runnable.json                    # Macro UI definition and parameters
│       └── runnable.py                      # Main runnable implementation (add/inspect/remove)
├── resource/
│   └── aims_deploy_model_choices.py         # Dynamic parameter choices for model selection
├── parameter-sets/
│   └── huggingface-credentials.json         # HuggingFace token parameter set
└── code-env/
    └── python/
        ├── desc.json                        # Python environment configuration
        └── spec/
            └── requirements.txt             # Python dependencies (pyyaml)
```

## Technical Implementation

### Architecture

The plugin follows a modular architecture with clear separation of concerns:

- **utils.py** - Core utilities including:
  - `run()` - Centralized subprocess command execution with standardized error handling
  - `configure_kubeconfig()` - Sets KUBECONFIG environment variable for cluster access
  - `get_gateway_namespace()` - Discovers the gateway namespace in the cluster
  - `write_aims_yaml_tmpfile()` - Creates temporary YAML files for deployment
  - `create_or_update_hf_secret()` - Manages HuggingFace authentication secrets

- **aims_services.py** - Service management functions:
  - `generate_service_yaml()` - Generates AIMService YAML with routing and HF auth configuration
  - `get_service_endpoint()` - Constructs service endpoint URLs from gateway and route info

- **runnable.py** - Main orchestration with three action handlers:
  - `_add_aims_services()` - Deploy new services
  - `_inspect_aims_services()` - List and inspect running services
  - `_remove_aims_services()` - Delete services from cluster

- **aims_deploy_model_choices.py** - Dynamic parameter loading:
  - Fetches available models from cluster
  - Filters by Ready status
  - Returns formatted choices for UI dropdown

## Usage

### 1. Configure HuggingFace Credentials (Optional)

If you plan to deploy gated models:
- Go to Administration > Settings > Parameter Sets
- Create a new "HuggingFace Credentials" preset
- Enter your HuggingFace token
- Save the preset

### 2. Deploy a Service

1. Select the **AIMS Services: Deploy** action
2. Choose your cluster
3. Select image source:
   - **Available Models**: Select from cluster's ready models
   - **Custom Image**: Provide a custom image path
4. Enter a unique service name
5. Specify the Kubernetes namespace (default: `aims-services`)
6. **(Optional)** Enable HuggingFace authentication if deploying a gated model:
   - Check "Require HuggingFace Authentication"
   - Select your HuggingFace credentials preset
7. Click **Run Macro**

### 3. Inspect Services

1. Select the **AIMS Services: Inspect** action
2. Choose your cluster
3. Specify the namespace to inspect
4. Click **Run Macro**
5. View table with service details including endpoints

### 4. Remove a Service

1. Select the **AIMS Services: Remove** action
2. Choose your cluster
3. Specify the namespace
4. Enter the service name to delete
5. Click **Run Macro**
