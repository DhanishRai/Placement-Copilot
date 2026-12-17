class ProfilerError(Exception):
    """Base class for profiler failures."""


class ProfilerConfigurationError(ProfilerError):
    pass


class ProfilerProviderError(ProfilerError):
    """Provider failure with safe diagnostic metadata (never stores raw messages)."""

    def __init__(self, message: str, *, original_exception_type: str | None = None,
                 http_status: int | None = None, category: str = "provider"):
        super().__init__(message)
        self.original_exception_type = original_exception_type
        self.http_status = http_status
        self.category = category


class ProfilerTimeoutError(ProfilerProviderError):
    pass


class ProfilerRateLimitError(ProfilerProviderError):
    pass


class InvalidProfileResponseError(ProfilerError):
    pass
