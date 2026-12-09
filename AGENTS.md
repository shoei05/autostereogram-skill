# AGENTS.md

When asked to generate or verify a single-image autostereogram (SIRDS / Magic Eye / 単眼立体視, parallel-view or cross-eye), read `SKILL.md` first and follow its workflow and design rules.

- Generator script: `scripts/generate_stereogram.py`
- Independent decoder & verifier: `scripts/verify_stereogram.py`
- Always deliver and inspect the 3-image set: final stereogram PNG, answer artwork (or depth map), and independently decoded depth map.
