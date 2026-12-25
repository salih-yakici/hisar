"""Uydurma yargıcının model etiketiyle örtüşmesi (GNS K1; kurallar `evals/judge_labels.py`). Ağ ve model yok.

1. Örnek seç (saklanan cevaplardan, seviye × yargıç işareti katmanlı):
   label_judge.py sample <seviye başına -answers.json ...> --seed <tohum> --out evals/reports/<ad>
   → `<ad>.yaml` (etiketler), `<ad>-ornekler.md` (kanıt ve cevap), `<ad>-secim.json` (seviye, karar, bölme; etiketler
   commit edilene kadar AÇILMAZ).
2. `<ad>.yaml` doldurulur ve commit edilir. O ana kadar seviye raporları, cevap dosyaları ve Langfuse koşusu da
   açılmaz (`judge_labels.CLOSED`). İlk `agree` etiketleri kilitler (`<ad>-kilit.json`): sonra değişen
   etiket reddedilir.
3. Ayar bölmesi: label_judge.py agree <-answers.json ...> --labels <ad>.yaml --split tune
   İstem değişirse (ayrı commit, `JUDGE_VERSION` artar): run_retrieval.py --rejudge <...> --only <ad>.yaml; sonra
   yine 3.
4. İstem dondurulunca bütün seviyeler yeniden yargılanır (`--rejudge`, `--only`'siz); sınama bir kez: --split test."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import agreement
import judge_labels
import retrieval_store
import yaml
from patterns import run_retrieval

OUT = {agreement.TUNE: "-ortusme-ayar", agreement.TEST: "-ortusme-sinama"}


def selection_of(labels: Path) -> Path:
    return labels.with_name(labels.stem + "-secim.json")


def committed(path: Path) -> str | None:
    """Etiket dosyasının son commit'i; commit edilmemiş ya da sonra değişmişse None."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args, "--", path.name], cwd=path.resolve().parent, capture_output=True,
                              text=True, check=True, timeout=10).stdout.strip()
    try:
        return None if git("status", "--porcelain") else git("log", "-1", "--format=%h") or None
    except (OSError, subprocess.SubprocessError):
        return None


def sample(files: list[dict], n: int, seed: int, out: Path) -> None:
    labels, samples, selection = judge_labels.build(files, n, seed)
    path = out.with_name(out.name + ".yaml")
    if path.exists():
        raise ValueError(f"etiket dosyası var, üzerine yazılmaz: {path}")
    path.write_text(yaml.safe_dump(labels, allow_unicode=True, sort_keys=False, width=110), encoding="utf-8")
    out.with_name(out.name + "-ornekler.md").write_text(samples, encoding="utf-8")
    selection_of(path).write_text(json.dumps(selection, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{path}: {len(labels['labels'])} örnek, tohum {seed}. Etiketler commit edilmeden {selection_of(path).name} "
          "açılmaz.")


def agree(files: list[dict], path: Path, split: str) -> None:
    labels = yaml.safe_load(path.read_text(encoding="utf-8"))
    empty = judge_labels.unlabelled(labels)
    if empty:
        raise ValueError(f"etiketi yazılmamış örnek: {len(empty)}")
    commit = committed(path)
    if commit is None:
        raise ValueError("etiket dosyası önce commit edilir; yargıç kararları sonra açılır")
    lock = path.with_name(path.stem + "-kilit.json")
    locked = json.loads(lock.read_text(encoding="utf-8")) if lock.exists() else {
        "labels": judge_labels.lock(labels), "commit": commit}
    if locked["labels"] != judge_labels.lock(labels):
        raise ValueError(f"etiketler ilk örtüşmeden sonra değişmiş (kör değil): {locked['commit']} sürümüne dönülür")
    out = path.with_name(f"{path.stem}{OUT[split]}.md")
    if split == agreement.TEST and out.exists():
        raise ValueError(f"sınama bölmesi bir kez okunur (yeni istem yeni örnek ister): {out}")
    selection = json.loads(selection_of(path).read_text(encoding="utf-8"))
    found = judge_labels.compare(labels, selection, judge_labels.verdicts(files, labels), split)
    meta = {"seed": labels["seed"], "judge": files[0]["judge"], "judge_version": files[0]["judge_version"],
            "labels_commit": locked["commit"], "pool": selection["pool"], "items": selection["items"]}
    lock.write_text(json.dumps(locked), encoding="utf-8")
    out.write_text(judge_labels.report(found, meta), encoding="utf-8")
    print(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Yargıç ve model etiketi örtüşmesi (GNS K1)")
    sub = ap.add_subparsers(dest="command", required=True)
    first, second = sub.add_parser("sample"), sub.add_parser("agree")
    for p in (first, second):
        p.add_argument("files", nargs="+", type=Path, help="seviye başına saklanan cevaplar (-answers.json)")
    first.add_argument("--seed", type=int, required=True)
    first.add_argument("-n", type=int, default=judge_labels.SAMPLE_SIZE)
    first.add_argument("--out", type=Path, required=True, help="dosya adı kökü")
    second.add_argument("--labels", type=Path, required=True)
    second.add_argument("--split", choices=tuple(OUT), default=agreement.TUNE)
    args = ap.parse_args(argv)
    try:
        spec = run_retrieval.load_set()
        files = [retrieval_store.check(retrieval_store.load(f), spec) for f in args.files]
        if args.command == "sample":
            sample(files, args.n, args.seed, args.out)
        else:
            agree(files, args.labels, args.split)
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
