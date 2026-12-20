import csv
import json
import os
import random
import signal
from datetime import datetime, timedelta

from kafka import KafkaProducer

from gen.config import DatasetConfig, load_env_file
from gen.entities import replaced_realties
from gen.readings import DATETIME_LAYOUT, points, replacements


def shard_of(realty_id: int) -> int:
    return (realty_id - 1) % 3 + 1


def reading_message(point) -> dict:
    return {
        "realty_id": point.realty_id,
        "user_id": point.user_id,
        "tariff_id": point.tariff_id,
        "gauge_id": point.gauge_id,
        "reading_date": point.reading_date.isoformat(),
        "day_kw": point.day_kw,
        "night_kw": point.night_kw,
        "created_at": point.created_at.strftime(DATETIME_LAYOUT),
    }


def payment_messages(config) -> list[dict]:
    rng = random.Random(config.seed + 1)
    full_ratio = float(os.environ["STREAMER_PAYMENT_FULL_RATIO"])
    partial_ratio = float(os.environ["STREAMER_PAYMENT_PARTIAL_RATIO"])
    messages = []
    with open("data/fact_invoice.csv", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            created = datetime.strptime(row["created_at"], DATETIME_LAYOUT)
            price = int(row["price"])
            roll = rng.random()
            if roll < full_ratio:
                parts = [(price, 5)]
            elif roll < full_ratio + partial_ratio:
                first = price * 3 // 5
                parts = [(first, 3), (price - first, 8)]
            else:
                continue
            for amount, offset_days in parts:
                messages.append({
                    "realty_id": int(row["realty_id"]),
                    "user_id": int(row["user_id"]),
                    "price": amount,
                    "invoice_deadline": row["deadline"],
                    "created_at": (created + timedelta(days=offset_days)).strftime(DATETIME_LAYOUT),
                })
    messages.sort(key=lambda message: message["created_at"])
    return messages


class Streamer:
    def __init__(self) -> None:
        self.producer = KafkaProducer(
            bootstrap_servers=f"{os.environ['KAFKA_HOST']}:{os.environ['KAFKA_PORT']}",
            value_serializer=lambda value: json.dumps(value).encode(),
            linger_ms=int(os.environ["STREAMER_LINGER_MS"]),
            acks=1,
        )
        self.batch = int(os.environ["STREAMER_BATCH_SIZE"])
        self.stopping = False
        self.sent = 0

    def send(self, stream: str, message: dict) -> None:
        topic = f"{stream}_shard{shard_of(message['realty_id'])}"
        self.producer.send(topic, message)
        self.sent += 1
        if self.sent >= self.batch:
            self.producer.flush()
            self.sent = 0

    def stop(self, *_args) -> None:
        self.stopping = True

    def close(self) -> None:
        self.producer.flush()
        self.producer.close()


def main() -> None:
    load_env_file()
    config = DatasetConfig.from_env()
    streamer = Streamer()
    signal.signal(signal.SIGTERM, streamer.stop)
    signal.signal(signal.SIGINT, streamer.stop)

    rng = random.Random(config.seed)
    replacements_map = replacements(config, replaced_realties(config))
    payments = iter(payment_messages(config))
    payments_left = True

    for point in points(config, rng, replacements_map):
        if streamer.stopping:
            break
        streamer.send("gauges", reading_message(point))
        if payments_left and streamer.sent % 1000 == 0:
            for _ in range(30):
                try:
                    payment = next(payments)
                except StopIteration:
                    payments_left = False
                    break
                streamer.send("payments", payment)

    while payments_left and not streamer.stopping:
        try:
            payment = next(payments)
        except StopIteration:
            break
        streamer.send("payments", payment)

    streamer.close()
    print("stream finished", flush=True)


if __name__ == "__main__":
    main()
