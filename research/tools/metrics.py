"""Compute scoped binary contradiction metrics; abstentions are explicit.
Input CSV columns: case_id, expected, predicted.
expected: contradicted|consistent; predicted: contradicted|consistent|inconclusive.
Include every pre-registered case; encode missing predictions as inconclusive.
Validate input case IDs against the frozen manifest separately.
This computes resolved-case precision/recall plus all-positive recall and coverage.
"""
import argparse
import csv
import json

def ratio(n, d):
    return n / d if d else None

def score(rows):
    counts = dict(tp=0, tn=0, fp=0, fn=0, abstain_pos=0, abstain_neg=0)
    seen = set()
    for row in rows:
        cid, e, p = (row[k].strip() for k in ("case_id", "expected", "predicted"))
        if not cid or cid in seen or e not in {"contradicted", "consistent"} or p not in {"contradicted", "consistent", "inconclusive"}:
            raise ValueError(f"Invalid or duplicate case: {cid!r}")
        seen.add(cid)
        if p == "inconclusive":
            key = "abstain_pos" if e == "contradicted" else "abstain_neg"
        elif e == "contradicted":
            key = "tp" if p == e else "fn"
        else:
            key = "tn" if p == e else "fp"
        counts[key] += 1
    tp, tn, fp, fn, ap, an = counts.values()
    n = len(seen)
    return {**counts, "n": n, "coverage": ratio(n-ap-an,n),
            "precision_resolved": ratio(tp,tp+fp),
            "recall_resolved": ratio(tp,tp+fn),
            "recall_all_positives": ratio(tp,tp+fn+ap),
            "accuracy_resolved": ratio(tp+tn,n-ap-an)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    args = parser.parse_args()
    with open(args.csv, newline="", encoding="utf-8") as f:
        print(json.dumps(score(csv.DictReader(f)), indent=2))

if __name__ == "__main__":
    main()
