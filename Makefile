.PHONY: up down logs reset test test-integration lint samples notebook

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f backend ai

# Deletes the local database and stored invoice files.
reset:
	docker compose down -v

# Each package runs separately: their tests/ folders share a module name.
test:
	pytest shared/tests -q
	pytest services/ai/tests -q
	pytest services/backend/tests/unit -q

test-integration:
	pytest services/backend/tests/integration -q

lint:
	ruff check shared services

samples:
	python scripts/make_sample_invoices.py

notebook:
	jupyter lab notebooks/werp_testing.ipynb
