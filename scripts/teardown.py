import sys

from ch import READER_NODES, exec_node, multiquery, wait_ready

TABLES = (
    "dim_realty",
    "dim_gauges",
    "dim_tariffs",
    "dim_users",
    "fact_gauge_bindings",
    "fact_meter_readings",
    "fact_invoice",
    "fact_payments",
)


def drop_kafka_schema() -> None:
    for shard, node in READER_NODES.items():
        drops = "\n".join(
            f"DROP TABLE IF EXISTS energosbyt.{name};"
            for name in (
                f"mv_kafka_to_meter_readings_shard{shard}",
                f"mv_kafka_to_payments_shard{shard}",
                f"kafka_gauge_readings_shard{shard}",
                f"kafka_payments_shard{shard}",
            )
        )
        if multiquery(node, drops) != 0:
            sys.exit(f"dropping kafka schema of shard {shard} failed")


def drop_cluster_schema() -> None:
    drops = "\n".join(
        [f"DROP TABLE IF EXISTS energosbyt.{table}_dist ON CLUSTER energosbyt;" for table in TABLES]
        + [f"DROP TABLE IF EXISTS energosbyt.{table} ON CLUSTER energosbyt;" for table in TABLES]
        + ["DROP DATABASE IF EXISTS energosbyt ON CLUSTER energosbyt;"]
    )
    if multiquery("energosbyt_ch1", drops) != 0:
        sys.exit("dropping cluster tables failed")


def clean_keeper() -> None:
    command = "clickhouse keeper-client --host energosbyt_keeper1 --port 9181 -q 'rmr /clickhouse/task_queue'"
    if exec_node("energosbyt_ch1", command) != 0:
        sys.exit("keeper cleanup failed")
    print("keeper ddl queue removed")


def clean_kafka() -> None:
    for shard in (1, 2, 3):
        for stream in ("gauges", "payments"):
            topic = f"{stream}_shard{shard}"
            group = f"clickhouse_{stream}_shard{shard}"
            if exec_node("energosbyt_kafka", f"kafka-topics --bootstrap-server localhost:9092 --delete --topic {topic}") != 0:
                sys.exit(f"deleting topic {topic} failed")
            if exec_node("energosbyt_kafka", f"kafka-consumer-groups --bootstrap-server localhost:9092 --delete --group {group}") != 0:
                sys.exit(f"deleting group {group} failed")
    print("kafka topics and consumer groups removed")


def main() -> None:
    wait_ready()
    drop_kafka_schema()
    drop_cluster_schema()
    clean_keeper()
    clean_kafka()
    print("cluster returned to the initial state")


if __name__ == "__main__":
    main()
