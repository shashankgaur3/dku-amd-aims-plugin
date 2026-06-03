"""Exception classes for AIMS macro operations"""


class AIMMacroException(Exception):
    """Base exception for AIMS macro operations"""
    pass


class ClusterNotRunningError(AIMMacroException):
    """Raised when cluster is not in running state"""
    pass


class ActionNotDefinedError(AIMMacroException):
    """Raised when action is not defined"""
    pass


class KubernetesOperationError(AIMMacroException):
    """Raised when Kubernetes operation fails"""
    pass


class NamespaceError(AIMMacroException):
    """Raised when namespace operation fails"""
    pass
