"""Arama kipi ölçümünün saklanan cevapları (GNS adım 4; saf): `<rapor>-answers.json`. Cevabın tamamı, yargıcın gördüğü
kanıt ve ölçümün günü durur; yargı bunlardan ayrı koşar (`run_retrieval.py --rejudge`), model yeniden koşmaz.

Yalnız sentetik setin satırları yazılır ve okunur (`check`): bu dosyadan etiketleme örneği seçilir, müşteri metni
giremez."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

KIND = "hisar-eval/patterns/retrieval"
TAIL = "-answers.json"


def set_digest(spec: dict) -> str:
    """Senaryoların özeti: saklanan cevap başka setle puanlanmaz."""
    plain = [{**s, "turns": [{k: v for k, v in t.items() if k != "hits"} for t in s["turns"]]}
             for s in spec["scenarios"]]
    return hashlib.sha256(json.dumps(plain, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def pack(rows: list[dict]) -> list[dict]:
    """Rapor satırları → saklanan satırlar (konuşma kanıtın içinde)."""
    return [{"id": r["id"], "rep": r["rep"], "answer_id": r["answer_id"],
             "out": {k: v for k, v in r["out"].items() if k != "history"}} for r in rows]


def path_for(report: Path) -> Path:
    return report.with_name(report.stem + TAIL)


def write(report: Path, meta: dict, rows: list[dict]) -> None:
    path_for(report).write_text(json.dumps({"kind": KIND, **meta, "rows": rows}, ensure_ascii=False, indent=1),
                                encoding="utf-8")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check(data: dict, spec: dict) -> dict:
    """Dosya bu ölçümün ve bu setin mi; değilse ValueError."""
    if data.get("kind") != KIND or data.get("set") != set_digest(spec):
        raise ValueError("cevap dosyası bu setin değil (set değişmiş ya da başka ölçüm)")
    known = {s["id"] for s in spec["scenarios"]}
    strange = {r["id"] for r in data["rows"] if r["id"].rsplit("/", 1)[-1] not in known}
    if strange:
        raise ValueError(f"sette olmayan senaryo: {', '.join(sorted(strange))}")
    return data
