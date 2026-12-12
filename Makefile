.PHONY: install dev-web dev-api migrate migration test build lint check

install:
	cd frontend && pnpm install
	cd backend && uv sync

dev-web:
	cd frontend && pnpm dev

dev-api:
	cd backend && uv run uvicorn app.main:app --reload

migrate:
	cd backend && uv run alembic upgrade head

migration:
	cd backend && uv run alembic revision --autogenerate -m "$(name)"

test:
	cd backend && uv run pytest -q

build:
	cd frontend && pnpm build

lint:
	cd backend && uv run ruff check .



check: lint test build
