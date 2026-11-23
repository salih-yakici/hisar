"""Tek dosya yükleme işlevi (M5): Content-Length tavanı gövde okunmadan, eksik uzunluk, `file` alanı yok."""
from fastapi import FastAPI, Request
from httpx import ASGITransport, AsyncClient

from apps.portal_api.api.uploads import single_file
from hisar_core import errors


def _app() -> FastAPI:
    app = FastAPI()
    errors.install(app, "test")

    @app.post("/u")
    async def upload(request: Request):
        async with single_file(request, 10, errors.AppError("too_big", 413, "Dosya en fazla 10 bayt"), overhead=200) as file:
            return {"name": file.filename, "size": file.size, "data": (await file.read()).decode()}
    return app


async def test_single_file_limits_and_field():
    async with AsyncClient(transport=ASGITransport(app=_app()), base_url="http://t") as c:
        ok = await c.post("/u", files={"file": ("a.txt", b"merhaba")})
        assert ok.json() == {"name": "a.txt", "size": 7, "data": "merhaba"}
        big = await c.post("/u", files={"file": ("a.txt", b"x" * 400)})
        assert big.status_code == 413 and big.json()["error"]["code"] == "too_big"
        missing = await c.post("/u", files={"other": ("a.txt", b"x")})
        assert missing.status_code == 422
        no_length = await c.post("/u", content=b"x", headers={"content-type": "multipart/form-data; boundary=b",
                                                               "content-length": "abc"})
        assert no_length.status_code == 422
