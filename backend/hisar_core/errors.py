"""Ortak hata biçimi: {"error": {"code", "message", "request_id"}} (docs/03) + istek logu (ADR-016)."""
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from hisar_core import metrics
from hisar_core.log import request_id_var, tenant_id_var

REQUEST_ID_HEADER = "x-request-id"
log = logging.getLogger("hisar.http")


def bind_tenant(request: Request, tenant_id: object) -> None:
    """Kimlik çözülünce çağrılır: sonraki log satırları ve istek logu kiracıyı taşır.
    (Ara katman alt görevin bağlam değişkenini göremez; istek logu request.state'ten okur.)"""
    request.state.tenant_id = str(tenant_id)
    tenant_id_var.set(str(tenant_id))


class AppError(Exception):
    def __init__(self, code: str, status: int, message: str = "") -> None:
        super().__init__(code)
        self.code, self.status, self.message = code, status, message or code


def _body(code: str, message: str, request_id: str) -> dict:
    return {"error": {"code": code, "message": message, "request_id": request_id}}


def install(app: FastAPI, service: str, metrics_port: int | None = None) -> None:
    """İstek kimliği + istek logu + metrik ara katmanı ve hata işleyicileri."""
    metrics.install(app, metrics_port)

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        rid = uuid.uuid4().hex
        request.state.request_id = rid
        request_id_var.set(rid)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers[REQUEST_ID_HEADER] = rid
            return response
        except Exception:
            # Beklenmeyen hata en dış katmanda işlenir (bu satırdan SONRA); kodu burada işaretle
            request.state.error_code = "internal_error"
            raise
        finally:
            elapsed = time.perf_counter() - started
            metrics.observe(service, request, status, elapsed)
            if request.url.path != metrics.METRICS_PATH:  # kazıma her 15 sn: log gürültüsü
                # Yol sorgusuz (callback'te code/state var); gövde ASLA
                log.info(
                    "http.request",
                    extra={
                        "method": request.method,
                        "path": request.url.path,
                        "status": status,
                        "duration_ms": round(elapsed * 1000, 1),
                        **({"tenant_id": request.state.tenant_id} if hasattr(request.state, "tenant_id") else {}),
                        **({"error_code": request.state.error_code} if hasattr(request.state, "error_code") else {}),
                    },
                )

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        rid = getattr(request.state, "request_id", "")
        request.state.error_code = exc.code   # istek logunda: alarm kuralları koda göre süzer
        return JSONResponse(_body(exc.code, exc.message, rid), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        """FastAPI'nin {"detail": ...} biçimi yerine standart biçim; girdi değeri yansıtılmaz."""
        rid = getattr(request.state, "request_id", "")
        request.state.error_code = "validation_error"
        body = _body("validation_error", "İstek gövdesi geçersiz", rid)
        body["error"]["details"] = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "issue": e["type"]} for e in exc.errors()
        ]
        return JSONResponse(body, status_code=422)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        """Beklenmeyen hata: ayrıntı loga (istek kimliğiyle), istemciye yalnızca kod + kimlik."""
        rid = getattr(request.state, "request_id", "")
        request.state.error_code = "internal_error"
        log.error("http.unhandled_error", exc_info=exc)
        return JSONResponse(_body("internal_error", "Beklenmeyen bir hata oluştu", rid), status_code=500)
