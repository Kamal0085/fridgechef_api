"""Response format and error handling, kept from the Assignment 2 API.

Success: {"success": true, "message": ..., "data": ..., "meta"?: ...}
Error:   {"success": false, "error": {"code": ..., "message": ..., "details"?: [...]}}
"""
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def success(message, data, status=200, meta=None):
    body = {"success": True, "message": message, "data": data}
    if meta is not None:
        body["meta"] = meta
    return JSONResponse(body, status_code=status)


def failure(status, code, message, details=None):
    error = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return JSONResponse({"success": False, "error": error}, status_code=status)


def register_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error_handler(request, exc):
        return failure(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(request, exc):
        details = []
        for entry in exc.errors():
            field = ".".join(str(item) for item in entry["loc"] if item != "body") or "body"
            details.append({"field": field, "message": entry["msg"]})
        return failure(400, "VALIDATION_ERROR", "Invalid request parameters.", details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request, exc):
        codes = {404: ("NOT_FOUND", "Endpoint not found."), 405: ("METHOD_NOT_ALLOWED", "Method not allowed.")}
        code, message = codes.get(exc.status_code, ("HTTP_ERROR", "Request failed."))
        return failure(exc.status_code, code, message)

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request, exc):
        return failure(500, "INTERNAL_ERROR", "An unexpected server error occurred.")
