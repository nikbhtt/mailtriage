"""Command line: triage a folder of .eml/.txt files or a CSV export, or evaluate the model."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from .model import TextModel
from .router import Triage, TriageConfig
from .synth import generate


def _load_config(path: str | None) -> TriageConfig:
    if not path:
        return TriageConfig()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return TriageConfig(**data)


def _iter_inputs(src: Path):
    if src.is_dir():
        for f in sorted(src.iterdir()):
            if f.suffix.lower() in (".eml", ".txt"):
                yield f.name, {"raw": f.read_text(encoding="utf-8", errors="replace")}
    elif src.suffix.lower() == ".csv":
        with src.open(newline="", encoding="utf-8") as fh:
            for i, row in enumerate(csv.DictReader(fh)):
                yield row.get("id") or str(i + 1), {"text": row.get("body", ""), "sender": row.get("from", ""), "subject": row.get("subject", "")}
    else:
        yield src.name, {"raw": src.read_text(encoding="utf-8", errors="replace")}


def cmd_triage(args) -> int:
    t = Triage(_load_config(args.config))
    results = []
    for ident, item in _iter_inputs(Path(args.source)):
        d = t.triage_raw(item["raw"]) if "raw" in item else t.triage_text(item["text"], item["sender"], item["subject"])
        results.append({"id": ident, **d.to_dict()})
    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    queues = Counter(r["queue"] for r in results)
    prio = Counter(r["priority"] for r in results)
    print(f"{len(results)} emails triaged")
    for q, n in queues.most_common():
        print(f"  {q:<14} {n}")
    print("priority: " + ", ".join(f"{k}={v}" for k, v in prio.most_common()))
    for r in results:
        if r["priority"] == "critical":
            print(f"  CRITICAL {r['id']}: {'; '.join(r['reasons'])}")
    return 1 if args.fail_on_critical and prio.get("critical") else 0


def cmd_evaluate(args) -> int:
    train = generate(n_per_class=40, seed=7)
    test = generate(n_per_class=args.n, seed=args.seed)
    model = TextModel().fit([x for x, _ in train], [y for _, y in train])
    t = Triage(model=model)
    correct = sum(t.triage_text(x).category == y for x, y in test)
    acc = correct / len(test)
    print(f"accuracy on {len(test)} held-out synthetic emails (seed {args.seed}): {acc:.3f}")
    return 0 if acc >= args.min_accuracy else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mailtriage", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("triage", help="triage emails from a folder, .eml/.txt file or CSV (id,from,subject,body)")
    a.add_argument("source")
    a.add_argument("--config", help="JSON with queues, min_model_confidence, vip_domains")
    a.add_argument("--out", help="write decisions as JSON")
    a.add_argument("--fail-on-critical", action="store_true")
    a.set_defaults(func=cmd_triage)
    e = sub.add_parser("evaluate", help="accuracy on held-out synthetic emails")
    e.add_argument("--n", type=int, default=25)
    e.add_argument("--seed", type=int, default=99)
    e.add_argument("--min-accuracy", type=float, default=0.9)
    e.set_defaults(func=cmd_evaluate)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
