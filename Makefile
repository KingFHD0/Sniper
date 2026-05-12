.PHONY: install run multi ui backtest test lint fmt docker

install:
	pip install -r requirements.txt

run:
	python -m scripts.run_live

multi:
	python -m scripts.run_multi_market

ui:
	streamlit run aether/ui/app.py

backtest:
	python -m scripts.run_backtest

test:
	pytest -q

lint:
	ruff check aether tests scripts

fmt:
	ruff format aether tests scripts

docker:
	docker compose -f deploy/docker-compose.yml up --build
