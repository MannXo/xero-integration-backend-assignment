import uuid
import time
from loguru import logger
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace_id = str(uuid.uuid4())
        start_time = time.time()

        # Bind trace_id to logger for this request
        with logger.contextualize(trace_id=trace_id):
            logger.info(f"Incoming request: {request.method} {request.url.path}")

            response = await call_next(request)

            process_time = time.time() - start_time
            logger.info(
                f"Request completed: {request.method} {request.url.path} "
                f"({response.status_code}) in {process_time:.2f}s"
            )

            return response
