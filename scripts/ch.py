import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPOSE = ["docker", "compose", "--env-file", ".env.local"]
NODES = tuple(f"energosbyt_ch{i}" for i in range(1, 7))
READER_NODES = {1: "energosbyt_ch1", 2: "energosbyt_ch3", 3: "energosbyt_ch5"}
CLIENT = 'clickhouse-client --distributed_ddl_task_timeout=600 --user "$CLICKHOUSE_USER" --password "$CLICKHOUSE_PASSWORD"'


def exec_node(node: str, command: str, stdin=None) -> int:
    result = subprocess.run(COMPOSE + ["exec", "-T", node, "sh", "-c", command], stdin=stdin, cwd=ROOT)
    return result.returncode


def query(node: str, sql: str) -> int:
    return exec_node(node, f'{CLIENT} --query "{sql}"')


def script(node: str, path: Path) -> int:
    with path.open("rb") as handle:
        return exec_node(node, f"{CLIENT} --multiquery", stdin=handle)


def multiquery(node: str, text: str) -> int:
    result = subprocess.run(
        COMPOSE + ["exec", "-T", node, "sh", "-c", f"{CLIENT} --multiquery"],
        input=text.encode(),
        cwd=ROOT,
    )
    return result.returncode


def wait_ready(timeout_sec: int = 600) -> None:
    deadline = time.monotonic() + timeout_sec
    for node in NODES:
        while query(node, "SELECT 1") != 0:
            if time.monotonic() > deadline:
                sys.exit(f"node {node} did not become ready")
            time.sleep(3)
        while query(node, "SELECT count() FROM system.zookeeper WHERE path = '/'") != 0:
            if time.monotonic() > deadline:
                sys.exit(f"node {node} did not connect to keeper")
            time.sleep(3)
