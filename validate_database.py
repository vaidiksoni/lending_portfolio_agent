import sqlite3
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "lending_portfolio.db"

conn = sqlite3.connect(DB_PATH)

queries = {
    "total_disbursed": """
        SELECT
            ROUND(SUM(disbursed_amount), 2) AS total_disbursed
        FROM application;
    """,

    "latest_aum": """
        WITH latest_snapshot AS (
            SELECT MAX(snapshot_date) AS max_date
            FROM loan_performance
        )
        SELECT
            lp.snapshot_date,
            ROUND(SUM(lp.current_os), 2) AS current_aum
        FROM loan_performance lp
        JOIN latest_snapshot ls
            ON lp.snapshot_date = ls.max_date
        GROUP BY lp.snapshot_date;
    """,

    "dpd30_rate_latest": """
        WITH latest_snapshot AS (
            SELECT MAX(snapshot_date) AS max_date
            FROM loan_performance
        )
        SELECT
            ROUND(
                100.0 * SUM(
                    CASE WHEN lp.dpd >= 30 THEN lp.current_os ELSE 0 END
                ) / NULLIF(SUM(lp.current_os), 0),
                2
            ) AS dpd30_os_pct
        FROM loan_performance lp
        JOIN latest_snapshot ls
            ON lp.snapshot_date = ls.max_date;
    """,

    "risk_grade_performance": """
        WITH latest_snapshot AS (
            SELECT MAX(snapshot_date) AS max_date
            FROM loan_performance
        )
        SELECT
            a.risk_grade,
            COUNT(DISTINCT a.app_id) AS loan_count,
            ROUND(SUM(lp.current_os), 2) AS current_os,
            ROUND(
                100.0 * SUM(
                    CASE WHEN lp.dpd >= 30 THEN lp.current_os ELSE 0 END
                ) / NULLIF(SUM(lp.current_os), 0),
                2
            ) AS dpd30_os_pct
        FROM application a
        JOIN loan_performance lp
            ON a.app_id = lp.app_id
        JOIN latest_snapshot ls
            ON lp.snapshot_date = ls.max_date
        GROUP BY a.risk_grade
        ORDER BY a.risk_grade;
    """,

    "mob_performance": """
        SELECT
            lp.mob,
            COUNT(DISTINCT lp.app_id) AS loan_count,
            ROUND(SUM(lp.current_os), 2) AS current_os,
            ROUND(
                100.0 * SUM(
                    CASE WHEN lp.dpd >= 30 THEN lp.current_os ELSE 0 END
                ) / NULLIF(SUM(lp.current_os), 0),
                2
            ) AS dpd30_os_pct
        FROM loan_performance lp
        GROUP BY lp.mob
        ORDER BY lp.mob;
    """,

    "industry_performance": """
        WITH latest_snapshot AS (
            SELECT MAX(snapshot_date) AS max_date
            FROM loan_performance
        )
        SELECT
            a.industry,
            COUNT(DISTINCT a.app_id) AS loan_count,
            ROUND(SUM(lp.current_os), 2) AS current_os,
            ROUND(
                100.0 * SUM(
                    CASE WHEN lp.dpd >= 30 THEN lp.current_os ELSE 0 END
                ) / NULLIF(SUM(lp.current_os), 0),
                2
            ) AS dpd30_os_pct
        FROM application a
        JOIN loan_performance lp
            ON a.app_id = lp.app_id
        JOIN latest_snapshot ls
            ON lp.snapshot_date = ls.max_date
        GROUP BY a.industry
        ORDER BY dpd30_os_pct DESC;
    """,

    "vintage_performance": """
        SELECT
            substr(a.disbursal_date, 1, 7) AS disbursal_month,
            COUNT(DISTINCT a.app_id) AS loan_count,
            ROUND(SUM(lp.current_os), 2) AS current_os,
            ROUND(
                100.0 * SUM(
                    CASE WHEN lp.dpd >= 30 THEN lp.current_os ELSE 0 END
                ) / NULLIF(SUM(lp.current_os), 0),
                2
            ) AS dpd30_os_pct
        FROM application a
        JOIN loan_performance lp
            ON a.app_id = lp.app_id
        WHERE lp.mob = 6
        GROUP BY substr(a.disbursal_date, 1, 7)
        ORDER BY disbursal_month;
    """
}


for name, query in queries.items():
    print("\n" + "=" * 80)
    print(name.upper())
    print("=" * 80)

    df = pd.read_sql_query(query, conn)
    print(df.to_string(index=False))


conn.close()