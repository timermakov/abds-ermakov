.DEFAULT_GOAL = run

COMPOSE = docker compose --env-file .env.local
PYTHON = python3

.PHONY: run rund services stop clean gen load setup teardown schema kafka-schema streamer-start streamer-stop

run:
	$(COMPOSE) up -d --build

rund:
	$(COMPOSE) up --build

services:
	$(COMPOSE) ps

stop:
	$(COMPOSE) down

clean:
	$(COMPOSE) down -v

gen:
	$(PYTHON) -m gen.main

load:
	$(PYTHON) scripts/load.py

schema:
	$(PYTHON) scripts/schema.py

kafka-schema:
	$(PYTHON) scripts/kafka_schema.py

setup: schema kafka-schema gen load

streamer-start:
	bash scripts/streamer.sh start

streamer-stop:
	bash scripts/streamer.sh stop

teardown:
	$(PYTHON) scripts/teardown.py
