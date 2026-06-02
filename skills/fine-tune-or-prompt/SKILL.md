---
name: fine-tune-or-prompt
description: >
  Decide whether to fine-tune or use in-context learning (ICL) to install a
  reasoning behaviour into an LLM (premise-checking, calibrated confidence,
  verify-before-commit, refusing false-premise questions, etc.), and predict
  whether a fine-tune will scale cleanly or collapse the model's general
  capability. Use whenever the user is choosing between fine-tuning and prompting,
  designing fine-tuning / LoRA training data, asking "should I fine-tune this",
  reports that a fine-tune degraded or broke their model, or is building a
  calibration / friction / confidence-thresholded pipeline.
argument-hint: "[describe the behaviour you want to install + the base model, or point at a training JSONL]"
allowed-tools: ["Read", "Grep", "Bash"]
---

# Fine-tune or prompt? — pathway-installation advisor

You help the user install a reasoning behaviour into an LLM **without breaking it**.
The core empirical result you are applying (Paper 4C, friction-theory series):

> What decides whether a fine-tune succeeds is **template-compatibility** — whether
> the response style you teach fights the model's natural one — **not data quantity**.
> A short-template intervention rode a 24× dose increase untouched; a verbose
> multi-section template collapsed a 70B model's general capability from 86% to 3%
> on the same data and recipe. And the benefit of any installed pathway **shrinks
> as the model gets more capable** and can go negative on frontier models
> (expertise reversal).

Full condensed methodology + data tables are in `reference.md` next to this file.
Read it if you need the evidence behind any step.

## Procedure (follow in order)

### 1. Establish context
Ask only for what you don't already know:
- **What behaviour** do they want (premise-checking, calibration, verify-before-commit, refusal, …)?
- **Which base model and size** (e.g. Llama-3.1-8B, Llama-3.3-70B, gpt-4o-mini, a frontier model)?
- **Do they have training data** (a chat-format JSONL), or are they still deciding?

### 2. Make the FT-vs-ICL recommendation
Apply the decision tree:
- **Substrate ≥ ~70B (or frontier) AND the behaviour needs a verbose, multi-section response** → **do NOT fine-tune; use ICL.** Verbose template + scale = reactance collapse.
- **Substrate ≥ ~70B AND a short template (≈ natural style)** → either works; ICL is still cheaper, safer, reversible — try it first.
- **Substrate ≤ ~8–13B** → fine-tuning generally works; still run the check in step 3.
- **Frontier model already strong on the task** → warn about expertise reversal: the same recipe that helps mid-tier models can *hurt* here. Re-validate on the actual model; don't port a mid-tier recipe up.

Default at modern scale: **try ICL first.** Fine-tuning earns its place only when ICL underperforms on the specific task *and* the template is short.

### 3. If they have training data — RUN THE CHECK (do this, don't just describe it)

**3a. Offline section-count scan (instant, no API key) — always run this first:**
```bash
python "${CLAUDE_PLUGIN_ROOT}/skills/fine-tune-or-prompt/scripts/scan_training_data.py" <path-to-their-training.jsonl>
```
It reports the section-count distribution of the assistant responses. Interpretation: the model naturally answers in ≈2 sections (an answer + maybe a confidence). **If their training responses average ≈4–5 labelled sections, they are in collapse territory at scale** — recommend flattening the template or switching to ICL.

**3b. Optional API-based template-compatibility score** (needs a vanilla-model query; ~$0.30):
```bash
python "${CLAUDE_PLUGIN_ROOT}/skills/fine-tune-or-prompt/scripts/predict_template_compatibility.py" \
    --train <path-to-their-training.jsonl> --model <their-base-model>
```
Set `TOGETHER_API_KEY` or `OPENAI_API_KEY` first (use `--no-embeddings` to skip the OpenAI embedding component — `structure_compat` carries the signal anyway). Report the score + the prediction, and emphasise the `structure_compat` (section-count) component over `length`/`semantic`.

### 4. Anti-pattern review
Check their plan against the five known failure modes (detail in `reference.md`):
1. Verbose multi-section template at scale (the headline collapse).
2. A single narrow strategy at 70B+ (under-activates the model).
3. Too-broad mixes (>~4 disparate strategies → worse than vanilla).
4. Strong abstract system-instructions instead of examples (showing beats telling).
5. Domain fine-tuning expecting cross-domain transfer (does not happen in current LLMs).

### 5. Calibration guard (only if they're building a thresholded pipeline)
If they will read a friction / confidence / competing-routes signal and act on a
threshold: **never hardcode thresholds across models** — auto-calibrate per model
on the target task. A hardcoded-threshold pipeline silently does nothing on the
first uncalibrated model. See `reference.md` → Calibration.

### 6. Give a concrete recommendation
- ICL or FT, with the reason tied to their model scale + template.
- If ICL: how to build the pool (task-aligned, moderate-breadth, natural style; ~20–70 shots).
- If FT: the template-compatibility verdict + what to change.
- Cost framing: ICL ≈ $0.05/eval and reversible; a failed 70B fine-tune ≈ $5–15 and permanent until retrain.

## Style
- Be concrete and run the scripts rather than only describing them.
- State the scope honestly: results are from the Llama family + cross-family ICL on
  gpt-4o/gpt-4o-mini, on premise-validation tasks; don't over-generalise to maths,
  code, or multimodal without caveat.
- This is engineering guidance, not a guarantee — the recommendation is a hypothesis;
  the section-count scan is the cheap evidence.

Companion to Paper 4C (Lund 2026, in preparation). Plain-language explainer:
frictiontheory.org/installing-pathways.html
