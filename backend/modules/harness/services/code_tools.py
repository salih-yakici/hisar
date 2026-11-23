"""Kod çalıştırma araçları (ADR-042): sandbox oturumunu bir çalıştırma boyunca yönetir.

- Oturum İLK kod aracında açılır (gerekmezse hiç açılmaz); çalıştırma bitince `finish` ile kapanır.
- Açılışta girdiler kopyalanır: seçili görev skill'lerinin dosyaları (`skills/<slug>/…`) ve kod çalıştırması için
  saklanmış ham sohbet ekleri (`input/<ad>`).
- `finish`: `output/` altındaki dosyalar (sayı ve boyut sınırıyla) kurumun nesne deposuna kaydedilir ve
  kullanıcıya indirme olarak döner. Kod ve çıktı loglanmaz (ANAYASA §7.7).
- Ağ (ADR-053): kurumun izin listesi verilmişse oturum yalnızca o alanlara HTTPS ile çıkabilir (vekil üzerinden).
- Kalıcı çalışma alanı (ADR-053, yalnızca portal sohbeti; M1: agent-sandbox kalıcı diski): oturum konuşmanın
  alanında açılır; açılışta önceki turların `output/` dosyaları `previous/` altına taşınır (yeniden teslim edilmez),
  kapanışta `input/`, `skills/` ve `.hisar/` silinir. Boyutu sandbox-service kapanışta ölçer.
"""
from __future__ import annotations

import logging
import mimetypes
import posixpath
import re
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from modules.harness.ports import ExecOutcome, GeneratedFile, Sandbox
from modules.sandbox.contract import WorkspaceSpec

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
                       "xlsxwriter, matplotlib, reportlab, python-docx kurulu) ya da bash. Ağ yok, paket "
                       "kurulamaz. Kullanıcıya verilecek dosyaları output/ klasörüne yaz. Çıktı: stdout, stderr, "
                       "çıkış kodu. " + PDF_FONT_HINT,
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
TIDY_ARGV = ["rm", "-rf", "/workspace/.hisar", "/workspace/skills", "/workspace/input"]


class CodeTools:
    def __init__(self, sandbox: Sandbox, tenant_id: UUID, limits: dict[str, int], concurrency: int,
                 inputs: Callable[[], Awaitable[dict[str, bytes]]], exec_timeout_s: int,
                 domains: tuple[str, ...] = (), workspace: WorkspaceSpec | None = None, *, output_chars: int) -> None:
        """`output_chars`: stdout'un modele giden kısmı, stderr'in yarısı (kısıt `code_output_chars`)."""
        self._sandbox, self._t, self._limits, self._concurrency = sandbox, tenant_id, limits, concurrency
        self._inputs, self._timeout = inputs, exec_timeout_s
        self._domains, self._workspace, self._output_chars = domains, workspace, output_chars
        self._session: str | None = None
        self._persistent = False
        self.isolation: str | None = None
        self.network = bool(domains)
        self._runs = 0

    def schemas(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"type": "function", "function": {"name": n, **SCHEMAS[n]}} for n in CODE_TOOLS]
        desc = SCHEMAS["run_code"]["description"]
        if self._domains:
            desc = desc.replace("Ağ yok, paket", "Paket") + NETWORK_HINT.format(", ".join(self._domains[:20]))
        if self._workspace:
            desc += WORKSPACE_HINT
        out[0]["function"] = {**out[0]["function"], "description": desc}
        return out

    async def _ensure(self) -> str:
        if self._session is None:
            opened = await self._sandbox.open(self._t, self._limits, self._concurrency, self._domains,
                                              self._workspace)
            self._session, self.isolation, self._persistent = opened.id, opened.isolation, opened.persistent
            files = await self._inputs()
            if files:
                await self._sandbox.put_files(self._t, self._session, files)
            restored = await self._rotate(self._session) if self._persistent else await self._prepare(self._session)
            log.info("agent.sandbox_opened", extra={"isolation": self.isolation, "inputs": len(files),
                                                    "network": self.network, "restored": restored})
        return self._session

    async def run(self, name: str, args: dict[str, Any]) -> tuple[str, ExecOutcome | None]:
        """(modele gidecek metin, kod çalıştırıldıysa sonucu). Kural dışı girdi → CodeToolError."""
        try:
            session = await self._ensure()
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
        except AppError as exc:
            raise CodeToolError(exc.message) from None

    async def _exec(self, session: str, args: dict[str, Any]) -> tuple[str, ExecOutcome]:
        code = str(args.get("code") or "")
        if not code.strip():
            raise CodeToolError("kod boş olamaz")
        if len(code) > CODE_MAX:
            raise CodeToolError("Kod çok uzun; parçalara böl")
        lang = "bash" if args.get("language") == "bash" or _looks_like_shell(code) else "python"
        self._runs += 1
        script = f".hisar/run_{self._runs}.{'sh' if lang == 'bash' else 'py'}"
        await self._sandbox.put_files(self._t, session, {script: code.encode()})
        r = await self._sandbox.exec(self._t, session, ["bash" if lang == "bash" else "python", script],
                                     self._timeout)
        parts = [f"çıkış kodu: {r.exit_code}" + (" (süre doldu)" if r.timed_out else "")]
        if r.stdout.strip():
            parts.append("stdout:\n" + r.stdout[-self._output_chars:])
        if r.stderr.strip():
            parts.append("stderr:\n" + r.stderr[-self._output_chars // 2:])
        text = "\n".join(parts)
        if r.exit_code != 0:
            raise CodeToolError(text)
        return text if (r.stdout.strip() or r.stderr.strip()) else text + "\n(çıktı yok)", r

    async def _rotate(self, session: str) -> bool:
        """Kalıcı alan: önceki turun çıktıları previous/ altına (geri yüklemedeki düzen). Hata cevabı bozmaz."""
        try:
            return (await self._sandbox.exec(self._t, session, ["bash", "-c", ROTATE_SCRIPT], 60)).exit_code == 0
        except Exception:
            log.warning("agent.workspace_restore_failed", exc_info=True)
            return False

    async def _prepare(self, session: str) -> bool:
        """Geçici oturum: teslim klasörü output/ açılır. Hata cevabı bozmaz (model klasörü kendisi de açabilir)."""
        try:
            await self._sandbox.exec(self._t, session, PREPARE_ARGV, 15)
        except Exception:
            log.warning("agent.workspace_prepare_failed", exc_info=True)
        return False

    async def _persist(self, session: str) -> None:
        """Kalıcı alan sandbox'ta kalır; teslim edilmeyecek girdiler silinir. Alan sayısı doluysa oturum geçicidir
        (`persistent` yok): saklanacak bir şey yok."""
        if not self._persistent:
            return
        try:
            await self._sandbox.exec(self._t, session, TIDY_ARGV, 60)
        except Exception:
            log.warning("agent.workspace_save_failed", exc_info=True)

    async def finish(self, save: Callable[[str, bytes, str], Awaitable[GeneratedFile]] | None,
                     files_max: int, file_max_bytes: int) -> list[GeneratedFile]:
        """output/ altındakileri teslim et (save verilmişse) ve oturumu kapat. Hata cevabı bozmaz."""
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
        except Exception:
            log.warning("agent.sandbox_outputs_failed", exc_info=True)
        finally:
            await self._persist(session)
            await self._sandbox.close(self._t, session)
        return saved


_SHELL = re.compile(r"^\s*(python3?|bash|sh|ls|cat|head|tail|wc|find|mkdir|cp|mv)\s")


def _looks_like_shell(code: str) -> bool:
    """Model kabuk komutunu Python diye gönderirse (ör. `python skills/…/report.py input/x.xlsx`) kabukta çalışır.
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
    return f"{n} B" if n < KIB else f"{n / KIB:.1f} KB" if n < KIB * KIB else f"{n / KIB / KIB:.1f} MB"
