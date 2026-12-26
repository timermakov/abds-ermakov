from datetime import datetime
from zoneinfo import ZoneInfo

import clickhouse_connect
from airflow.exceptions import AirflowException
from airflow.sdk import dag, get_current_context, task
from airflow.sdk.bases.hook import BaseHook

INVOICE_MONTH = "toStartOfMonth(dateSub(deadline, INTERVAL 1 MONTH))"
PAYMENT_MONTH = "toStartOfMonth(dateSub(invoice_deadline, INTERVAL 1 MONTH))"


def client():
    conn = BaseHook.get_connection("energosbyt_ch")
    return clickhouse_connect.get_client(
        host=conn.host,
        port=conn.port,
        username=conn.login,
        password=conn.password or "",
        database=conn.schema,
        settings={"distributed_ddl_task_timeout": 600},
    )


def billing_month() -> str:
    context = get_current_context()
    return context["data_interval_start"].format("YYYY-MM-01")


def partition_id(month: str) -> str:
    return month[:4] + month[5:7]


@dag(
    dag_id="energosbyt_billing",
    schedule="0 3 11 * *",
    start_date=datetime(2023, 11, 1, tzinfo=ZoneInfo("Europe/Moscow")),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": 15},
    is_paused_upon_creation=False,
)
def energosbyt_billing():
    @task
    def refresh_billing_month() -> None:
        month = billing_month()
        ch = client()
        ch.command(
            f"ALTER TABLE energosbyt.mart_billing ON CLUSTER energosbyt DROP PARTITION '{partition_id(month)}'"
        )
        ch.command(
            f"""
            INSERT INTO energosbyt.mart_billing_dist (billing_month, realty_id, address, charged, paid, debt)
            SELECT
                toStartOfMonth(dateSub(i.deadline, INTERVAL 1 MONTH)) AS billing_month,
                i.realty_id,
                any(r.address) AS address,
                sum(i.price) AS charged,
                sum(pay.paid) AS paid,
                toInt64(sum(i.price)) - toInt64(sum(pay.paid)) AS debt
            FROM energosbyt.fact_invoice_dist AS i
            GLOBAL LEFT JOIN (
                SELECT realty_id, invoice_deadline, sum(price) AS paid
                FROM energosbyt.fact_payments_dist
                GROUP BY realty_id, invoice_deadline
            ) AS pay ON pay.realty_id = i.realty_id AND pay.invoice_deadline = i.deadline
            GLOBAL INNER JOIN energosbyt.dim_realty_dist AS r ON r.id = i.realty_id
            WHERE {INVOICE_MONTH} = '{month}'
            GROUP BY i.realty_id, i.deadline
            """
        )

    @task
    def validate_billing() -> dict:
        month = billing_month()
        ch = client()
        mart = ch.query(
            f"SELECT count(), sum(charged) FROM energosbyt.mart_billing_dist WHERE billing_month = '{month}'"
        ).first_row
        fact = ch.query(
            f"SELECT count(), sum(price) FROM energosbyt.fact_invoice_dist WHERE {INVOICE_MONTH} = '{month}'"
        ).first_row
        if mart[0] != fact[0] or mart[1] != fact[1]:
            raise AirflowException(f"billing mart of {month} disagrees with the fact: mart {mart} vs invoices {fact}")
        orphans = ch.query(
            f"""
            SELECT count() FROM energosbyt.fact_payments_dist AS p
            GLOBAL LEFT ANTI JOIN energosbyt.fact_invoice_dist AS i
                ON i.realty_id = p.realty_id AND i.deadline = p.invoice_deadline
            WHERE {PAYMENT_MONTH} = '{month}'
            """
        ).first_row[0]
        return {"month": month, "orphans": orphans, "charged": fact[1]}

    @task.branch
    def pick_path(validation: dict) -> str:
        return "quarantine" if validation["orphans"] > 0 else "publish"

    @task
    def quarantine(validation: dict) -> dict:
        month = billing_month()
        ch = client()
        ch.command(
            f"""
            INSERT INTO energosbyt.bad_payments_dist (realty_id, user_id, price, invoice_deadline, created_at, quarantined_at)
            SELECT p.realty_id, p.user_id, p.price, p.invoice_deadline, p.created_at, now()
            FROM energosbyt.fact_payments_dist AS p
            GLOBAL LEFT ANTI JOIN energosbyt.fact_invoice_dist AS i
                ON i.realty_id = p.realty_id AND i.deadline = p.invoice_deadline
            GLOBAL LEFT ANTI JOIN energosbyt.bad_payments_dist AS b
                ON b.realty_id = p.realty_id AND b.invoice_deadline = p.invoice_deadline AND b.created_at = p.created_at
            WHERE toStartOfMonth(dateSub(p.invoice_deadline, INTERVAL 1 MONTH)) = '{month}'
            """
        )
        return validation

    @task
    def publish(validation: dict) -> None:
        print(f"billing mart of {validation['month']} published: charged={validation['charged']}")

    @task(trigger_rule="none_failed_min_one_success")
    def summary(validation: dict) -> None:
        print(
            f"summary of {validation['month']}: charged={validation['charged']}, "
            f"orphans={validation['orphans']}"
        )

    refreshed = refresh_billing_month()
    validated = validate_billing()
    branch = pick_path(validated)
    refreshed >> validated >> branch
    branch >> [quarantine(validated), publish(validated)] >> summary(validated)


energosbyt_billing()
