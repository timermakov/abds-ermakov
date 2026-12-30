import sys

from ch import query


def main() -> None:
    insert = (
        "INSERT INTO energosbyt.fact_payments_dist (realty_id, user_id, price, invoice_deadline, created_at) "
        "VALUES (999999, 1, 77777, '2023-12-10', now())"
    )
    if query("energosbyt_ch1", insert) != 0:
        sys.exit("demo orphan insert failed")
    print("orphan payment for november planted: realty_id=999999, price=77777")


if __name__ == "__main__":
    main()
