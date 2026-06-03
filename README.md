# AMD AIMS Plugin for Dataiku

Deploy AMD AI Model Services (AIMs) to AMD Clusters attached in Dataiku.

## Features

- Deploy AIMS Services (add, inspect, remove)
- **Dynamic model discovery** - Automatically fetches available models with Ready status from the cluster
- Pod autoscaling configuration
- Multiple exposition modes (NodePort, Nginx Ingress)
- Custom image tag support (alternative to cluster model selection)
- Environment variables and node selector configuration

## Prerequisites

- AIMS Operator must be pre-installed on the AMD Cluster
- GPU Operator must be configured on the cluster
- Access to AMD repository for AIMS images

## Model Discovery

When deploying AIMS Services, the plugin automatically discovers available images from the cluster by:

1. Connecting to the selected cluster using its kubeconfig
2. Running `kubectl get aimclustermodels -o json` to fetch all AIM Cluster Models
3. Filtering to show only models with **Ready** status
4. Displaying the image URIs for selection (e.g., `amdenterpriseai/aim-qwen-qwen3-32b:0.8.5`)

The plugin internally stores both:
- **Image URI** - for display and container image reference
- **Model Name** - used when generating the AIMService YAML for deployment

## Service Deployment

When deploying an AIMS Service, the plugin generates an `AIMService` YAML manifest with:
```yaml
apiVersion: aim.eai.amd.com/v1alpha1
kind: AIMService
metadata:
  name: <service_name>
  namespace: <selected_namespace>
spec:
  model:
    image: <selected_image_uri>
```

This YAML is generated and displayed for user review before deployment.

## Directory Structure

```
dku-amd-aims-plugin/
├── plugin.json                              # Plugin metadata
├── python-lib/
│   └── dku_amd_aims/
│       ├── __init__.py
│       └── aims_macro/
│           ├── __init__.py
│           ├── exceptions.py                # Custom exception classes
│           ├── utils.py                     # Utility functions
│           └── aims_services.py             # AIMS Services management
├── python-runnables/
│   └── aims-deployer/
│       ├── runnable.json                    # Macro definition
│       ├── runnable.py                      # Main runnable implementation
│       └── aims_deploy_model_choices.py     # Parameter setup
├── parameter-sets/
│   ├── self-hosted-credentials.json         # Registry credentials
│   └── aims-env-vars.json                   # Environment variables
├── code-env/
│   └── python/
│       └── desc.json                        # Python dependencies
└── tests/                                   # Test suite
```

## Implementation Plan

### Phase 1: Core Infrastructure (Complete)
- ✅ Plugin metadata and configuration
- ✅ Base directory structure
- ✅ Exception handling
- ✅ Utility functions
- ✅ Parameter definitions (services only)

### Phase 2: AIMS Services (In Progress)
- [ ] Add AIMS Services deployment
- [ ] Service inspection
- [ ] Service removal
- [ ] Image source handling

### Phase 3: Testing & Documentation
- [ ] Unit tests
- [ ] Integration tests
- [ ] User documentation

## Requirements

- Python 3.8+
- Kubernetes 1.20+
- Helm 3.0+
- AIMS Operator pre-installed on cluster
- GPU Operator configured on cluster
- Access to AMD repository for AIMS images
