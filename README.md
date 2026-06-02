# ft-pathway — a Claude Code skill: *fine-tune or prompt?*

A Claude Code plugin (one skill) that advises whether to **fine-tune or use in-context learning** to install a reasoning behaviour into an LLM, and **predicts whether a fine-tune will scale cleanly or collapse the model** — by checking your training data's template against the model's natural style.

When you ask your AI assistant *"should I fine-tune this model to always check premises?"* or *"my fine-tune broke the model — why?"*, this skill fires, walks the decision, and **runs a section-count / template-compatibility check on your actual training data**.

Based on **Paper 4C** of the friction-theory series (Lund 2026, in preparation). Plain-language explainer: [frictiontheory.org/installing-pathways.html](https://frictiontheory.org/installing-pathways.html). Full playbook + reproduction code: [friction-theory-p4c-pathway-installation](https://github.com/tplund/friction-theory-p4c-pathway-installation).

## What it knows

> Template-compatibility — not data quantity — decides whether a fine-tune scales. A short-template intervention rode a **24× dose** untouched; a verbose 5-section template collapsed a 70B model's general capability from **86% to 3%** on the same data. And the benefit of any installed pathway **shrinks as the model gets more capable** (expertise reversal): the same recipe that lifts Llama-70B (+7.6pp) and gpt-4o-mini (+4.5pp) *hurts* gpt-4o (−1.5pp) at n=198.

## Install

```bash
# add this repo as a marketplace, then install the plugin
/plugin marketplace add tplund/friction-theory-ft-pathway-skill
/plugin install ft-pathway@friction-theory
```

Or point Claude Code at it directly for a local try:

```bash
claude --plugin-dir /path/to/friction-theory-ft-pathway-skill
```

Then just describe your task ("I want Llama-3.3-70B to refuse false-premise questions — fine-tune or prompt?") and the skill triggers, or invoke it explicitly with `/ft-pathway:fine-tune-or-prompt`.

## What it does

1. Establishes your target behaviour, base model + size, and whether you have training data.
2. Recommends **fine-tune vs ICL** from the decision tree (defaulting to ICL at 70B+ for verbose pathways; warning about expertise reversal on frontier models).
3. If you have a training JSONL, **runs the checks**:
   - `scan_training_data.py` — offline section-count scan, instant, no API key.
   - `predict_template_compatibility.py` — API-based compatibility score (optional, ~$0.30).
4. Reviews your plan against the five known anti-patterns.
5. Guards against hardcoded thresholds if you're building a friction/confidence pipeline.
6. Gives a concrete recommendation with cost framing.

## What's inside

```
.claude-plugin/
├── plugin.json          plugin manifest
└── marketplace.json     so `/plugin marketplace add <this repo>` works
skills/fine-tune-or-prompt/
├── SKILL.md             the skill (auto-triggers on FT-vs-prompt tasks)
├── reference.md         condensed methodology + data tables (self-contained)
└── scripts/
    ├── scan_training_data.py            offline section-count scanner (no key)
    └── predict_template_compatibility.py  API-based template-compat check
```

## Try the scanner without installing

```bash
python skills/fine-tune-or-prompt/scripts/scan_training_data.py your_training.jsonl
```

A vanilla instruct model answers in ~2 labelled sections. If your training responses average ~4–5, you are in collapse territory at scale — the scanner flags it.

## Scope

Results are from the Llama family (fine-tuning) plus cross-family in-context learning on gpt-4o / gpt-4o-mini, on premise-validation tasks. Don't over-generalise to maths, code, or multimodal without re-checking. This is engineering guidance, not a guarantee — the recommendation is a hypothesis; the section-count scan is the cheap evidence.

## License

[CC BY 4.0](LICENSE). Companion to Paper 4C (Lund 2026, in preparation).
