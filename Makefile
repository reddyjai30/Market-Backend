.PHONY: install run run-worker test lint compose-up compose-down load-smoke

install:
	pip install -r requirements.lock
	pip install -e .[dev]

run:
	uvicorn app.main:app --reload --port 8000

run-worker:
	python -m app.workers.redis_worker

test:
	pytest -q

lint:
	ruff check .

compose-up:
	docker compose up --build -d

compose-down:
	docker compose down

load-smoke:
	python scripts/load_smoke.py
