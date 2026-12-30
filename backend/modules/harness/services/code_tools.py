"""Kod çalıştırma araçları (ADR-042): şemalar, komut ve dosya çağrıları, çıktı teslimi. Alanın yaşamı
`code_session.py`'de, sıra `code_queue.py`'de, sohbetin saklanan dosyaları `workspace_files.py`'de (CAK).

- Alan İLK kod aracında açılır (gerekmezse hiç açılmaz); çalıştırma bitince `deliver` ve `close`.
- Açılışta önce sohbetin saklanan dosyaları geri gelir ve önceki turların `output/` dosyaları `previous/` altına
  taşınır (yeniden teslim edilmez); sonra girdiler kopyalanır: seçili görev skill'lerinin dosyaları
  (`skills/<slug>/…`) ve kod çalıştırması için saklanmış ham sohbet ekleri (`input/<ad>`).
- `deliver`: `output/` altındaki dosyalar (sayı ve boyut sınırıyla) kurumun nesne deposuna kaydedilir ve
  kullanıcıya indirme olarak döner. Kod ve çıktı loglanmaz (ANAYASA §7.7).
- Ağ (ADR-053): kurumun izin listesi verilmişse oturum yalnızca o alanlara HTTPS ile çıkabilir (vekil üzerinden).
"""
from __future__ import annotations

import asyncio
import logging
import mimetypes
import posixpath
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from modules.harness.domain.gate import COMMAND_MAX_S, code_call_s
from modules.harness.ports import ExecOutcome, GeneratedFile, Sandbox
from modules.harness.services.call_trail import note_raw
from modules.harness.services.code_queue import CodeQueue, unavailable
from modules.harness.services.code_session import CodeSession
from modules.harness.services.workspace_files import WorkspaceFiles
from modules.sandbox.contract import SandboxSession

log = logging.getLogger("hisar.agent")

CODE_TOOLS = ("run_code", "write_file", "read_file", "list_files")
OUTPUT_DIR = "output"
KIB = 1024
CODE_MAX = 40_000
READ_TEXT_MAX = 20_000
WRITE_MAX = 2_000_000

# reportlab'in yerleşik Helvetica'sı ğ, ş, ı, İ basmaz (sunucudaki ilk PDF raporunda görüldü); matplotlib'in
# getirdiği DejaVu imajda hazır
PDF_FONT_HINT = ("Türkçe metinli PDF: reportlab'in yerleşik Helvetica'sı ğ, ş, ı, İ basmaz; "
                 "os.path.join(matplotlib.get_data_path(), 'fonts/ttf') altındaki DejaVuSans.ttf ve "
                 "DejaVuSans-Bold.ttf'yi pdfmetrics.registerFont(TTFont(...)) ile kaydet, bütün stillerde onu kullan.")

SCHEMAS: dict[str, dict[str, Any]] = {
    "run_code": {
        "description": "Yalıtılmış çalışma alanında (/workspace) kod çalıştırır: Python (pandas, numpy, openpyxl, "
                       "xlsxwriter, matplotlib, reportlab, python-docx kurulu) ya da bash. Hesap, veri işleme ve "
                       "dosya üretimi için kullan. Ağ yok, paket kurulamaz. Kullanıcının eklediği dosyalar input/, "
                       "seçili skill'lerin dosyaları skills/<ad>/ altındadır. Kullanıcıya verilecek dosyaları "
                       "output/ klasörüne yaz; cevap bitince indirme olarak sunulur. Çıktı: stdout, stderr, çıkış "
                       "kodu. " + PDF_FONT_HINT,
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string", "description": "Çalıştırılacak kod"},
            "language": {"type": "string", "enum": ["python", "bash"],
                    "description": "python: Python kodu (varsayılan). bash: kabuk komutu, ör. "
                                   "python skills/<ad>/scripts/x.py input/a.xlsx output/b.xlsx"},
        }, "required": ["code"]},
    },
    "write_file": {
        "description": "Çalışma alanına metin dosyası yazar (yol /workspace'e göre, ör. output/rapor.md).",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"},
        }, "required": ["path", "content"]},
    },
    "read_file": {
        "description": "Çalışma alanındaki bir metin dosyasını okur (ör. input/ altındaki ekler, skills/ altındaki "
                       "skill dosyaları).",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
    "list_files": {
        "description": "Çalışma alanındaki dosyaları boyutlarıyla listeler (input/, skills/, output/).",
        "parameters": {"type": "object", "properties": {"folder": {"type": "string"}}},
    },
}


class CodeToolError(Exception):
    """Modele [hata] olarak gider; döngü sürer."""


NETWORK_HINT = (" Ağ: yalnızca kurumun izin verdiği alanlara HTTPS (urllib.request ile; vekil ortamda hazır): {}. "
                "Başka adres ve düz HTTP kapalı.")
WORKSPACE_HINT = (" Çalışma alanı bu konuşma boyunca korunur; önceki turların çıktıları previous/ altında.")
# Teslim klasörü her açılışta hazır (araç açıklaması "output/ altına yaz" der; yoksa ilk kayıt düşer ve tur harcanır)
ROTATE_SCRIPT = ("if [ -d output ]; then mkdir -p previous && cp -r output/. previous/ && rm -rf output; fi; "
                 "mkdir -p output")
PREPARE_ARGV = ["mkdir", "-p", "output"]
TIMED_OUT = ExecOutcome(124, "", "", 0, timed_out=True, truncated=False)    # sandbox'ın zaman aşımı yanıtıyla aynı
MARGIN_S = 5                         # katmanın süresi iç payların toplamından uzun: önce iç süre dolar


class CodeTools:
    def __init__(self, sandbox: Sandbox, tenant_id: UUID, limits: dict[str, int], concurrency: int,
                 inputs: Callable[[], Awaitable[dict[str, bytes]]], exec_timeout_s: int,
                 domains: tuple[str, ...] = (), workspace: WorkspaceFiles | None = None, *, queue: CodeQueue,
                 output_chars: int, keeps_files: bool = False) -> None:
        """`output_chars`: stdout'un modele giden kısmı, stderr'in yarısı (kısıt `code_output_chars`). `queue`: koşunun
        kod sırası. `keeps_files`: portal sohbeti — araç açıklaması alanın korunduğunu söyler."""
        self._sandbox, self._t, self._limits, self._concurrency = sandbox, tenant_id, limits, concurrency
        self._inputs, self._queue = inputs, queue
        self._share = min(exec_timeout_s, COMMAND_MAX_S)         # komut payı; açılıştan ve beklemeden ayrı kesilir
        self._domains, self._output_chars, self._keeps_files = domains, output_chars, keeps_files
        self._session = CodeSession(sandbox, tenant_id, queue, self._open, self._fill, workspace)
        self.timeout_s = code_call_s(int(queue.wait_s), exec_timeout_s) + MARGIN_S
        self.network = bool(domains)
        self._runs = 0

    @property
    def isolation(self) -> str | None:
        return self._session.isolation

    def schemas(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"type": "function", "function": {"name": n, **SCHEMAS[n]}} for n in CODE_TOOLS]
        desc = SCHEMAS["run_code"]["description"]
        if self._domains:
            desc = desc.replace("Ağ yok, paket", "Paket") + NETWORK_HINT.format(", ".join(self._domains[:20]))
        if self._keeps_files:
            desc += WORKSPACE_HINT
        out[0]["function"] = {**out[0]["function"], "description": desc}
        return out

    async def _open(self) -> SandboxSession:
        return await self._sandbox.open(self._t, self._limits, self._concurrency, self._domains)

    async def _fill(self, session: str, *, restored: bool) -> None:
        files = await self._inputs()
        if files:
            await self._sandbox.put_files(self._t, session, files)
        rotated = await self._rotate(session) if restored else await self._prepare(session)
        log.info("agent.sandbox_opened", extra={"inputs": len(files), "network": self.network, "restored": rotated})

    async def run(self, name: str, args: dict[str, Any]) -> tuple[str, ExecOutcome | None]:
        """(modele gidecek metin, kod çalıştırıldıysa sonucu). Kural dışı girdi → CodeToolError."""
        wait = self._queue.wait()
        try:
            slot = await self._session.ready(wait) or await self._queue.enter(wait)
            try:
                async with asyncio.timeout(None if name == "run_code" else self._share):   # kodun süresi `_exec`'te
                    return await self._command(name, args)
            finally:
                await slot.release()
        except TimeoutError:
            raise CodeToolError(unavailable().message) from None
        except AppError as exc:
            if exc.code == "sandbox_session_not_found":           # alan koşu ortasında düştü
                self._session.lose()
                exc = unavailable()
            raise CodeToolError(exc.message) from None
        finally:
            self._queue.leave(wait)

    async def _command(self, name: str, args: dict[str, Any]) -> tuple[str, ExecOutcome | None]:
        session = self._session.id
        if session is None:
            raise unavailable()
        match name:
            case "run_code":
                return await self._exec(session, args)
            case "write_file":
                path, content = _rel(args.get("path")), str(args.get("content") or "")
                if len(content) > WRITE_MAX:
                    raise CodeToolError("İçerik çok uzun; dosyayı kodla üret")
                await self._sandbox.put_files(self._t, session, {path: content.encode()})
                return f"{path} yazıldı ({len(content.encode())} bayt).", None
            case "read_file":
                path = _rel(args.get("path"))
                data = await self._sandbox.get_file(self._t, session, path)
                if data is None:
                    raise CodeToolError(f"{path} yok. list_files ile bak.")
                text = data[:READ_TEXT_MAX * 4].decode("utf-8", errors="replace")
                if "\x00" in text[:2000]:
                    raise CodeToolError(f"{path} ikili dosya; run_code ile işle (ör. pandas)")
                more = "\n…(kısaltıldı; tamamı için kodla işle)" if len(text) > READ_TEXT_MAX else ""
                return text[:READ_TEXT_MAX] + more, None
            case "list_files":
                found = await self._sandbox.list_files(self._t, session, _rel(args.get("folder") or "."))
                if not found:
                    return "Sonuç boş.", None
                return "\n".join(f"- {p} ({_size(s)})" for p, s in found[:200]), None
            case _:
                raise CodeToolError(f"Bilinmeyen araç: {name}")

    async def _exec(self, session: str, args: dict[str, Any]) -> tuple[str, ExecOutcome]:
        code = str(args.get("code") or "")
        if not code.strip():
            raise CodeToolError("kod boş olamaz")
        if len(code) > CODE_MAX:
            raise CodeToolError("Kod çok uzun; parçalara böl")
        lang = "bash" if args.get("language") == "bash" else "python"
        self._runs += 1
        script = f".hisar/run_{self._runs}.{'sh' if lang == 'bash' else 'py'}"
        started = False
        try:
            async with asyncio.timeout(self._share):
                await self._sandbox.put_files(self._t, session, {script: code.encode()})
                started = True
                r = await self._sandbox.exec(self._t, session, ["bash" if lang == "bash" else "python", script],
                                             self._share)
        except TimeoutError:
            if not started:
                raise unavailable() from None
            r = TIMED_OUT
        head = f"çıkış kodu: {r.exit_code}" + (" (süre doldu)" if r.timed_out else "")
        text = _outcome(head, r.stdout[-self._output_chars:], r.stderr[-self._output_chars // 2:])
        note_raw(_outcome(head, r.stdout, r.stderr))
        if r.exit_code != 0:
            raise CodeToolError(text)
        return text if (r.stdout.strip() or r.stderr.strip()) else text + "\n(çıktı yok)", r

    async def _rotate(self, session: str) -> bool:
        """Geri gelen alan: önceki turun çıktıları previous/ altına (geri yüklemedeki düzen). Hata cevabı bozmaz."""
        try:
            return (await self._sandbox.exec(self._t, session, ["bash", "-c", ROTATE_SCRIPT], 60)).exit_code == 0
        except Exception:
            log.warning("agent.workspace_rotate_failed", exc_info=True)
            return False

    async def _prepare(self, session: str) -> bool:
        """Boş alan: teslim klasörü output/ açılır. Hata cevabı bozmaz (model klasörü kendisi de açabilir)."""
        try:
            await self._sandbox.exec(self._t, session, PREPARE_ARGV, 15)
        except Exception:
            log.warning("agent.workspace_prepare_failed", exc_info=True)
        return False

    async def deliver(self, save: Callable[[str, bytes, str], Awaitable[GeneratedFile]] | None,
                      files_max: int, file_max_bytes: int) -> list[GeneratedFile]:
        """output/ altındakileri teslim eder (save verilmişse). Hata cevabı bozmaz."""
        session = self._session.id
        if session is None or save is None:
            return []
        saved: list[GeneratedFile] = []
        try:
            found = [(p, s) for p, s in await self._sandbox.list_files(self._t, session, OUTPUT_DIR)
                     if s <= file_max_bytes][:files_max]
            for path, _ in found:
                data = await self._sandbox.get_file(self._t, session, path)
                if data is None:
                    continue
                name = posixpath.basename(path)
                saved.append(await save(name, data, content_type(name)))
        except Exception:
            log.warning("agent.sandbox_outputs_failed", exc_info=True)
        return saved

    async def close(self) -> None:
        """Dosyaları saklar ve alanı kapatır; istek iptal edilse de tamamlanır (`CodeSession.close`)."""
        await self._session.close()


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


def _outcome(head: str, stdout: str, stderr: str) -> str:
    return "\n".join([head, *(f"{name}:\n{out}" for name, out in (("stdout", stdout), ("stderr", stderr))
                              if out.strip())])


def _rel(path: object) -> str:
    raw = str(path or "").strip()
    if raw.startswith("/workspace/"):
        raw = raw[len("/workspace/"):]
    norm = posixpath.normpath(raw or ".")
    if norm.startswith("..") or norm.startswith("/") or "\x00" in norm:
        raise CodeToolError("Yol çalışma alanı (/workspace) içinde olmalı")
    return norm


def _size(n: int) -> str:
    return f"{n} B" if n < KIB else f"{n / KIB:.1f} KB" if n < KIB * KIB else f"{n / KIB / KIB:.1f} MB"
