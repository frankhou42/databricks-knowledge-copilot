.PHONY: demo test lint e2e compare web clean
export UV_FROZEN = 1
OUT ?= results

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

compare:  ## both searches on the held-out questions; needs Ollama
	uv run python scripts/evaluate.py --out $(OUT)

clean:
	rm -rf out web/dist
