#!/usr/bin/env python3
"""
Grade a generated exam from its sidecar manifest and append per-question
rows to results/scores.csv (greppable per-topic score history).

Usage:
    python3 score_exam.py --manifest exams/Drill_1_manifest.json \
        --answers "a,b,c,d,-,a"          # '-' = left blank (scored wrong)
"""
import argparse, csv, json, os, sys
from collections import defaultdict

EDU_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(EDU_DIR, "results", "scores.csv")
FIELDS = ["date", "bank", "exam", "qid", "section", "given", "correct", "result"]


def score(manifest, given):
    qs = manifest["questions"]
    if len(given) != len(qs):
        sys.exit(f"Answer count {len(given)} != question count {len(qs)}")
    rows = []
    for q, g in zip(qs, given):
        g = g.strip().lower()
        rows.append({
            "date": manifest["date"], "bank": manifest["bank"],
            "exam": manifest["exam"], "qid": q["id"], "section": q["section"],
            "given": g, "correct": q["answer"].lower(),
            "result": 1 if g == q["answer"].lower() else 0,
        })
    return rows


def append_rows(rows, csv_path):
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    new_file = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        w.writerows(rows)


def print_summary(rows):
    by_sec = defaultdict(lambda: [0, 0])
    for r in rows:
        by_sec[r["section"]][0] += r["result"]
        by_sec[r["section"]][1] += 1
    total = sum(r["result"] for r in rows)
    print(f"\nScore: {total}/{len(rows)} ({100*total/len(rows):.0f}%)\n")
    for sec, (ok, n) in sorted(by_sec.items(), key=lambda x: x[1][0] / x[1][1]):
        print(f"  {ok}/{n:<3} {100*ok/n:>3.0f}%  {sec}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--answers", required=True, help="comma-separated letters; '-' for blank")
    ap.add_argument("--csv", default=DEFAULT_CSV)
    args = ap.parse_args()

    manifest = json.load(open(args.manifest))
    rows = score(manifest, args.answers.split(","))
    append_rows(rows, args.csv)
    print_summary(rows)
    print(f"\nRecorded {len(rows)} rows -> {args.csv}")


if __name__ == "__main__":
    main()
