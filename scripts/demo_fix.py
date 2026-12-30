import sys

from ch import query


def main() -> None:
    if query("energosbyt_ch1", "ALTER TABLE energosbyt.fact_payments ON CLUSTER energosbyt DELETE WHERE realty_id = 999999") != 0:
        sys.exit("demo fix delete failed")
    print("orphan payments of realty_id=999999 removed")


if __name__ == "__main__":
    main()
