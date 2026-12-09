"""Exception hierarchy. Messages are safe to show to MCP clients."""

from __future__ import annotations


class HuntingMCPError(Exception):
    """Base class for all expected application errors."""

    code = "error"


class ConfigurationError(HuntingMCPError):
    code = "invalid_configuration"


class RepositoryError(HuntingMCPError):
    code = "repository_error"


class PathSecurityError(HuntingMCPError):
    code = "path_rejected"


class IndexDataError(HuntingMCPError):
    """Index missing, incompatible or corrupted."""

    code = "index_error"


class IndexLockedError(HuntingMCPError):
    code = "index_locked"


class NotFoundError(HuntingMCPError):
    code = "not_found"


class InvalidRequestError(HuntingMCPError):
    code = "invalid_request"


class BackendUnavailableError(HuntingMCPError):
    code = "backend_unavailable"
