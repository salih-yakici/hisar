"""Ortak hata biçimi: {"error": {"code", "message", "request_id"}} (docs/03)."""
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

REQUEST_ID_HEADER = "x-request-id"


class AppError(Exception):
    def __init__(self, code: str, status: int, message: str = "") -> None:
        super().__init__(code)
        self.code, self.status, self.message = code, status, message or code


def _body(code: str, message: str, request_id: str) -> dict:
    return {"error": {"code": code, "message": message, "request_id": request_id}}


def install(app: FastAPI) -> None:
    """İstek kimliği ara katmanı + hata işleyicileri."""

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        rid = uuid.uuid4().hex
        request.state.request_id = rid
        response = await call_next(request)
        response.headers[REQUEST_ID_HEADER] = rid
        return response

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        rid = getattr(request.state, "request_id", "")
        return JSONResponse(_body(exc.code, exc.message, rid), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        """FastAPI'nin {"detail": ...} biçimi yerine standart biçim; girdi değeri yansıtılmaz."""
        rid = getattr(request.state, "request_id", "")
        body = _body("validation_error", "İstek gövdesi geçersiz", rid)
        body["error"]["details"] = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "issue": e["type"]} for e in exc.errors()
        ]
        return JSONResponse(body, status_code=422)
