.PHONY: setup run test lint seed demo check live loadtest a11y e2e docker

setup:            ## create the virtualenv and install everything
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

run:              ## start the development server
	python manage.py migrate && python manage.py runserver

seed:             ## reference data (categories, departments, history) and the search index
	python manage.py load_seed_data

demo:             ## demo accounts and a set of synthetic complaints that show every behaviour (PASSWORD=...)
	python manage.py create_demo_users --password "$(PASSWORD)" && python manage.py create_demo_cases

test:             ## the automated tests (SQLite in memory)
	python -m pytest

lint:
	ruff check .

check:            ## everything CI runs
	ruff check . && python manage.py check && python manage.py makemigrations --check --dry-run && python -m pytest

live:             ## check your Gemini / Langfuse / database / Cloudinary keys (reads .env)
	python scripts/verify_live.py

loadtest:         ## needs a running server, see the script header
	python scripts/loadtest.py --base http://127.0.0.1:8000

a11y:             ## axe-core accessibility scan; needs `npm install axe-core`, a running server with demo data (PASSWORD=...)
	python scripts/a11y.py --axe node_modules/axe-core/axe.min.js --password "$(PASSWORD)"

e2e:              ## real-browser walk through both experiences; needs a running demo-mode server (PASSWORD=...)
	python scripts/e2e.py --password "$(PASSWORD)"

docker:
	docker compose up --build
