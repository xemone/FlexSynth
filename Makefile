# Developer tasks. The owner never needs these: the built viewport is committed in flexsynth/web/dist.

.PHONY: frontend check test

frontend:
	cd frontend && npm ci && npm run build

check:
	ruff check . && ruff format --check . && mypy

test:
	pytest
