.PHONY: install build lint format test up down logs

install:
	uv sync
	npm ci

build:
	npm run build

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run python manage.py check

format:
	uv run ruff format .
	uv run ruff check . --fix

test:
	uv run pytest

up:             ## needs the core stack running (sadra-ako: make up)
	docker compose -f compose.yaml -f compose.dev.yaml up -d --build

down:
	docker compose -f compose.yaml -f compose.dev.yaml down

logs:
	docker compose logs -f admin
