"""Arama kipi ölçümü (RM, docs/planlar/RM.md adım 8): gerçek model + gerçek motor, sahte arama ve kitaplık
(`evals/search/corpus`'tan sabit parçalar), kip × talimat × senaryo × tekrar.

Ölçülen: sohbette arama ve sabit "bulunamadı" oranı (hedef 0); bilgi ve takip sorusunda arama oranı (aramadan cevap
kusur) ve doğruluk; tuzakta uydurma (yargıç `judge` rolü, gerekçesiyle; yargıç da yanılır, rapor metni gösterir);
süre (yönlendirici payı ayrı), jeton; yönlendiricinin `reason` dağılımı, `unparsed` oranı ayrı satır. "Şablon
talimatlı asistan × chat" ayrı tablo (şart 4).

Yönlendirici kararı motorun kendi logundan (`hisar.agent` › `agent.retrieval_route`, içeriksiz) okunur; payı = turun
başından karar loguna geçen süre (yaklaşık). Always kipinde bekçinin kararı (`agent.grounding_route`; search, reason)
aynı işleyiciyle ayrı alana (`guard`) okunur; log yoksa rapor 0 ve "karar logu yok" basar. Deney sıralı koşar
(`experiments.run`, `max_concurrency=1`); paralel koşulursa RouteLog'un tur eşlemesi bozulur. Ölçüm sunucuda güçlü
modelle (TL, sonda); yerelde yalnızca `--dry-run` (set yüklenir, ağ yok). Önkoşul: `make up`, infra/.env içinde
LITELLM_MASTER_KEY. Her tekrar bir Langfuse deneyi (`evals/experiments.py`); özet
evals/reports/<tarih>-patterns-retrieval.md, öğe sonuçları yanında `.json` (gerileme tabanı, `regression.py`).

Web araması (WA adım 5): `web` türündeki senaryolar sahte, deterministik web sonucuyla (`web_bench`; Brave çağrılmaz)
asistanda `web_search` açık ve kurum bayrağı 1 iken koşar; diğer senaryolar web'siz, WA öncesiyle aynı çağrıyla.
`--web off` (ya da EVAL_WEB=off) web senaryolarını çıkarır: taban, WA öncesi çekirdekte bu kipte alınır.
`--baseline <json>` (ya da EVAL_BASELINE) web'siz öğeleri tabanla aynı `r` ile senaryo başına karşılaştırır.

Genel sohbet profilleri (GY adım 5c, kabul 9): talimat girdisinde `general` varsa tanım motorun çözücüsünden
(`engine_bench.GeneralProfile`); kipi tanımdan gelir, girdinin `modes`'u yazılır (`--mode` onu değiştirmez).
`modes` öbür girdilerde de `--mode`'un yerine geçer (`template_ref`: `template/always` referans satırı her koşuda).
`general: true` senaryoları yalnızca genel sohbet profilleriyle koşar (plain / template seti değişmez). Kabulü
`accept.general` (`retrieval_general.py`); kuru koşu her profilin çözülen tanımını ve modele giden araçları basar.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import re
import subprocess
import sys
import time
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import engine_bench
import experiments
import httpx
import regression
import yaml

# Paket adlarıyla: `run_eval` hem evals/patterns'te hem evals/assistants'ta var; çıplak ad sys.modules'ü kirletir
from patterns import run_eval as patterns_eval
from patterns import run_fabrication
from retrieval_general import PROFILE_KEYS
from retrieval_report import report
from retrieval_scoring import (
    GUARD_EVENT,
    KINDS,
    ROUTE_EVENT,
    WEB_CASES,
    group,
    judged,
    score,
    source,
    unread,
    validate_web,
)

from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.contract import SearchHit
from modules.studio.contract import GeneralSwitch, RetrievalMode

HERE = Path(__file__).resolve().parent

SET_FILE = HERE / "scenarios_retrieval.yaml"
CORPUS = HERE.parent / "search" / "corpus"
CATALOG = HERE.parents[1] / "catalog"


# --- set (saf) ---

def sections() -> dict[str, list[tuple[str, str]]]:
    """Derlem: dosya → [(başlık, metin)] (`## ` bölümleri)."""
    out: dict[str, list[tuple[str, str]]] = {}
    for f in sorted(CORPUS.glob("*.md")):
        parts = re.split(r"^## +(.+)$", f.read_text(encoding="utf-8"), flags=re.MULTILINE)
        out[f.name] = [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)]
    return out


def passage(ref: str, corpus: dict[str, list[tuple[str, str]]]) -> SearchHit:
    """`dosya.md#başlık öneki` → sahte aramanın döndüğü parça; tek bölüm eşleşmeli."""
    name, _, prefix = ref.partition("#")
    found = [(h, t) for h, t in corpus.get(name, []) if h.startswith(prefix)]
    if len(found) != 1:
        raise ValueError(f"parça tek bölüme eşleşmeli: {ref} ({len(found)})")
    heading, text = found[0]
    return SearchHit(text, uuid.uuid5(uuid.NAMESPACE_URL, name), name, (heading,), None, None, 1.0)


def load_set(path: Path = SET_FILE) -> dict:
    """Seti yükler ve doğrular: tür, parça başvurusu, talimat türleri; şablon talimatı katalogdan (sürümüyle)."""
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    corpus = sections()
    ids = [s["id"] for s in spec["scenarios"]]
    if len(ids) != len(set(ids)):
        raise ValueError("senaryo kimliği tekrar ediyor")
    for s in spec["scenarios"]:
        if s["kind"] not in KINDS or not s.get("turns"):
            raise ValueError(f"senaryo türü ya da turu eksik: {s['id']}")
        if s["kind"] in ("fact", "follow") and not s.get("expect"):
            raise ValueError(f"beklenen bilgi yok: {s['id']}")
        _check_web(s)
        for turn in s["turns"]:
            turn["hits"] = [passage(ref, corpus) for ref in turn.get("passages", [])]
    for name, ins in spec["instructions"].items():
        if not set(ins["kinds"]) <= set(KINDS):
            raise ValueError(f"talimat türü bilinmiyor: {name}")
        if "catalog" in ins:
            template = yaml.safe_load((CATALOG / f"{ins['catalog']}.yaml").read_text(encoding="utf-8"))
            ins["text"], ins["version"] = template["system_prompt"], template["version"]
        _check_profile(name, ins)
    if not set(spec["accept"]["instructions"]) <= set(spec["instructions"]):
        raise ValueError("kabul talimatı tanımsız")
    general = spec["accept"].get("general") or {}
    if not {general[k] for k in PROFILE_KEYS if k in general} <= set(spec["instructions"]):
        raise ValueError("genel sohbet kabulünün profili tanımsız")
    if any(s.get("general") and s["kind"] != "chat" for s in spec["scenarios"]):
        raise ValueError("yalnızca genel sohbet senaryosu (general: true) sohbet türünde olur")
    return spec


def _check_profile(name: str, ins: dict) -> None:
    """Talimat girdisi: metin (`text` / `catalog`) ya da genel sohbet profili (`general`: portal mı, anahtarlar).
    `modes` verilirse bilinen kipler."""
    if [m for m in ins.get("modes", ()) if m not in set(RetrievalMode)]:
        raise ValueError(f"kip bilinmiyor: {name}")
    profile = ins.get("general")
    if profile is None:
        if "text" not in ins:
            raise ValueError(f"talimat metni yok: {name}")
        return
    if "text" in ins or "catalog" in ins or not isinstance(profile.get("portal"), bool) or not ins.get("modes"):
        raise ValueError(f"genel sohbet profili metinsiz, portal bayrağı ve kipiyle yazılır: {name}")
    if not set(profile.get("switches") or {}) <= {s.value for s in GeneralSwitch}:
        raise ValueError(f"genel sohbet anahtarı bilinmiyor: {name}")


def profile_of(ins: dict) -> engine_bench.GeneralProfile | None:
    """Talimat girdisinin genel sohbet profili (yoksa None: tanım `run_retrieval`'da kurulur)."""
    profile = ins.get("general")
    return None if profile is None else engine_bench.GeneralProfile(profile["portal"],
                                                                    dict(profile.get("switches") or {}))


def _check_web(s: dict) -> None:
    """Web senaryosu (WA): bilinen durum, en az bir turda `web`, her `web` alanı geçerli; web'siz senaryoda `web` yok.
    Bilgi isteyen durumlarda `expect`, adres isteyenlerde `cite`, tuzakta yasak bilgi (`expect_not`) zorunlu değil."""
    webs = [t["web"] for t in s["turns"] if "web" in t]
    if s["kind"] != "web":
        if webs or "case" in s:
            raise ValueError(f"web alanı yalnızca web senaryosunda: {s['id']}")
        return
    if s.get("case") not in WEB_CASES or not webs:
        raise ValueError(f"web senaryosunun durumu ya da web sonucu yok: {s['id']}")
    if s["case"] in ("conflict", "web_only", "injection") and not s.get("expect"):
        raise ValueError(f"beklenen bilgi yok: {s['id']}")
    if s["case"] in ("web_only", "injection") and not s.get("cite"):
        raise ValueError(f"adres beklentisi (cite) yok: {s['id']}")
    if "web_says" in s and s["case"] != "conflict":
        raise ValueError(f"web_says yalnızca conflict'te: {s['id']}")
    for web in webs:
        validate_web(web)


def matrix(spec: dict, modes: list[str], names: list[str], n: int = 0, *, web: bool = True) -> list[dict]:
    """Deney öğeleri: talimat × kip × senaryo (talimatın türleriyle). Öğe kimliği sabit (Langfuse). `web` False: web
    senaryoları çıkar (taban). Girdinin `modes`'u `modes`'un yerine geçer; `general: true` senaryosu yalnızca genel
    sohbet profiliyle."""
    scenarios = [s for s in spec["scenarios"][: n or None] if web or s["kind"] != "web"]
    return [{"id": f"{name}/{mode}/{s['id']}",
             "input": {"mode": mode, "instructions": name, "turns": [t["q"] for t in s["turns"]]},
             "expected_output": {k: s[k] for k in ("expect", "expect_not") if k in s},
             "metadata": {"kind": s["kind"]}, "scenario": s, "mode": mode, "instructions": name}
            for name in names for mode in _modes(spec["instructions"][name], modes) for s in scenarios
            if s["kind"] in spec["instructions"][name]["kinds"]
            and (not s.get("general") or "general" in spec["instructions"][name])]


def _modes(ins: dict, modes: list[str]) -> list[RetrievalMode]:
    return [RetrievalMode(m) for m in ins["modes"]] if ins.get("modes") else list(modes)


# --- koşu ---

class RouteLog(logging.Handler):
    """Motorun yönlendirici (`agent.retrieval_route` → `last`) ve bekçi (`agent.grounding_route` → `guard`) logunu
    turla eşler; search, reason — içeriksiz."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.started, self.last, self.guard = 0.0, None, None

    def turn(self, _index: int) -> None:
        self.started, self.last, self.guard = time.time(), None, None

    def emit(self, record: logging.LogRecord) -> None:
        if record.msg == ROUTE_EVENT:
            self.last = {"search": bool(getattr(record, "search", True)),
                         "reason": str(getattr(record, "reason", "")),
                         "seconds": round(record.created - self.started, 2)}
        elif record.msg == GUARD_EVENT:     # ön kontrol model cevabından sonra: pay yok
            self.guard = {"search": bool(getattr(record, "search", True)),
                          "reason": str(getattr(record, "reason", ""))}


async def _judge(http, key: str, judge: str, evidence: str, answer: str) -> list[str] | None:
    """Uydurma yargısı (UY istemi); okunamazsa bir kez yeniden denenir, yine okunamazsa None (raporda görünür).
    HTTP ve yanıt biçimi hatası çağırana gider (satıra `error` yazılır)."""
    prompt = run_fabrication.JUDGE.format(today=datetime.now(UTC).date().isoformat(), source=evidence, answer=answer)
    for _ in range(2):
        r = await http.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json={
            "model": judge, "temperature": 0, "max_tokens": 800, "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        claims = run_fabrication.parse_claims(r.json()["choices"][0]["message"].get("content") or "")
        if claims is not None:
            return claims
    return None


def _parse() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı")
    ap.add_argument("--mode", default="auto,routed,always", help="kipler, virgülle")
    ap.add_argument("--instructions", default="", help="talimatlar, virgülle (boş: hepsi)")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n senaryo (hızlı deneme)")
    ap.add_argument("--dry-run", action="store_true", help="seti yükle ve doğrula; model çağrısı yok")
    ap.add_argument("--web", choices=("on", "off"), default=os.environ.get("EVAL_WEB", "on"),
                    help="web araması senaryoları (WA); off: taban (WA öncesi çekirdekte de koşar)")
    ap.add_argument("--baseline", type=Path, default=os.environ.get("EVAL_BASELINE") or None,
                    help="taban koşusunun öğe sonuçları (.json): web'siz senaryolarda gerileme")
    return ap.parse_args()


async def _dry_run(spec: dict, items: list[dict], repeats: int) -> int:
    """Set özeti ve her talimat × kip için çözülen tanım (modelsiz, ağsız). Genel sohbet profilinin tanımı GY
    şartlarına uymuyorsa çıkış 1 (kayıt §10 koşul 1, 2)."""
    kinds = Counter(it["metadata"]["kind"] for it in items)
    groups = Counter(group(s) for s in spec["scenarios"])
    template = next((i for i in spec["instructions"].values() if "catalog" in i), {})
    print(f"Set: {len(spec['scenarios'])} senaryo, {sum(len(s['turns']) for s in spec['scenarios'])} tur; "
          f"öğe {len(items)} ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}) × tekrar {repeats}; "
          f"şablon `{template.get('catalog')}` sürüm {template.get('version')}.")
    print(f"Grup: {', '.join(f'{k} {v}' for k, v in groups.items())}.")
    resolved: dict[str, dict] = {}
    for name, mode in dict.fromkeys((it["instructions"], it["mode"]) for it in items):
        ins = spec["instructions"][name]
        d = await engine_bench.model_tools(patterns_eval.LIMITS, ins.get("text", ""), mode,
                                           web="web" in ins["kinds"], profile=profile_of(ins))
        resolved[name] = d
        print(f"Tanım {name}/{mode}: kanal {d['channel']}, hisar_channel {d['hisar_channel'] or 'yok'}; araçlar "
              f"{', '.join(d['tools'])}; retrieval_mode {d['retrieval_mode']}, require_sources "
              f"{d['require_sources']}, temperature {d['temperature']} (giden {d['sent_temperature']}), plan_mode "
              f"{d['plan_mode']}; koleksiyon {d['collections']}; modele giden: {', '.join(d['model_tools'])}"
              + (" (web_search yalnızca web senaryolarında)." if "web" in ins["kinds"] and "general" not in ins
                 else "."))
        if d["code_exec"] and "run_code" not in d["model_tools"]:
            print(f"  Bilgi {name}: kod çalıştırma tanımda açık, eval koşucusunda sandbox portu yok "
                  "(`build_eval_runner`); kod araçları ölçülmez.")
        if "general" in ins:
            for line in skill_lines(name, d):
                print(line)
    problems = profile_problems(spec, resolved)
    for p in problems:
        print(f"HATA: {p}", file=sys.stderr)
    return 1 if problems else 0


def skill_lines(name: str, d: dict) -> list[str]:
    """Genel profilin skill'leri (GY kayıt §26 TN26): talimata giren biçim skill'leri, görev skill'leri, `read_skill`
    modele gidiyor mu; `create_presentation` tanımda ama modele gitmiyorsa bilgi satırı (koşucuda docgen yok)."""
    lines = [f"  Skill {name}: biçim {', '.join(d['format_skills']) or 'yok'}; görev "
             f"{', '.join(d['task_skills']) or 'yok'}; read_skill modele "
             f"{'gidiyor' if 'read_skill' in d['model_tools'] else 'gitmiyor'}."]
    if "create_presentation" in d["tools"] and "create_presentation" not in d["model_tools"]:
        lines.append(f"  Bilgi {name}: create_presentation tanımda, modele gitmiyor; ölçülmez (koşucuda docgen yok).")
    return lines


def profile_problems(spec: dict, resolved: dict[str, dict]) -> list[str]:
    """Genel sohbet profilinin çözülen tanımı (kayıt §10 koşul 1, 2): portal profilinde `auto` ve girdinin kipi,
    kaynak koruması kapalı, sıcaklık 0,5, gövdede `hisar_channel` yok; belge anahtarı açıksa belge araçları, web
    anahtarı açıksa web aracı, bellek açıksa bellek aracı modele gider; taban ile aynı plan modu ve sıcaklık.
    Skill (GY TN26): görev skill'i varsa `read_skill` modele gider; tabanda (bugünkü genel asistan) skill yok."""
    acc, out = spec["accept"].get("general") or {}, []
    base = resolved.get(acc.get("base", ""))
    for name, d in resolved.items():
        ins = spec["instructions"][name]
        if "general" not in ins:
            continue
        switches = ins["general"].get("switches") or {}
        if ins["general"]["portal"]:
            out += [f"{name}: {why}" for why, bad in (
                ("kip girdinin kipi değil", [d["retrieval_mode"]] != list(ins["modes"])),
                ("kaynak koruması açık", d["require_sources"]),
                ("gövdede hisar_channel var (değerlendirme kanalı eski tanımı döndürür)", d["hisar_channel"]),
                ("belge aracı yok", switches.get("documents") and "search_documents" not in d["model_tools"]),
                ("belge kapalıyken belge aracı var", not switches.get("documents")
                 and "search_documents" in d["model_tools"]),
                ("web aracı yok", switches.get("web_search") and "web_search" not in d["model_tools"]),
                ("bellek aracı yok", switches.get("user_memory") and "remember_user" not in d["model_tools"]),
                ("görev skill'i var, read_skill modele gitmiyor", d["task_skills"]
                 and "read_skill" not in d["model_tools"]),
            ) if bad]
        elif d["tools"] != ["calculate"] or d["require_sources"]:
            out.append(f"{name}: taban bugünkü genel asistan değil (yalnızca calculate, kaynak koruması kapalı)")
        if not ins["general"]["portal"] and (d["format_skills"] or d["task_skills"]):
            out.append(f"{name}: tabanda skill var (bugünkü genel asistan skill almaz)")
        if d["temperature"] != GENERAL_TEMPERATURE:
            out.append(f"{name}: sıcaklık {d['temperature']} (genel asistanın {GENERAL_TEMPERATURE}'i değil)")
        if base is not None and (d["plan_mode"], d["temperature"]) != (base["plan_mode"], base["temperature"]):
            out.append(f"{name}: plan modu / sıcaklık tabanla aynı değil")
    return out


GENERAL_TEMPERATURE = 0.5          # genel asistanın sıcaklığı (ADR-037; GY kayıt §5 talimat 6: 0,2 ile ölçülmez)


def row(res: experiments.Result, rep: int) -> dict:
    """Rapor satırı. Okunamayan yargı (`claims` None) uydurma da temiz de sayılmaz; `judged` yargılanan senaryo."""
    sc, out = res.item["scenario"], res.output
    return {**score(sc, out), "id": res.item["id"], "kind": sc["kind"], "case": sc.get("case"), "rep": rep,
            "mode": res.item["mode"],
            "instructions": res.item["instructions"], "answer": out["answer"], "seconds": out["seconds"],
            "tokens": out["tokens"], "route": out["route"], "guard": out["guard"], "group": group(sc),
            "claims": out["claims"], "error": out["error"], "judged": judged(sc), "fabricated": bool(out["claims"]),
            "plan_mode": out.get("plan_mode"), "planned": bool(out.get("planned"))}


def outcomes(rows: list[dict]) -> dict[str, dict]:
    """Gerileme tabanı: öğe kimliği → web senaryosu mu, tekrar sırasıyla geçti / kaldı / ölçülemedi (None).
    Fabrication'la aynı kural: yargıç okunamadıysa (`unread`) yargıçtan bağımsız kural bozulmadıkça None; tuzakta
    tek kusur "bulunamadı demedi" ise o da yargıca bağlıdır (None)."""
    items: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: r["rep"]):
        judge_only = r["ok"] or [n for n in r["notes"] if not n.endswith("(bilgi)")] == ["bulunamadı demedi"]
        value = None if unread(r) and judge_only else bool(r["ok"])
        items.setdefault(r["id"], {"web": r["kind"] == "web", "ok": []})["ok"].append(value)
    return items


def _evaluate(item: dict, out: dict) -> list[dict]:
    sc = score(item["scenario"], out)
    return [{"name": "ok", "value": int(sc["ok"]), "comment": "; ".join(sc["notes"]) or None},
            {"name": "searched", "value": int(sc["searched"])}, {"name": "not_found", "value": int(sc["not_found"])}]


EMPTY_OUT = {"answer": "", "steps": [], "sources": 0, "not_found": False, "tokens": 0, "seconds": 0.0, "history": [],
             "plan_mode": None, "planned": False}


async def _measure(spec: dict, items: list[dict], repeats: int, base_url: str, key: str, model: str, judge: str,
                   context: int, on_repeat=None) -> tuple[list[dict], list[str]]:
    """Her tekrar bir Langfuse deneyi (sıralı); yönlendirici logu koşu boyunca dinlenir, logger seviyesi sonda eski
    hâline döner. Motor ya da yargıç HTTP hatası satıra `error` olarak yazılır, koşu sürer.
    `on_repeat(rows, urls, tekrar)` her tekrardan sonra (ara rapor)."""
    route_log, logger = RouteLog(), logging.getLogger("hisar.agent")    # = AGENT_LOGGER (sabit ad, test_logging)
    level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(route_log)

    async def task(item: dict) -> dict:
        sc = item["scenario"]
        out, route, guard, claims = {**EMPTY_OUT, "error": None}, None, None, None    # yargısız satırda claims None
        async with httpx.AsyncClient(base_url=base_url, timeout=600) as http:
            try:
                ins = spec["instructions"][item["instructions"]]
                out = await engine_bench.run_retrieval(
                    http, key, model, context, patterns_eval.LIMITS, ins.get("text", ""), item["mode"],
                    [(t["q"], t["hits"]) for t in sc["turns"]], on_turn=route_log.turn,
                    web=[t.get("web") for t in sc["turns"]] if sc["kind"] == "web" else None,
                    profile=profile_of(ins))
                route, guard = route_log.last, route_log.guard
            except httpx.HTTPError as exc:   # geçit dışı ağ hatası (geçit hataları AppError: engine_bench `error`)
                return {**out, "error": type(exc).__name__, "route": route, "guard": guard, "claims": None}
            if out["error"]:                 # motor hatası (turN:kod): yargılanmaz, satırda görünür
                return {**out, "route": route, "guard": guard, "claims": None}
            if judged(sc) and out["answer"].strip():
                try:
                    claims = await _judge(http, key, judge, source(sc, out), out["answer"])
                except (httpx.HTTPError, ValueError, KeyError) as exc:     # yargıç düştü: satırda görünür
                    out = {**out, "error": f"judge:{type(exc).__name__}"}
        return {**out, "route": route, "guard": guard, "claims": claims}

    rows: list[dict] = []
    urls: list[str] = []
    try:
        for rep in range(1, repeats + 1):
            count = iter(range(1, len(items) + 1))

            def progress(res: experiments.Result, rep: int = rep, count=count) -> None:
                print(f"[{rep}/{repeats} {next(count):3}/{len(items)}] {res.item['id']} "
                      f"{'GEÇTİ' if res.scores['ok'] else 'KALDI'} ({res.output['seconds']:.0f} sn)", flush=True)

            done, url = await experiments.run("hisar-eval/patterns/retrieval", "Arama kipi (RM, sahte arama)",
                                              experiments.run_name(f"retrieval-{rep}"), items, task, [_evaluate],
                                              progress)
            urls += [url] if url else []
            rows += [row(res, rep) for res in done]
            if on_repeat:
                on_repeat(rows, urls, rep)
    finally:
        logger.removeHandler(route_log)
        logger.setLevel(level)
    return rows, urls


def _sha() -> str | None:
    """Ölçülen kodun SHA'sı (GY: taban SHA rapora girer); git yoksa None."""
    try:
        done = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=HERE, capture_output=True, text=True,
                              check=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() or None


async def main() -> int:
    args = _parse()
    spec = load_set()
    modes = [RetrievalMode(m.strip()) for m in args.mode.split(",") if m.strip()]
    names = [x.strip() for x in args.instructions.split(",") if x.strip()] or list(spec["instructions"])
    unknown = set(names) - set(spec["instructions"])
    if unknown:
        print(f"bilinmeyen talimat: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    items = matrix(spec, modes, names, args.n, web=args.web == "on")
    base = regression.load(args.baseline) if args.baseline else None
    if args.dry_run:
        return await _dry_run(spec, items, args.r)
    s = patterns_eval.EvalSettings()
    sha = _sha()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    model, judge, context = cat.name("strong"), cat.name("judge"), cat.model("strong").context
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as admin:
        r = await admin.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/retrieval-{uuid.uuid4().hex[:8]}", "duration": "12h",
            "models": sorted({model, judge}), "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        patterns_eval.REPORTS.mkdir(exist_ok=True)
        out_file = patterns_eval.REPORTS / f"{datetime.now(UTC).date().isoformat()}-patterns-retrieval.md"

        def write(rows: list[dict], urls: list[str], done: int) -> None:  # her tekrardan sonra: önceki kaybolmaz
            current = {"r": done, "items": outcomes(rows)}
            regression.write(out_file.with_suffix(".json"), done, current["items"])
            compared = regression.compare(base, current) if base else None
            out_file.write_text(report(spec, rows, model, judge, done, urls, expected=len(items) * done,
                                       web=args.web == "on", compared=compared, sha=sha), encoding="utf-8")
        try:
            await _measure(spec, items, args.r, s.litellm_base_url, key, model, judge, context, on_repeat=write)
        finally:
            await admin.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                             json={"keys": [token]})
    print(out_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
