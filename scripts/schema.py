import sys

from ch import ROOT, script, wait_ready


def main() -> None:
    schema = ROOT / "schema" / "001_tables.sql"
    if not schema.exists():
        sys.exit(f"schema file {schema} is missing")
    wait_ready()
    for attempt in range(5):
        if script("energosbyt_ch1", schema) == 0:
            print("schema applied on the cluster")
            return
        print(f"schema attempt {attempt + 1} failed, retrying")
        wait_ready()
    sys.exit("schema queries failed")


if __name__ == "__main__":
    main()
