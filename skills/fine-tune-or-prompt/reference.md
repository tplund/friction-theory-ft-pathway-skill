# Reference — FT-pathway methodology (condensed)

Evidence behind the `fine-tune-or-prompt` skill. From Paper 4C (Lund 2026, in preparation), friction-theory series. Full playbook + reproduction code: github.com/tplund/friction-theory-p4c-pathway-installation. Plain-language: frictiontheory.org/installing-pathways.html

## The core finding

Template-compatibility — not data quantity — decides whether a fine-tune scales. Same substrate (Llama-3.3-70B), same LoRA recipe (r=16, 3 epochs), same data scale, differing only in the response template taught:

| examples | PCHECK (short template) MMLU | Forward-framing (verbose 5-section) MMLU |
|---|---|---|
| 90 | 83% | 40% |
| 270 | 83% | 10% |
| 540 | 87% | **3%** |

PCHECK held through a 24× dose (to 2160 examples), MMLU 83–87% throughout. Forward-framing collapsed and got worse with more data. "More data = more damage" is a property of *incompatible templates*, not of high-dose fine-tuning.

## The capability inverse-U (expertise reversal)

Same in-context recipe (PCHECK 70-shot + logprob-recovery), GPQA Diamond, robust n=198:

| substrate | vanilla | + recipe | Δ |
|---|---|---|---|
| Llama-3.3-70B | 25.8% | 33.3% | +7.6pp |
| gpt-4o-mini | 30.3% | 34.8% | +4.5pp |
| gpt-4o | 42.9% | 41.4% | −1.5pp |

As baseline capability rises, the benefit shrinks and finally turns negative — the frontier model already does the careful thing, so the demonstration is noise (Kalyuga expertise reversal, reproduced across substrate capacity).

## Decision tree

```
Substrate ≥ ~70B / frontier?
├─ YES → verbose multi-section template needed?
│        ├─ YES → do NOT fine-tune; use ICL.
│        └─ NO (short template) → either; ICL first (cheaper, safer, reversible).
└─ NO (≤ ~8–13B) → fine-tune works; still run the section-count scan.
Frontier model already strong → expect expertise reversal; re-validate on it.
```

## Three race-start qualities (all must be calibrated)

| quality | too low | too high |
|---|---|---|
| breadth | one narrow direction under-activates a big model | >~4 disparate strategies → overload, worse than vanilla |
| task-relevance | generic priming teaches nothing transferable | over-specialised → narrow generalisation |
| template-compatibility | (no real failure) | verbose template fights natural style → collapse |

Episode count is a *multiplier* of fit-quality, not an independent lever: more examples help an aligned intervention and harm a misaligned one.

## Five anti-patterns

1. **Verbose multi-section template at scale** — the headline collapse (MMLU → 3%).
2. **Single narrow strategy at 70B+** — scored below vanilla.
3. **Too-broad mix (>~4 strategies)** — worse than vanilla on every metric. (Paper 2D additivity ceiling: combined frames never beat the best single, P_combined ≤ max.)
4. **Strong abstract system-instruction** — degraded hard-question accuracy; showing beats telling.
5. **Domain fine-tuning expecting cross-domain transfer** — music FT degraded *every* benchmark; current LLMs don't amplify a narrow skill into broad capability.

## Calibration (for any friction/confidence-thresholded pipeline)

Never hardcode thresholds across models — the raw signal is model-specific (cross-model correlation ≈ 0). Auto-calibrate per model on the **target task** (baseline signal is strongly task-dependent). Use the same `max_tokens` in calibration as in production. A hardcoded-threshold pipeline silently does nothing on the first uncalibrated model — and that false null reads as "the idea doesn't work."

## What "compatible" looks like

Compatible (scaled clean):
```
ANSWER: <answer>. <one-line reason or premise note>
CONFIDENCE: <0–100>
```
Incompatible (collapsed): a five-section `ANSWER / Relevant facts / Verification / Conclusion / CONFIDENCE` template. Same task, same data — opposite outcome.

## Scope / caveats

- Fine-tune dose tables are n=30 (large effects robust; the GPQA *lift* regresses with n: +19pp@n30 → +7.6pp@n198 — trust n=198 for magnitude).
- Two model families (Llama + OpenAI); FT reactance results are Llama-only.
- Premise-validation task family; may not generalise to maths/code/multimodal.
