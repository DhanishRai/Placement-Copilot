class MarketError(Exception):
    """Base class for job-market collection failures."""


class MarketConfigurationError(MarketError): pass
class InvalidMarketQueryError(MarketError): pass
class MarketProviderError(MarketError): pass
class MarketAuthenticationError(MarketProviderError): pass
class MarketRateLimitError(MarketProviderError): pass
class MarketTimeoutError(MarketProviderError): pass
class InvalidMarketResponseError(MarketProviderError): pass


class MarketAnalysisError(MarketError):
    """Base class for structured job-description analysis failures."""


class InvalidMarketAnalysisInputError(MarketAnalysisError): pass
class LiveMarketAnalysisNotAllowedError(MarketAnalysisError): pass


class MarketAnalysisDiagnosticError(MarketAnalysisError):
    """Failure carrying sanitized model/batch/provider diagnostics."""

    def __init__(self, message: str, *, original_exception_type: str | None = None,
                 http_status: int | None = None, category: str = "analysis",
                 batch_number: int | None = None, batch_count: int | None = None,
                 model_name: str | None = None, reason_code: str | None = None,
                 posting_id: str | None = None):
        super().__init__(message)
        self.original_exception_type = original_exception_type
        self.http_status = http_status
        self.category = category
        self.batch_number = batch_number
        self.batch_count = batch_count
        self.model_name = model_name
        self.reason_code = reason_code
        self.posting_id = posting_id


class MarketAnalysisConfigurationError(MarketAnalysisDiagnosticError): pass
class MarketAnalysisTimeoutError(MarketAnalysisDiagnosticError): pass
class InvalidMarketAnalysisResponseError(MarketAnalysisDiagnosticError): pass
class UnsupportedMarketEvidenceError(InvalidMarketAnalysisResponseError): pass
class MarketAnalysisBatchError(MarketAnalysisDiagnosticError): pass
