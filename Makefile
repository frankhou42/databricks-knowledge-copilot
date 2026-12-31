.PHONY: demo test lint e2e compare-local web clean table deploy-branch
export UV_FROZEN = 1
OUT ?= out/local

demo: web  ## http://127.0.0.1:8050; needs Ollama with gemma3:4b and nomic-embed-text
	uv run uvicorn copilot.api:create_app --factory --port 8050 --no-access-log

test:  ## all Python tests; no model needed
	uv run pytest -q

lint:
	uv run ruff check . && uv run ruff format --check .

web:
	cd web && npm ci --no-audit --no-fund && npm run build

e2e: web  ## browser tests with a stand-in for the model
	cd e2e && npm ci --no-audit --no-fund && sh run.sh

compare-local:  ## the original comparison with local models; needs Ollama
	uv run python scripts/evaluate.py --out $(OUT)

clean:
	rm -rf out web/dist

table:  ## builds results/table.md again from the raw answers
	for f in results results/own_words; do uv run python scripts/table.py --out $$f || exit 1; done

deploy-branch: web  ## puts the built page next to the code on the branch "deploy", for the app
	git diff --quiet HEAD && git switch -C deploy && git add -f web/dist && git commit -qm "The built page, for the app" && git switch -
