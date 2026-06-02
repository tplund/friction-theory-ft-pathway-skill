#!/usr/bin/env python3
"""Offline section-count scan of a fine-tuning dataset. No API key, instant.

    python scan_training_data.py path/to/training.jsonl

Counts the labelled sections in each assistant response. A vanilla instruct model
naturally answers in ~2 sections (an answer + maybe a confidence). If your training
responses average ~4-5 sections, the template fights the model's natural style and
is likely to collapse general capability at scale (Paper 4C, friction-theory series).

Input: chat fine-tuning JSONL, one object per line:
    {"messages": [{"role":"system",...}, {"role":"user","content":"..."},
                  {"role":"assistant","content":"..."}]}
Also accepts {"completion": "..."} / {"output": "..."} / {"response": "..."} rows.
"""
import json
import re
import sys

SECTION_MARKERS = [
    r"ANSWER:", r"Relevant facts?:", r"Verification:", r"Conclusion:",
    r"CONFIDENCE:", r"Reasoning:", r"Categories activated:", r"Rationale:",
    r"Step \d+:", r"My CONFIDENCE", r"My best (?:assessment|guess)",
    r"^\s*\d+\.\s", r"^\s*-\s", r"^\s*\*\s", r"^#{1,6}\s",
]


def count_sections(text):
    return sum(len(re.findall(m, text, re.MULTILINE | re.IGNORECASE)) for m in SECTION_MARKERS)


def assistant_text(row):
    msgs = row.get("messages")
    if isinstance(msgs, list):
        for m in reversed(msgs):
            if m.get("role") == "assistant":
                return m.get("content", "")
    for k in ("completion", "output", "response", "assistant"):
        if isinstance(row.get(k), str):
            return row[k]
    return None


def bar(n, width=40, scale=1):
    return "#" * min(width, int(round(n / scale)))


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: python scan_training_data.py <training.jsonl>")
    path = sys.argv[1]

    counts, skipped = [], 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            txt = assistant_text(row)
            if not txt:
                skipped += 1
                continue
            counts.append(count_sections(txt))

    if not counts:
        sys.exit("No assistant responses found. Expected a chat JSONL with messages[].role=='assistant'.")

    n = len(counts)
    mean = sum(counts) / n
    mx = max(counts)
    verbose = sum(1 for c in counts if c >= 4)

    print("=" * 60)
    print(f"Section-count scan: {path}")
    print(f"  responses analysed: {n}" + (f"  (skipped {skipped})" if skipped else ""))
    print("=" * 60)

    hist = {}
    for c in counts:
        bucket = c if c <= 6 else 7
        hist[bucket] = hist.get(bucket, 0) + 1
    scale = max(1, max(hist.values()) / 30)
    print("\n  sections  responses")
    for b in range(0, 8):
        if b in hist:
            label = "7+" if b == 7 else str(b)
            print(f"  {label:>7}   {hist[b]:>5}  {bar(hist[b], scale=scale)}")

    print(f"\n  mean sections per response : {mean:.1f}")
    print(f"  max                        : {mx}")
    print(f"  responses with >=4 sections: {verbose}/{n} ({100*verbose/n:.0f}%)")

    print("\n  Verdict:")
    if mean >= 3.5 or verbose / n >= 0.5:
        print("  [COLLAPSE RISK] Your template adds many more sections than a model")
        print("  produces naturally (~2). At 70B+ scale this is the pattern that collapsed")
        print("  general capability (MMLU 86% -> 3%). Flatten the template, or use ICL.")
    elif mean >= 2.6:
        print("  [WATCH] Moderately structured template. Likely survivable at small scale,")
        print("  riskier at 70B+. Consider trimming sections or testing ICL first.")
    else:
        print("  [OK] Template is close to natural answer shape (~2 sections). This is the")
        print("  compatible regime that scaled cleanly through a 24x dose increase.")
    print("\n  Next: for an API-based compatibility score, run")
    print("  predict_template_compatibility.py --train <this file> --model <base model>.")
    print("=" * 60)


if __name__ == "__main__":
    main()
