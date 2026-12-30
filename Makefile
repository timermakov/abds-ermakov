.DEFAULT_GOAL = run

COMPOSE = docker compose --env-file .env.local
PYTHON = python3
VOLUME_DIRS = $(addprefix volume/,energosbyt_keeper1 energosbyt_keeper2 energosbyt_keeper3 energosbyt_ch1 energosbyt_ch2 energosbyt_ch3 energosbyt_ch4 energosbyt_ch5 energosbyt_ch6 energosbyt_kafka prometheus grafana airflow airflow-db)

.PHONY: run rund services stop clean gen load setup teardown schema kafka-schema streamer-start streamer-stop volumes airflow-wait

volumes:
	mkdir -p $(VOLUME_DIRS)
	chmod 777 volume $(VOLUME_DIRS)
	chmod 666 configs/airflow/passwords.json

run: volumes
	$(COMPOSE) up -d --build

rund: volumes
	$(COMPOSE) up --build

airflow-wait:
	$(PYTHON) -m scripts.airflow_wait

demo-orphan:
	$(PYTHON) scripts/demo_orphan.py

demo-fix:
	$(PYTHON) scripts/demo_fix.py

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
