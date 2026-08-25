.PHONY: install dev dev-backend dev-frontend test test-backend test-frontend build eval lint smoke capture

PYTHON := $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)
export PYTHONPATH := backend

install:
	$(PYTHON) -m pip install -r backend/requirements.txt
	cd frontend && npm install
	cd frontend && npx playwright install --with-deps chromium || npx playwright install chromium

dev:
	@$(MAKE) -j2 dev-backend dev-frontend

dev-backend:
	cd backend && PYTHONPATH=. $(PYTHON) -m uvicorn main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

test: test-backend test-frontend

test-backend:
	cd backend && PYTHONPATH=. $(PYTHON) -m pytest -q

test-frontend:
	cd frontend && npm run build

build: test-frontend

eval:
	FIXTURE_MODE=1 $(PYTHON) scripts/run_eval.py --write docs/eval.md

lint:
	cd frontend && npx tsc --noEmit

smoke:
	cd frontend && npx playwright test

capture:
	cd frontend && npx playwright test e2e/capture.spec.ts
