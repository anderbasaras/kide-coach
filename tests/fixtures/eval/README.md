# Invented evaluation fixtures

Text-only cases with their expected readings, used by `uv run pytest -m live_api`
(which calls the real Anthropic API; CI never runs it) and by
`uv run kide eval --dir tests/fixtures/eval`. The athlete is male (Rx loads).

Real board photos and screenshots never go here: they live in `DATA_DIR/eval/`
(git-ignored). See `src/kide/evaluation.py` for the folder layout.
