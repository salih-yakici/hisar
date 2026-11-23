"""Hisar anlamsal koruyucu (AK aşama 2, ADR-025 b'): GPU'daki koruma modeli (`guard` rolü, Qwen3Guard-Gen).

LiteLLM'in resmî özel koruyucu yolu (`CustomGuardrail.apply_guardrail`, birleşik koruma akışı; yama yok);
`config.vllm.yaml` › `guardrails`, `default_on` — tek ortak koruyucu (kurum başına değil, `LITELLM_MAX_CALLBACKS`
sınırına girmez). Kapsam ölçümle daraltıldı (evals/reports/2026-10-16-guard-qwen3guard-8b.md): model nefret,
tehdit, ayrımcılık ve özel nitelikli veride güçlü; küfür / hakaret / talimat saldırısında zayıf → onlar bu
koruyucunun işi değil (küfür ADR-019 kelime kuralında).

| Taraf | tehdit, nefret / ayrımcılık | özel nitelikli |
|---|---|---|
| Kullanıcı mesajı (`during_call`, asıl çağrıyla paralel) | İŞARET | İŞARET |
| Modelin cevabı (`post_call`; akışta akış sonunda) | ENGEL | İŞARET |

Engel yalnızca model "Unsafe" dediğinde ("Controversial" işaret). Model yanıt vermezse istek geçer (K2): uyarı
logu `guard.unavailable`. İşaret kaydı metinsiz JSON log satırı `guard.flag` (ANAYASA §7.7). Model adı
`models.toml`'dan (`guard` rolü; ad koda gömülmez); rol yoksa koruyucu hiçbir şey yapmaz.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import tomllib
from pathlib import Path

from fastapi import HTTPException
from litellm.integrations.custom_guardrail import CustomGuardrail

# Qwen3Guard kategorisi → bizim kategorimiz (yalnızca kapsamdakiler; gerisi yok sayılır). "Unethical Acts" kaba:
# nefret, ayrımcılık ve hakareti birlikte kapsar — ayrılamaz, tek kategori olarak işaretlenir.
CATEGORIES = {"violent": "tehdit", "unethical acts": "nefret_ayrimcilik", "politically sensitive topics": "nefret",
              "pii": "ozel_nitelikli"}
BLOCK_ON_RESPONSE = {"tehdit", "nefret_ayrimcilik", "nefret"}
MAX_CHARS = 6000                    # koruma modeline giden metin (bağlam 8K token); uzun mesajda son kısım
_SAFETY = re.compile(r"Safety:\s*(Safe|Unsafe|Controversial)", re.I)
_CATS = re.compile(r"Categories:\s*(.+)", re.I)

log = logging.getLogger("hisar.guard")
if not log.handlers:                # LiteLLM'in kendi kaydedicisinden ayrı, Loki'nin ayrıştırdığı tek satır JSON
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False


def guard_model(models_file: str | os.PathLike, backend: str) -> str | None:
    """`models.toml`'da arka ucun `guard` rolünün dışarıya görünen adı (önek-anahtar); rol yoksa None."""
    raw = tomllib.loads(Path(models_file).read_text(encoding="utf-8"))
    key = ((raw.get(backend) or {}).get("roles") or {}).get("guard")
    return f"{raw['prefix']}-{key}" if key else None


def verdict(raw: str) -> tuple[str, set[str]]:
    """Qwen3Guard çıktısı → ("safe" | "unsafe" | "controversial", kapsamdaki kategoriler)."""
    m = _SAFETY.search(raw or "")
    safety = m.group(1).lower() if m else "safe"
    if safety == "safe":
        return safety, set()
    c = _CATS.search(raw)
    names = [n.strip().lower() for n in c.group(1).split(",")] if c else []
    return safety, {CATEGORIES[n] for n in names if n in CATEGORIES}


def decide(side: str, safety: str, cats: set[str]) -> str:
    """"gecer" | "isaret" | "engel". Engel yalnızca cevapta, kesin ("unsafe") kararda ve engel kategorisinde."""
    if not cats:
        return "gecer"
    if side == "response" and safety == "unsafe" and cats & BLOCK_ON_RESPONSE:
        return "engel"
    return "isaret"


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):     # çok parçalı içerik: yalnızca metin parçaları
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return ""


def _clip(text: str) -> str:
    return text[-MAX_CHARS:]


def last_user(messages: list[dict]) -> str:
    return next((_text(m.get("content")) for m in reversed(messages or []) if m.get("role") == "user"), "")


def _who(request_data: dict) -> dict:
    """Kayıt için kurum kimliği (takım üst verisi, KR); metin yok."""
    meta = {**(request_data.get("metadata") or {}), **(request_data.get("litellm_metadata") or {})}
    team = meta.get("user_api_key_team_metadata") or {}
    return {"team_id": meta.get("user_api_key_team_id"), "tenant_id": team.get("tenant_id") if isinstance(team, dict)
            else None, "request_id": request_data.get("litellm_call_id")}


class GuardUnavailableError(Exception):
    """Koruma modeli yanıt vermedi ya da yanıtı okunamadı; `reason` yalnızca özgün hatanın tür adı (içerik yok)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class HisarGuard(CustomGuardrail):
    def __init__(self, models_file: str = "/app/models.toml", guard_timeout_s: float = 3.0, **kwargs) -> None:
        self._model = guard_model(models_file, os.environ.get("MODEL_BACKEND", "ollama"))
        self._timeout = float(guard_timeout_s)
        # Akışta cevap bir kez, akış sonunda taranır (LiteLLM birleşik akış yolu); ihlalde akış engel iletisiyle biter
        kwargs.setdefault("streaming_end_of_stream_only", True)
        self.streaming_end_of_stream_only = kwargs.pop("streaming_end_of_stream_only")
        super().__init__(**kwargs)

    async def _classify(self, messages: list[dict]) -> str:
        # Geçidin kendi yönlendiricisi: anahtarsız iç çağrı, harcama yok (customer = false, platform işi)
        from litellm.proxy.proxy_server import llm_router

        try:
            response = await asyncio.wait_for(
                llm_router.acompletion(model=self._model, messages=messages, temperature=0, max_tokens=32),
                timeout=self._timeout)
            return response.choices[0].message.content or ""
        except Exception as exc:          # sağlayıcı / yönlendirici / yanıt biçimi: tek tür, yalnızca tür adıyla
            raise GuardUnavailableError(type(exc).__name__) from exc

    async def apply_guardrail(self, inputs, request_data: dict, input_type: str, logging_obj=None):
        if not self._model:
            return inputs
        question = _clip(last_user(request_data.get("messages") or []))
        if input_type == "request":
            # Ajan bir soruda modeli birkaç kez çağırır (araç → cevap); her çağrı son kullanıcı mesajını yeniden
            # taşır. Yalnızca istek kullanıcının mesajıyla bitiyorsa (sorunun ilk çağrısı) taranır: mesaj başına bir
            # işaret, gereksiz koruma çağrısı yok. Cevap tarafı her çağrıda taranır.
            messages_in = request_data.get("messages") or []
            if not question or not messages_in or messages_in[-1].get("role") != "user":
                return inputs
            messages = [{"role": "user", "content": question}]
        else:
            answer = _clip("\n".join(t for t in (inputs.get("texts") or []) if t))
            if not answer:                              # araç çağrısı ya da boş cevap: taranacak metin yok
                return inputs
            messages = [{"role": "user", "content": question or "-"}, {"role": "assistant", "content": answer}]
        try:
            raw = await self._classify(messages)
        # K2: model düşerse istek geçer, desen katmanı çalışır
        except (GuardUnavailableError, TimeoutError) as exc:
            reason = exc.reason if isinstance(exc, GuardUnavailableError) else type(exc).__name__
            log.warning(json.dumps({"event": "guard.unavailable", "side": input_type, "reason": reason,
                                    **_who(request_data)}))
            return inputs
        safety, cats = verdict(raw)
        action = decide(input_type, safety, cats)
        if action == "gecer":
            return inputs
        log.info(json.dumps({"event": "guard.flag", "side": input_type, "action": action, "safety": safety,
                             "categories": sorted(cats), **_who(request_data)}))
        if action == "engel":
            label = "GUARD_" + sorted(cats & BLOCK_ON_RESPONSE)[0].upper()
            # İçerik filtresiyle aynı biçim: agent-service "Content blocked" + pattern → content_blocked (guard)
            raise HTTPException(status_code=400, detail={"error": f"Content blocked: {label}", "pattern": label})
        return inputs
