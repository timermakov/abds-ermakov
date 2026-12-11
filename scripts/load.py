import sys

from ch import CLIENT, ROOT, exec_node

TABLES = (
    "dim_realty",
    "dim_gauges",
    "dim_tariffs",
    "dim_users",
    "fact_gauge_bindings",
    "fact_invoice",
)


def main() -> None:
    for table in TABLES:
        file = ROOT / "data" / f"{table}.csv"
        if not file.exists():
            sys.exit(f"{file} is missing: run make gen first")
        insert = f"INSERT INTO energosbyt.{table}_dist SETTINGS insert_distributed_sync = 1 FORMAT CSVWithNames"
        print(f"loading {table}")
        with file.open("rb") as handle:
            if exec_node("energosbyt_ch1", f'{CLIENT} --query "{insert}"', stdin=handle) != 0:
                sys.exit(f"loading {table} failed")
    print("datasets loaded through the distributed tables")


if __name__ == "__main__":
    main()
