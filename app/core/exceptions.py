from fastapi import HTTPException, status

class XeroInvoiceProcessorException(Exception):
    """Base exception for the application"""
    pass

class FileProcessingError(XeroInvoiceProcessorException):
    """Raised when file processing fails"""
    pass

class XeroAPIError(XeroInvoiceProcessorException):
    """Raised when Xero API calls fail"""
    pass

class AuthenticationError(XeroInvoiceProcessorException):
    """Raised when authentication fails"""
    pass

# Exception handlers
async def xero_api_exception_handler(request, exc: XeroAPIError):
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Xero API error: {str(exc)}"
    )

async def file_processing_exception_handler(request, exc: FileProcessingError):
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=f"File processing error: {str(exc)}"
    )