"""Kod çalıştırma araçları (ADR-042): sandbox oturumunu bir çalıştırma boyunca yönetir.

- Oturum İLK kod aracında açılır (gerekmezse hiç açılmaz); çalıştırma bitince `finish` ile kapanır.
- Açılışta girdiler kopyalanır: seçili görev skill'lerinin dosyaları (`skills/<slug>/…`) ve kod çalıştırması için
  saklanmış ham sohbet ekleri (`girdi/<ad>`).
- `finish`: `cikti/` altındaki dosyalar (sayı ve boyut sınırıyla) kurumun nesne deposuna kaydedilir ve
  kullanıcıya indirme olarak döner. Kod ve çıktı loglanmaz (kural 4).
"""
from __future__ import annotations

import logging
import mimetypes
import posixpath
import re
from collections.abc import Awaitable, Callable
from uuid import UUID

from agent_service.ports import ExecOutcome, GeneratedFile, Sandbox
from hisar_core.errors import AppError

log = logging.getLogger("hisar.agent")

CODE_TOOLS = ("kod_calistir", "dosya_yaz", "dosya_oku", "dosyalari_listele")
OUTPUT_DIR = "cikti"
CODE_MAX = 40_000
READ_TEXT_MAX = 20_000
WRITE_MAX = 2_000_000
OUTPUT_TO_MODEL = 6_000

SCHEMAS: dict[str, dict] = {
    "kod_calistir": {
        "description": "Yalıtılmış çalışma alanında (/workspace) kod çalıştırır: Python (pandas, numpy, openpyxl, "
                       "xlsxwriter, matplotlib, reportlab, python-docx kurulu) ya da bash. Ağ yok, paket "
                       "kurulamaz. Kullanıcıya verilecek dosyaları cikti/ klasörüne yaz. Çıktı: stdout, stderr, "
                       "çıkış kodu.",
        "parameters": {"type": "object", "properties": {
            "kod": {"type": "string", "description": "Çalıştırılacak kod"},
            "dil": {"type": "string", "enum": ["python", "bash"],
                    "description": "python: Python kodu (varsayılan). bash: kabuk komutu, ör. "
                                   "python skills/<ad>/scripts/x.py girdi/a.xlsx cikti/b.xlsx"},
        }, "required": ["kod"]},
    },
    "dosya_yaz": {
        "description": "Çalışma alanına metin dosyası yazar (yol /workspace'e göre, ör. cikti/rapor.md).",
        "parameters": {"type": "object", "properties": {
            "yol": {"type": "string"}, "icerik": {"type": "string"},
        }, "required": ["yol", "icerik"]},
    },
    "dosya_oku": {
        "description": "Çalışma alanındaki bir metin dosyasını okur (ör. girdi/ altındaki ekler, skills/ altındaki "
                       "skill dosyaları).",
        "parameters": {"type": "object", "properties": {"yol": {"type": "string"}}, "required": ["yol"]},
    },
    "dosyalari_listele": {
        "description": "Çalışma alanındaki dosyaları boyutlarıyla listeler (girdi/, skills/, cikti/).",
        "parameters": {"type": "object", "properties": {"klasor": {"type": "string"}}},
    },
}


class CodeToolError(Exception):
    """Modele [hata] olarak gider; döngü sürer."""


class CodeTools:
    def __init__(self, sandbox: Sandbox, tenant_id: UUID, limits: dict[str, int], concurrency: int,
                 inputs: Callable[[], Awaitable[dict[str, bytes]]], exec_timeout_s: int) -> None:
        self._sandbox, self._t, self._limits, self._concurrency = sandbox, tenant_id, limits, concurrency
        self._inputs, self._timeout = inputs, exec_timeout_s
        self._session: str | None = None
        self.isolation: str | None = None
        self._runs = 0

    def schemas(self) -> list[dict]:
        return [{"type": "function", "function": {"name": n, **SCHEMAS[n]}} for n in CODE_TOOLS]

    async def _ensure(self) -> str:
        if self._session is None:
            self._session, self.isolation = await self._sandbox.open(self._t, self._limits, self._concurrency)
            files = await self._inputs()
            if files:
                await self._sandbox.put_files(self._t, self._session, files)
            log.info("agent.sandbox_opened", extra={"isolation": self.isolation, "inputs": len(files)})
        return self._session

    async def run(self, name: str, args: dict) -> tuple[str, ExecOutcome | None]:
        """(modele gidecek metin, kod çalıştırıldıysa sonucu). Kural dışı girdi → CodeToolError."""
        try:
            session = await self._ensure()
            match name:
                case "kod_calistir":
                    return await self._exec(session, args)
                case "dosya_yaz":
                    path, content = _rel(args.get("yol")), str(args.get("icerik") or "")
                    if len(content) > WRITE_MAX:
                        raise CodeToolError("İçerik çok uzun; dosyayı kodla üret")
                    await self._sandbox.put_files(self._t, session, {path: content.encode()})
                    return f"{path} yazıldı ({len(content.encode())} bayt).", None
                case "dosya_oku":
                    path = _rel(args.get("yol"))
                    data = await self._sandbox.get_file(self._t, session, path)
                    if data is None:
                        raise CodeToolError(f"{path} yok. dosyalari_listele ile bak.")
                    text = data[:READ_TEXT_MAX * 4].decode("utf-8", errors="replace")
                    if "\x00" in text[:2000]:
                        raise CodeToolError(f"{path} ikili dosya; kod_calistir ile işle (ör. pandas)")
                    more = "\n…(kısaltıldı; tamamı için kodla işle)" if len(text) > READ_TEXT_MAX else ""
                    return text[:READ_TEXT_MAX] + more, None
                case "dosyalari_listele":
                    found = await self._sandbox.list_files(self._t, session, _rel(args.get("klasor") or "."))
                    if not found:
                        return "Sonuç boş.", None
                    return "\n".join(f"- {p} ({_size(s)})" for p, s in found[:200]), None
        except AppError as exc:
            raise CodeToolError(exc.message) from None
        raise CodeToolError(f"Bilinmeyen araç: {name}")

    async def _exec(self, session: str, args: dict) -> tuple[str, ExecOutcome]:
        code = str(args.get("kod") or "")
        if not code.strip():
            raise CodeToolError("kod boş olamaz")
        if len(code) > CODE_MAX:
            raise CodeToolError("Kod çok uzun; parçalara böl")
        lang = "bash" if args.get("dil") == "bash" or _looks_like_shell(code) else "python"
        self._runs += 1
        script = f".hisar/run_{self._runs}.{'sh' if lang == 'bash' else 'py'}"
        await self._sandbox.put_files(self._t, session, {script: code.encode()})
        r = await self._sandbox.exec(self._t, session, ["bash" if lang == "bash" else "python", script],
                                     self._timeout)
        parts = [f"çıkış kodu: {r.exit_code}" + (" (süre doldu)" if r.timed_out else "")]
        if r.stdout.strip():
            parts.append("stdout:\n" + r.stdout[-OUTPUT_TO_MODEL:])
        if r.stderr.strip():
            parts.append("stderr:\n" + r.stderr[-OUTPUT_TO_MODEL // 2:])
        text = "\n".join(parts)
        if r.exit_code != 0:
            raise CodeToolError(text)
        return text if (r.stdout.strip() or r.stderr.strip()) else text + "\n(çıktı yok)", r

    async def finish(self, save: Callable[[str, bytes, str], Awaitable[GeneratedFile]] | None,
                     files_max: int, file_max_bytes: int) -> list[GeneratedFile]:
        """cikti/ altındakileri teslim et (save verilmişse) ve oturumu kapat. Hata cevabı bozmaz."""
        if self._session is None:
            return []
        session, self._session = self._session, None
        saved: list[GeneratedFile] = []
        try:
            if save is not None:
                found = [(p, s) for p, s in await self._sandbox.list_files(self._t, session, OUTPUT_DIR)
                         if s <= file_max_bytes][:files_max]
                for path, _ in found:
                    data = await self._sandbox.get_file(self._t, session, path)
                    if data is None:
                        continue
                    name = posixpath.basename(path)
                    saved.append(await save(name, data, content_type(name)))
        except Exception as err:  # noqa: BLE001 — teslim edilemeyen dosya cevabı düşürmez
            log.warning("agent.sandbox_outputs_failed", extra={"error": type(err).__name__})
        finally:
            await self._sandbox.close(self._t, session)
        return saved


_SHELL = re.compile(r"^\s*(python3?|bash|sh|ls|cat|head|tail|wc|find|mkdir|cp|mv)\s")


def _looks_like_shell(code: str) -> bool:
    """Model kabuk komutunu Python diye gönderirse (ör. `python skills/…/rapor.py girdi/x.xlsx`) kabukta çalışır.
    Yalnızca tek satır ve bilinen komutla başlıyorsa; gerçek Python kodu (import, atama) etkilenmez."""
    lines = [ln for ln in code.strip().splitlines() if ln.strip()]
    return len(lines) == 1 and bool(_SHELL.match(lines[0])) and "=" not in lines[0].split(" ", 1)[0]


# İnce imajda mimetypes ofis türlerini bilmeyebilir: sık türler açıkça (indirmede tarayıcı doğru uygulamayı seçer)
_TYPES = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
          ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
          ".pdf": "application/pdf", ".csv": "text/csv", ".png": "image/png", ".jpg": "image/jpeg",
          ".jpeg": "image/jpeg", ".txt": "text/plain", ".md": "text/plain", ".json": "application/json",
          ".zip": "application/zip"}


def content_type(name: str) -> str:
    ext = posixpath.splitext(name.lower())[1]
    return _TYPES.get(ext) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def _rel(path: object) -> str:
    raw = str(path or "").strip()
    if raw.startswith("/workspace/"):
        raw = raw[len("/workspace/"):]
    norm = posixpath.normpath(raw or ".")
    if norm.startswith("..") or norm.startswith("/") or "\x00" in norm:
        raise CodeToolError("Yol çalışma alanı (/workspace) içinde olmalı")
    return norm


def _size(n: int) -> str:
    return f"{n} B" if n < 1024 else f"{n / 1024:.1f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"
