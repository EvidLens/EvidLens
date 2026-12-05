"""Domain exceptions mapped to HTTP responses."""
class CountyMapperError(Exception):
    pass
class ResourceNotFound(CountyMapperError):
    pass
class ValidationFailure(CountyMapperError):
    pass
class PermissionDenied(CountyMapperError):
    pass
