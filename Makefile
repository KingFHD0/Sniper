.PHONY: install run multi ui backtest train train-attention ingest test lint fmt docker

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

train:
	python -m scripts.train_scorer

train-attention:
	python -m scripts.train_attention

ingest:
	python -m scripts.ingest_history binance 1h 30

test:
	pytest -q

lint:
	ruff check aether tests scripts

fmt:
	ruff format aether tests scripts

docker:
	docker compose -f deploy/docker-compose.yml up --build
