#!/bin/sh
# Starts the server with a stand-in for the model, runs the browser tests, and stops both.
data=$(mktemp -d)
uv run --project .. python fake_ollama.py &
model=$!
cd ..
OLLAMA_URL=http://127.0.0.1:11499 COPILOT_DATA="$data" COPILOT_RELEASE=e2e \
  uv run uvicorn copilot.api:create_app --factory --port 8052 --log-level warning &
server=$!
trap 'kill $server $model; rm -rf "$data"' EXIT
for _ in $(seq 60); do curl -sf http://127.0.0.1:8052/api/insights > /dev/null && break; sleep 1; done
cd e2e && npx playwright test "$@"
