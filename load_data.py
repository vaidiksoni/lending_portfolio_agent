import sqlite3
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "lending_portfolio.db"

conn = sqlite3.connect(DB_PATH)

application_df = pd.read_csv(DATA_DIR / "application.csv")
bureau_df = pd.read_csv(DATA_DIR / "bureau.csv")
performance_df = pd.read_csv(DATA_DIR / "loan_performance.csv")

application_df.to_sql(
    "application",
    conn,
    if_exists="replace",
    index=False
)

bureau_df.to_sql(
    "bureau",
    conn,
    if_exists="replace",
    index=False
)

performance_df.to_sql(
    "loan_performance",
    conn,
    if_exists="replace",
    index=False
)

print("Tables loaded successfully")
print(f"Application rows: {len(application_df):,}")
print(f"Bureau rows: {len(bureau_df):,}")
print(f"Loan performance rows: {len(performance_df):,}")
print(f"Database created at: {DB_PATH}")

conn.close()