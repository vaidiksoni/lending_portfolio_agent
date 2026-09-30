import sqlite3
from pathlib import Path

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "lending_portfolio.db"

MODEL_NAME = "Qwen/Qwen2.5-Coder-1.5B-Instruct"


# ---------------------------------------------------------
# Load LLM
# ---------------------------------------------------------

print("Loading model...")

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    torch_dtype="auto",
    device_map="auto"
)

print("Model loaded successfully.\n")
print("Model device:", model.device)


# ---------------------------------------------------------
# Database schema
# ---------------------------------------------------------

SCHEMA = """
TABLE application
-----------------
app_id
customer_id
risk_grade
cibil_score
business_vintage_months
state
industry
loan_type
cibil_source
colender_tag
sanctioned_amount
disbursed_amount
disbursal_date


TABLE bureau
------------
app_id
active_loan_count
active_loan_amount
unsecured_loan_count
unsecured_loan_amount
credit_utilisation
writeoff_flag
max_dpd_3m
max_dpd_6m
max_dpd_9m
max_dpd_12m


TABLE loan_performance
----------------------
app_id
snapshot_date
current_os
dpd
max_dpd
mob


RELATIONSHIPS
-------------
application.app_id = bureau.app_id

application.app_id = loan_performance.app_id
"""


# ---------------------------------------------------------
# Generate SQL
# ---------------------------------------------------------

def generate_sql(question):
    system_prompt = f"""
    You are a SQL expert working for a credit lending company.

    Convert the user's natural-language portfolio question into
    one valid SQLite SELECT query.

    DATABASE SCHEMA:

    {SCHEMA}

    BUSINESS RULES:

    1. current_os means current outstanding balance.

    2. 30+ DPD means dpd >= 30.

    3. Portfolio delinquency percentages must be OUTSTANDING-BALANCE based,
    unless the user explicitly asks for account-based delinquency.

    Formula:

    100.0 *
    SUM(CASE WHEN dpd >= 30 THEN current_os ELSE 0 END)
    /
    NULLIF(SUM(current_os), 0)

    IMPORTANT:
    Always use 100.0, not 100, to avoid integer division in SQLite.

    4. loan_performance contains multiple monthly observations
    for each application.

    5. If the user uses words such as:
       - current
       - currently
       - latest
       - present
       - as of now

    you MUST restrict loan_performance to:

    snapshot_date = (
        SELECT MAX(snapshot_date)
        FROM loan_performance
    )

    6. risk_grade is stored in application.

    7. application and loan_performance must be joined using app_id.

    8. application and bureau must be joined using app_id.

    9. Generate SQLite-compatible syntax only.

    10. Return ONLY SQL.

    11. Do not use markdown code fences.

    12. Generate SELECT queries only.
    Never INSERT, UPDATE, DELETE, DROP, ALTER or modify the database.
    """

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": question
        }
    ]

    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    inputs = tokenizer(
        [text],
        return_tensors="pt"
    ).to(model.device)

    generated_ids = model.generate(
        **inputs,
        max_new_tokens=150,
        do_sample=False
    )

    generated_ids = [
        output_ids[len(input_ids):]
        for input_ids, output_ids
        in zip(inputs.input_ids, generated_ids)
    ]

    sql = tokenizer.batch_decode(
        generated_ids,
        skip_special_tokens=True
    )[0]

    return sql.strip()


# ---------------------------------------------------------
# Execute SQL
# ---------------------------------------------------------

def execute_sql(sql):

    conn = sqlite3.connect(DB_PATH)

    try:
        cursor = conn.cursor()
        cursor.execute(sql)

        columns = [
            description[0]
            for description in cursor.description
        ]

        rows = cursor.fetchall()

        return columns, rows

    finally:
        conn.close()


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

if __name__ == "__main__":

    question = input("Ask a portfolio question: ")

    print("\nGenerating SQL...\n")

    sql = generate_sql(question)

    print("GENERATED SQL")
    print("-" * 70)
    print(sql)

    print("\nQUERY RESULT")
    print("-" * 70)

    try:

        columns, rows = execute_sql(sql)

        print(columns)

        for row in rows:
            print(row)

    except Exception as e:

        print("SQL execution failed:")
        print(e)