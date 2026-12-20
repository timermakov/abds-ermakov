import sys

from ch import ROOT, READER_NODES, multiquery, wait_ready


def main() -> None:
    wait_ready()
    template = (ROOT / "schema" / "002_kafka.sql").read_text(encoding="utf-8")
    for shard, node in READER_NODES.items():
        if multiquery(node, template.replace("{shard}", str(shard))) != 0:
            sys.exit(f"kafka schema of shard {shard} failed")
        print(f"kafka schema of shard {shard} applied on {node}")


if __name__ == "__main__":
    main()
