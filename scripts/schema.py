import sys

from ch import ROOT, script, wait_ready


def main() -> None:
    schema = ROOT / "schema" / "001_tables.sql"
    if not schema.exists():
        sys.exit(f"schema file {schema} is missing")
    wait_ready()
    if script("energosbyt_ch1", schema) != 0:
        sys.exit("schema queries failed")
    print("schema applied on the cluster")


if __name__ == "__main__":
    main()
