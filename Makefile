.PHONY: setup data features train evaluate backtest serve migrate backup test lint frontend-test frontend-build

PYTHON ?= python3

setup:
	$(PYTHON) -m pip install -e ".[dev]"

data:
	$(PYTHON) -m farmprice.pipelines.daily --stage data

features:
	$(PYTHON) -m farmprice.pipelines.daily --stage features

train:
	$(PYTHON) -m farmprice.pipelines.train

evaluate:
	$(PYTHON) -m farmprice.evaluate.walk_forward

backtest:
	$(PYTHON) -m farmprice.evaluate.backtest

migrate:
	alembic upgrade head

backup:
	$(PYTHON) -m farmprice.serve.backup

serve:
	uvicorn farmprice.serve.api:app --host 0.0.0.0 --port 8000 --reload

frontend-test:
	cd frontend && npm run typecheck && npm run test

frontend-build:
	cd frontend && npm run build

test:
	pytest -q

lint:
	ruff check .
