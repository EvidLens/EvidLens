"""
EvidLens Price Oracle - Exceptions
Single source of truth for all Price Oracle errors.
Router converts these to clean HTTP responses, never raw tracebacks.
"""

class PriceOracleError(Exception):
    """Base error for Price Oracle. All other errors inherit from this."""

    def __init__(self, message: str, code: str = "price_oracle_error", status_code: int = 400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)

class CommodityNotFound(PriceOracleError):
    def __init__(self, code: str):
        super().__init__(f"Commodity '{code}' not found", "commodity_not_found", 404)

class InsufficientData(PriceOracleError):
    def __init__(self, detail: str):
        super().__init__(detail, "insufficient_data", 404)

class PermissionDenied(PriceOracleError):
    def __init__(self, detail: str = "Permission denied"):
        super().__init__(detail, "permission_denied", 403)

class PlanLimitExceeded(PriceOracleError):
    def __init__(self, detail: str = "Plan limit exceeded. Upgrade to Professional or Enterprise."):
        super().__init__(detail, "plan_limit_exceeded", 402)

class InvalidUnit(PriceOracleError):
    def __init__(self, detail: str):
        super().__init__(detail, "invalid_unit", 400)

class InvalidPrice(PriceOracleError):
    def __init__(self, detail: str):
        super().__init__(detail, "invalid_price", 400)

class SourceUnavailable(PriceOracleError):
    def __init__(self, detail: str = "Price source unavailable. Showing last good price with STALE badge."):
        super().__init__(detail, "source_unavailable", 503)

class StaleData(PriceOracleError):
    def __init__(self, detail: str = "Price data is stale (>7 days). Verify with 2 suppliers before purchase."):
        super().__init__(detail, "stale_data", 200)

class ApiKeyInvalid(PriceOracleError):
    def __init__(self, detail: str = "Invalid or rate-limited API key."):
        super().__init__(detail, "api_key_invalid", 401)

class ApiRateLimited(PriceOracleError):
    def __init__(self, detail: str = "API rate limit exceeded for today."):
        super().__init__(detail, "api_rate_limited", 429)

class ValidationError(PriceOracleError):
    def __init__(self, detail: str):
        super().__init__(detail, "validation_error", 422)

class ExportFailed(PriceOracleError):
    def __init__(self, detail: str = "Export failed. Try again or contact support."):
        super().__init__(detail, "export_failed", 500)

class SyncFailed(PriceOracleError):
    def __init__(self, detail: str):
        super().__init__(detail, "sync_failed", 502)
