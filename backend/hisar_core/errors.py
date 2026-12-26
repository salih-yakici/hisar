"""Ortak hata biçimi: {"error": {"code", "message", "request_id"}} (docs/03) + istek logu (ADR-016).

Paylaşılan altyapı kodlarının kataloğu (`Shared`, `SHARED`) ve iç servis hatasının aktarım kuralı (`relay`) burada
(DZ4 adım 2, ADR-095). Modüle özgü kodlar ve aktarım izin tabloları modülde kalır (B6); her kodun tek HTTP durumu
taşıdığını kod standardı S4 testi denetler (`tests/code_standard_rules.py`)."""
import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping
from enum import StrEnum
from http import HTTPStatus
from types import MappingProxyType

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from hisar_core import metrics
from hisar_core.json_values import is_array, is_object
from hisar_core.log import request_id_var, tenant_id_var

REQUEST_ID_HEADER = "x-request-id"
SHOULD_RETRY_HEADER = "x-should-retry"      # OpenAI SDK'sı durum kodundan önce buna bakar (CY2)
log = logging.getLogger("hisar.http")


def bind_tenant(request: Request, tenant_id: object) -> None:
    """Kimlik çözülünce çağrılır: sonraki log satırları ve istek logu kiracıyı taşır.
    (Ara katman alt görevin bağlam değişkenini göremez; istek logu request.state'ten okur.)"""
    request.state.tenant_id = str(tenant_id)
    tenant_id_var.set(str(tenant_id))


_REQUEST_ID = re.compile(r"[0-9a-f]{32}")


class Shared(StrEnum):
    """Birden çok modülün paylaştığı altyapı hata kodları (ADR-095). İş kavramı taşıyan kod buraya girmez (B6)."""

    NOT_FOUND = "not_found"
    INVALID_API_KEY = "invalid_api_key"
    IDENTITY_UNAVAILABLE = "identity_unavailable"
    GATEWAY_UNAVAILABLE = "gateway_unavailable"
    GATEWAY_REJECTED = "gateway_rejected"
    MODEL_TIMEOUT = "model_timeout"
    CONTEXT_TOO_LONG = "context_too_long"
    CONTENT_BLOCKED = "content_blocked"
    BUDGET_EXCEEDED = "budget_exceeded"
    QUOTA_EXCEEDED = "quota_exceeded"
    CHAT_MODEL_NOT_ALLOWED = "chat_model_not_allowed"
    VOICE_MODEL_NOT_ALLOWED = "voice_model_not_allowed"


# Kod → (HTTP durumu, varsayılan mesaj); docs/03 hata tablolarıyla aynı (tests/test_error_codes.py)
SHARED: Mapping[Shared, tuple[int, str]] = MappingProxyType({
    Shared.NOT_FOUND: (404, "Bulunamadı"),
    Shared.INVALID_API_KEY: (401, "API anahtarı geçersiz"),
    Shared.IDENTITY_UNAVAILABLE: (502, "Kimlik sağlayıcıya ulaşılamıyor"),
    Shared.GATEWAY_UNAVAILABLE: (502, "Model geçidine ulaşılamıyor"),
    Shared.GATEWAY_REJECTED: (400, "İstek model geçidi tarafından reddedildi"),
    Shared.MODEL_TIMEOUT: (504, "Model zamanında yanıt vermedi"),
    Shared.CONTEXT_TOO_LONG: (400, "Konuşma ve dokümanlar modelin bağlam sınırını aşıyor"),
    Shared.CONTENT_BLOCKED: (400, "İleti kurumun koruma kuralına takıldı"),
    Shared.BUDGET_EXCEEDED: (429, "Bütçe doldu; dönem başında yenilenir"),
    Shared.QUOTA_EXCEEDED: (429, "Hız sınırı aşıldı"),
    Shared.CHAT_MODEL_NOT_ALLOWED: (403, "Kurumun bu modele erişim izni yok"),
    Shared.VOICE_MODEL_NOT_ALLOWED: (403, "Bu anahtarın ses modeline erişim izni yok"),
})

RELAY_STATUS = 502              # aktarılamayan iç servis hatası: üst servis bozuk yanıt verdi (ADR-095)
RELAY_MESSAGE_MAX = 600         # kurumun ret metni en çok 500 + pay (KYR)
RELAY_DETAILS_MAX = 10
_DETAIL_TEXT = re.compile(r"[A-Za-z0-9_.:-]{1,64}")


class AppError(Exception):
    """`details`: istemcinin gösterebileceği yapılandırılmış ek bilgi ({field, issue}), ör. koruma kuralının
    etiketi ({"field": "rule", "issue": "TCKN"}). İçerik ya da iç ayrıntı buraya yazılmaz.

    `no_retry` (CY2): istek yinelenirse yapılmış işlem ikinci kez yapılabilir; yanıt `x-should-retry: false` taşır.
    Beklenmeyen hatayı bu bilgiyle dönmek için `raise AppError("internal_error", 500, …, no_retry=True) from exc`:
    ortak işleyici asıl hatayı yine `http.unhandled_error` olarak loglar."""

    def __init__(self, code: str, status: int, message: str = "",
                 details: list[dict[str, str]] | None = None, *, no_retry: bool = False) -> None:
        super().__init__(code)
        self.code, self.status, self.message = code, status, message or code
        self.details, self.no_retry = details or [], no_retry

    @classmethod
    def shared(cls, code: Shared, message: str | None = None,
               details: list[dict[str, str]] | None = None) -> "AppError":
        """Paylaşılan altyapı kodu: durum katalogdan (`SHARED`), mesaj verilmezse varsayılanı."""
        status, default = SHARED[code]
        return cls(code.value, status, message or default, details)


def relay(status: int, body: object, fallback: str, allow: Mapping[str, int]) -> AppError:
    """İç servisin hata gövdesini (`{"error": {code, message, details}}`) aktarır (ADR-095):
    - yalnızca çağıranın izin tablosundaki (`allow`, modülde tanımlı) kod geçer, durumu tablodan;
    - yukarının 5xx'i, tanınmayan kod ya da okunamayan gövde `fallback` (502);
    - mesaj iç servisin metnidir (bizim metnimiz), kesilerek; `details` yalnızca süzülmüş {field, issue};
    - yazmanın sonucu (`write_outcome`) kod değişse de kalır ve hata "yinelenmez" olur (CY2 Y7)."""
    error = body.get("error") if is_object(body) else None
    code = error.get("code") if is_object(error) else None
    write = write_outcome(error.get("details") if is_object(error) else None)
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR or not is_object(error) or not isinstance(code, str) \
            or code not in allow:
        return AppError(fallback, RELAY_STATUS, f"İç servis yanıtı kullanılamadı (HTTP {status})", write,
                        no_retry=bool(write))
    message = str(error.get("message") or "")[:RELAY_MESSAGE_MAX]
    return AppError(code, allow[code], message, _relayed_details(error.get("details")), no_retry=bool(write))


def write_outcome(details: object) -> list[dict[str, str]]:
    """Hata ayrıntısından yalnızca yazmanın sonucu: `{field: "write", issue: "done" | "no_reply"}` satırı, yoksa boş."""
    rows = [{"field": "write", "issue": issue} for issue in ("done", "no_reply")]
    return [r for r in rows if is_array(details) and r in details][-1:]


def _relayed_details(raw: object) -> list[dict[str, str]]:
    items = raw if is_array(raw) else []
    return [{"field": field, "issue": issue} for d in items
            if is_object(d) and isinstance(field := d.get("field"), str) and isinstance(issue := d.get("issue"), str)
            and _DETAIL_TEXT.fullmatch(field) and _DETAIL_TEXT.fullmatch(issue)][:RELAY_DETAILS_MAX]


def _body(code: str, message: str, request_id: str,
          details: list[dict[str, str]] | None = None) -> dict[str, dict[str, object]]:
    error: dict[str, object] = {"code": code, "message": message, "request_id": request_id}
    if details:
        error["details"] = details
    return {"error": error}


def install(app: FastAPI, service: str, metrics_port: int | None = None, *, adopt_request_id: bool = False) -> None:
    """İstek kimliği + istek logu + metrik ara katmanı ve hata işleyicileri.

    `adopt_request_id`: gelen `x-request-id` (32 küçük onaltılık) korunur — portal-api'nin kimliği agent-service'e
    geçer, kullanıcının gördüğü referans koduyla iki servisin logu ve koşu kaydı aynı kimliği taşır. Biçim dışı
    değer yok sayılır (log enjeksiyonu yok); yalnızca kendi kimliğini taşıması, istemciye bir yetki vermez."""
    metrics.install(app, metrics_port)

    @app.middleware("http")
    async def request_id(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "") if adopt_request_id else ""
        rid = incoming if _REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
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
        if exc.code == "internal_error" and exc.__cause__ is not None:
            log.error("http.unhandled_error", exc_info=exc.__cause__)
        return JSONResponse(_body(exc.code, exc.message, rid, exc.details), status_code=exc.status,
                            headers={SHOULD_RETRY_HEADER: "false"} if exc.no_retry else None)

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
