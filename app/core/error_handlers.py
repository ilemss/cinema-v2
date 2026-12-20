import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, DataError, IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppException, ErrorCode

logger = logging.getLogger(__name__)


def internal_server_error_response(request_id: str | None = None) -> JSONResponse:
    headers = {"X-Request-ID": request_id} if request_id else None
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": ErrorCode.INTERNAL_SERVER_ERROR.value,
                "message": "Внутренняя ошибка сервера",
                "field": None,
                "details": {},
            }
        },
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.to_dict()},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        first_field = None
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", []) if part not in ("body", "query", "path")]
            field_name = ".".join(loc) if loc else None
            if first_field is None and field_name is not None:
                first_field = field_name
            errors.append(
                {
                    "field": field_name,
                    "message": err.get("msg", "Некорректное значение"),
                    "type": err.get("type", "value_error"),
                }
            )
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": ErrorCode.VALIDATION_ERROR.value,
                    "message": "Ошибка валидации данных",
                    "field": first_field,
                    "details": {"errors": errors},
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = ErrorCode.NOT_FOUND if exc.status_code == 404 else ErrorCode.HTTP_ERROR
        if exc.status_code == 401:
            code = ErrorCode.UNAUTHORIZED
        elif exc.status_code == 403:
            code = ErrorCode.FORBIDDEN
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": code.value,
                    "message": str(exc.detail),
                    "field": None,
                    "details": {},
                }
            },
            headers=exc.headers,
        )

    @app.exception_handler(IntegrityError)
    async def integrity_exception_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("Database integrity error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=409,
            content={
                "error": {
                    "code": ErrorCode.CONFLICT.value,
                    "message": "Конфликт данных в базе",
                    "field": None,
                    "details": {},
                }
            },
        )

    @app.exception_handler(DataError)
    async def data_exception_handler(request: Request, exc: DataError) -> JSONResponse:
        logger.warning("Database data error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "code": ErrorCode.VALIDATION_ERROR.value,
                    "message": "Некорректное значение параметра",
                    "field": None,
                    "details": {},
                }
            },
        )

    @app.exception_handler(DBAPIError)
    async def dbapi_exception_handler(request: Request, exc: DBAPIError) -> JSONResponse:
        if "DataError" in str(exc):
            logger.warning("Database parameter error on %s %s: %s", request.method, request.url.path, exc)
            return JSONResponse(
                status_code=400,
                content={
                    "error": {
                        "code": ErrorCode.VALIDATION_ERROR.value,
                        "message": "Некорректное значение параметра",
                        "field": None,
                        "details": {},
                    }
                },
            )
        logger.exception("Database error on %s %s", request.method, request.url.path)
        request_id = getattr(request.state, "request_id", None)
        return internal_server_error_response(request_id)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        request_id = getattr(request.state, "request_id", None)
        return internal_server_error_response(request_id)
