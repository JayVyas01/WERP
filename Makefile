.PHONY: up down dev test test-integration test-ai lint

up:
	docker compose up -d

down:
	docker compose down

dev: up
	@echo "Start AI service:     cd services/ai && uvicorn src.ai_service.main:app --reload --port 8001"
	@echo "Start backend:        cd services/backend && uvicorn src.backend.main:app --reload --port 8000"

test:
	pytest shared/tests services/ai/tests/unit services/backend/tests/unit

test-integration:
	pytest shared/tests services/ai/tests services/backend/tests/unit services/backend/tests/integration

test-ai:
	pytest --run-ai services/backend/tests/ai services/ai/tests/ai

lint:
	ruff check shared services
