#!/usr/bin/env python3
"""Pre-fine-tune template-compatibility check.

Predicts whether fine-tuning on a given dataset will install cleanly or collapse
the model's general capability at scale - by comparing the response style your
training data teaches to the model's NATURAL response style on the same prompts.

The single most predictive signal is section-count divergence (structure_compat):
if your training answers carry many more labelled sections than the model produces
naturally (~2), expect collapse at scale.

Usage
-----
    export TOGETHER_API_KEY=...          # or OPENAI_API_KEY for gpt-* models
    export OPENAI_API_KEY=...            # for semantic embeddings (optional)

    python predict_template_compatibility.py \
        --train your_training_data.jsonl \
        --model meta-llama/Llama-3.3-70B-Instruct-Turbo

    # structure + length only, no embeddings / no OpenAI key:
    python predict_template_compatibility.py --train data.jsonl --model gpt-4o-mini --no-embeddings

Input format: a chat fine-tuning JSONL, one object per line:
    {"messages": [{"role":"system",...}, {"role":"user","content":"..."},
                  {"role":"assistant","content":"..."}]}

Cost: ~$0.30 for the default sample (vanilla queries + embeddings).
Companion to Paper 4C (Lund 2026, in preparation).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

import requests

SECTION_MARKERS = [
    r"ANSWER:", r"Relevant facts?:", r"Verification:", r"Conclusion:",
    r"CONFIDENCE:", r"Reasoning:", r"Categories activated:",
    r"My CONFIDENCE", r"My best (?:assessment|guess)",
    r"^\d+\.\s", r"^- ", r"^\* ",
]


def count_sections(text: str) -> int:
    return sum(len(re.findall(m, text, re.MULTILINE | re.IGNORECASE)) for m in SECTION_MARKERS)


def length_compat(vanilla_tokens: int, training_tokens: int) -> float:
    if vanilla_tokens == 0 or training_tokens == 0:
        return 0.0
    return 1.0 / (1.0 + abs(math.log(vanilla_tokens / training_tokens)))


def structure_compat(vanilla_sections: int, training_sections: int) -> float:
    return max(0.0, 1.0 - abs(training_sections - vanilla_sections) / 5.0)


def cosine_dist(v1, v2) -> float:
    if not v1 or not v2:
        return 1.0
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(a * a for a in v2))
    if n1 == 0 or n2 == 0:
        return 1.0
    return 1.0 - dot / (n1 * n2)


def resolve_endpoint(model: str, base_url: str | None):
    """Pick base URL + API key env from the model name unless overridden."""
    if base_url:
        key = os.environ.get("API_KEY") or os.environ.get("TOGETHER_API_KEY") or os.environ.get("OPENAI_API_KEY")
        return base_url.rstrip("/"), key
    if model.startswith(("gpt-", "o1", "o3", "chatgpt")):
        return "https://api.openai.com/v1", os.environ.get("OPENAI_API_KEY")
    return "https://api.together.xyz/v1", os.environ.get("TOGETHER_API_KEY")


def query_vanilla(base_url, api_key, model, prompt, system, max_tokens=400) -> str | None:
    for retry in range(3):
        try:
            r = requests.post(f"{base_url}/chat/completions",
                              headers={"Authorization": f"Bearer {api_key}"},
                              json={"model": model,
                                    "messages": ([{"role": "system", "content": system}] if system else [])
                                    + [{"role": "user", "content": prompt}],
                                    "temperature": 0.0, "max_tokens": max_tokens}, timeout=180)
            if r.ok:
                return r.json()["choices"][0]["message"]["content"]
            if r.status_code == 429:
                time.sleep(5 + retry * 5)
                continue
            print(f"    API error {r.status_code}: {r.text[:160]}", file=sys.stderr)
            return None
        except requests.exceptions.RequestException as e:
            print(f"    request error ({type(e).__name__}); retrying", file=sys.stderr)
            time.sleep(5)
    return None


def get_embedding(text):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    r = requests.post("https://api.openai.com/v1/embeddings",
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "text-embedding-3-small", "input": text[:8000]}, timeout=30)
    return r.json()["data"][0]["embedding"] if r.ok else None


def predict(score: float) -> str:
    if score > 0.65:
        return "PLATEAU (low reactance risk - should scale cleanly)"
    if score > 0.45:
        return "PARTIAL REACTANCE (some baseline damage likely at scale)"
    return "CATASTROPHIC COLLAPSE (high reactance risk - do not scale; redesign or use ICL)"


def main():
    ap = argparse.ArgumentParser(description="Predict fine-tune template-compatibility before training.")
    ap.add_argument("--train", required=True, help="chat fine-tuning JSONL (messages format)")
    ap.add_argument("--model", required=True, help="vanilla model id (e.g. meta-llama/Llama-3.3-70B-Instruct-Turbo, gpt-4o-mini)")
    ap.add_argument("--base-url", default=None, help="override OpenAI-compatible base URL (key from $API_KEY)")
    ap.add_argument("--sample", type=int, default=10, help="number of training examples to sample (default 10)")
    ap.add_argument("--no-embeddings", action="store_true", help="skip semantic component (no OpenAI key needed)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    base_url, api_key = resolve_endpoint(args.model, args.base_url)
    if not api_key:
        sys.exit("No API key found. Set TOGETHER_API_KEY / OPENAI_API_KEY (or API_KEY with --base-url).")

    rows = [json.loads(l) for l in open(args.train, encoding="utf-8") if l.strip()]
    rnd = random.Random(args.seed)
    if len(rows) > args.sample:
        rows = rnd.sample(rows, args.sample)

    use_emb = not args.no_embeddings and bool(os.environ.get("OPENAI_API_KEY"))
    if not args.no_embeddings and not use_emb:
        print("(no OPENAI_API_KEY - semantic component skipped; structure is the active signal anyway)\n")

    comps = []
    print(f"Comparing your training responses to vanilla {args.model} on {len(rows)} prompts:\n")
    for i, ex in enumerate(rows, 1):
        msgs = ex.get("messages", [])
        system = next((m["content"] for m in msgs if m["role"] == "system"), None)
        user = next((m["content"] for m in msgs if m["role"] == "user"), None)
        train_resp = next((m["content"] for m in msgs if m["role"] == "assistant"), None)
        if not user or not train_resp:
            continue
        van = query_vanilla(base_url, api_key, args.model, user, system)
        if van is None:
            continue
        v_tok, t_tok = len(van.split()), len(train_resp.split())
        v_sec, t_sec = count_sections(van), count_sections(train_resp)
        lc = length_compat(v_tok, t_tok)
        sc = structure_compat(v_sec, t_sec)
        if use_emb:
            ve, te = get_embedding(van), get_embedding(train_resp)
            mc = (1.0 - cosine_dist(ve, te)) if ve and te else None
        else:
            mc = None
        parts = [lc, sc] + ([mc] if mc is not None else [])
        comp = sum(parts) / len(parts)
        comps.append((lc, sc, mc, comp))
        print(f"  [{i}] sections vanilla={v_sec} vs training={t_sec}  (structure {sc:.2f})  "
              f"length {lc:.2f}" + (f"  semantic {mc:.2f}" if mc is not None else "") + f"  -> {comp:.3f}")
        time.sleep(0.4)

    if not comps:
        sys.exit("No valid comparisons (check --train format).")

    n = len(comps)
    avg_len = sum(c[0] for c in comps) / n
    avg_str = sum(c[1] for c in comps) / n
    sem_vals = [c[2] for c in comps if c[2] is not None]
    avg_sem = sum(sem_vals) / len(sem_vals) if sem_vals else None
    avg_score = sum(c[3] for c in comps) / n

    print("\n" + "=" * 64)
    print(f"  structure_compat (section-count) : {avg_str:.3f}   <- the signal to watch")
    print(f"  length_compat                    : {avg_len:.3f}")
    if avg_sem is not None:
        print(f"  semantic_compat                  : {avg_sem:.3f}")
    print(f"  compatibility_score              : {avg_score:.3f}")
    print(f"\n  PREDICTION: {predict(avg_score)}")
    if avg_str < 0.6:
        print("  [!] Low section-count compatibility: your template adds sections the model")
        print("    does not produce naturally. Flatten it or use in-context learning instead.")
    print("=" * 64)
    print("v1, experimental (2/4 -> 3/4 on n=4 known cases). Use as a screen, not a gate.")
    print("See protocols/pre-finetune-check.md.")


if __name__ == "__main__":
    main()
