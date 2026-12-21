.PHONY: up down logs api-dev api-test widget-dev admin-dev

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

api-dev:
	cd apps/api && uv run uvicorn concierge_api.main:app --reload --host 0.0.0.0 --port 8000

api-test:
	cd apps/api && uv run pytest

widget-dev:
	pnpm --filter @concierge/widget dev

admin-dev:
	pnpm --filter @concierge/admin dev
