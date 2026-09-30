import sqlite3
from pathlib import Path

import os
from anthropic import Anthropic

# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "lending_portfolio.db"

MAX_RETRIES = 3


# ---------------------------------------------------------
# Load model
# ---------------------------------------------------------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

if not ANTHROPIC_API_KEY:
    raise RuntimeError(
        "ANTHROPIC_API_KEY environment variable is not set."
    )

client = Anthropic(
    api_key=ANTHROPIC_API_KEY
)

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
# Shared business rules
# ---------------------------------------------------------

BUSINESS_RULES = """
BUSINESS RULES:

1. current_os means current outstanding balance.

2. 30+ DPD means:
   dpd >= 30

3. Portfolio delinquency percentage should be outstanding-balance based,
unless the user explicitly asks for account-based delinquency.

Use:

100.0 *
SUM(CASE WHEN dpd >= 30 THEN current_os ELSE 0 END)
/
NULLIF(SUM(current_os), 0)

4. Always use 100.0 rather than 100 for percentages in SQLite.

5. loan_performance contains multiple monthly observations
for each application.

6. If the question refers to:
   current
   currently
   latest
   present
   as of now

then restrict loan_performance to:

snapshot_date = (
    SELECT MAX(snapshot_date)
    FROM loan_performance
)

7. risk_grade is stored in application.

8. Join application and loan_performance using:
   application.app_id = loan_performance.app_id

9. Join bureau only when bureau attributes are actually required.

10. Generate SQLite-compatible SQL.

11. Generate SELECT queries only.

12. Never modify the database.

13. Return only SQL.
Do not return markdown fences or explanation.

MOB ANALYSIS:

If the user asks for performance "by MOB", "across MOB",
"MOB trend", "MOB curve", or similar seasoning analysis,
use all relevant loan_performance observations grouped by mob.

Do NOT restrict to the latest snapshot_date unless the user
explicitly asks for something like:

"current portfolio by MOB"
"latest snapshot by MOB"
"as of today by MOB"

Examples:

"Show 30+ DPD by MOB"
→ GROUP BY mob across loan_performance history.

"Show current portfolio 30+ DPD by MOB"
→ latest snapshot_date + GROUP BY mob.
"""


# ---------------------------------------------------------
# LLM helper
# ---------------------------------------------------------
def call_llm(messages, max_new_tokens=300):

    system_message = ""
    user_messages = []

    for message in messages:
        if message["role"] == "system":
            system_message = message["content"]
        else:
            user_messages.append(
                {
                    "role": message["role"],
                    "content": message["content"]
                }
            )

    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=max_new_tokens,
        temperature=0,
        system=system_message,
        messages=user_messages
    )

    return response.content[0].text.strip()


# ---------------------------------------------------------
# Clean SQL
# ---------------------------------------------------------

def clean_sql(sql):

    sql = sql.strip()

    if sql.startswith("```sql"):
        sql = sql[6:]

    elif sql.startswith("```"):
        sql = sql[3:]

    if sql.endswith("```"):
        sql = sql[:-3]

    return sql.strip()


# ---------------------------------------------------------
# Generate initial SQL
# ---------------------------------------------------------

def generate_sql(question):

    system_prompt = f"""
You are a SQL expert working for a credit lending company.

Convert the user's question into one valid SQLite SELECT query.

DATABASE SCHEMA:

{SCHEMA}

{BUSINESS_RULES}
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

    sql = call_llm(messages)

    return clean_sql(sql)


# ---------------------------------------------------------
# SQL safety validation
# ---------------------------------------------------------

def validate_sql_safety(sql):

    normalized = sql.strip().lower()

    forbidden_keywords = [
        "insert ",
        "update ",
        "delete ",
        "drop ",
        "alter ",
        "truncate ",
        "replace ",
        "create ",
        "attach ",
        "detach ",
        "pragma "
    ]

    for keyword in forbidden_keywords:
        if keyword in normalized:
            raise ValueError(
                f"Unsafe SQL detected: '{keyword.strip()}' is not allowed."
            )

    if not (
        normalized.startswith("select")
        or normalized.startswith("with")
    ):
        raise ValueError(
            "Only SELECT or WITH...SELECT queries are allowed."
        )

    return True


# ---------------------------------------------------------
# Execute SQL
# ---------------------------------------------------------

def execute_sql(sql):

    validate_sql_safety(sql)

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
# Repair failed SQL
# ---------------------------------------------------------

def repair_sql(question, failed_sql, error_message):

    system_prompt = f"""
You are a SQL debugging expert working for a credit lending company.

A previously generated SQLite SELECT query failed.

Correct the query using:

1. The original user question.
2. The database schema.
3. The failed SQL.
4. The SQLite error message.

DATABASE SCHEMA:

{SCHEMA}

{BUSINESS_RULES}

Important repair rules:

- Fix incorrect aliases.
- Remove unnecessary JOINs.
- Use only tables required for the question.
- Ensure every selected column belongs to a valid table alias.
- Preserve the user's original business intent.
- Follow all BUSINESS_RULES exactly.
- If the question refers to current/latest portfolio performance,
  include the latest snapshot_date condition unless another business
  rule explicitly defines different handling.
- Return only the corrected SQL.
"""

    user_prompt = f"""
ORIGINAL QUESTION:

{question}


FAILED SQL:

{failed_sql}


SQLITE ERROR:

{error_message}


Return the corrected SQLite query.
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": user_prompt
        }
    ]

    repaired_sql = call_llm(messages)

    return clean_sql(repaired_sql)


# ---------------------------------------------------------
# Run agent
# ---------------------------------------------------------

def run_sql_agent(question):

    sql = generate_sql(question)

    for attempt in range(1, MAX_RETRIES + 1):

        print("\n" + "=" * 80)
        print(f"SQL ATTEMPT {attempt}")
        print("=" * 80)
        print(sql)

        try:

            columns, rows = execute_sql(sql)

            return {
                "success": True,
                "sql": sql,
                "columns": columns,
                "rows": rows,
                "attempts": attempt
            }

        except Exception as error:

            print("\nSQL FAILED")
            print(error)

            if attempt == MAX_RETRIES:

                return {
                    "success": False,
                    "sql": sql,
                    "error": str(error),
                    "attempts": attempt
                }

            print("\nRepairing SQL...")

            sql = repair_sql(
                question=question,
                failed_sql=sql,
                error_message=str(error)
            )

def review_sql(question, sql):

    system_prompt = f"""
You are a senior SQL reviewer and lending portfolio analytics expert.

Review a generated SQLite query BEFORE it is executed.

DATABASE SCHEMA:

{SCHEMA}

{BUSINESS_RULES}

Your task is to determine whether the SQL correctly answers
the user's business question.

Check:

1. Correct tables are used.
2. Joins use the correct keys.
3. Columns belong to valid tables/aliases.
4. "current", "latest", or "present" questions use the latest snapshot_date.
5. 30+ DPD means dpd >= 30.
6. Portfolio delinquency percentages are outstanding-balance based
   unless the user explicitly asks for account-based delinquency.
7. Avoid unnecessary joins.
8. The grouping and filters correctly reflect the user question.
9. The query must be read-only.
10. SQLite syntax must be appropriate.
11. For MOB or seasoning analysis:
    - "by MOB", "MOB trend", "MOB curve", etc. should normally use
      all loan_performance observations grouped by mob.
    - Do NOT use only the latest snapshot unless the user explicitly
      asks for current/latest/as-of-now MOB analysis.

Respond in exactly one of these formats:

APPROVED

or

REJECTED: <short explanation of what is wrong>
"""

    user_prompt = f"""
QUESTION:

{question}

SQL TO REVIEW:

{sql}
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": user_prompt
        }
    ]

    return call_llm(
        messages,
        max_new_tokens=120
    )


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

if __name__ == "__main__":

    question = input(
        "\nAsk a portfolio question: "
    )

    print("\nGenerating initial SQL...")

    result = run_sql_agent(question)

    print("\n" + "=" * 80)
    print("FINAL RESULT")
    print("=" * 80)

    if result["success"]:

        print("\nFinal SQL:")
        print(result["sql"])

        print(
            f"\nSuccessful after "
            f"{result['attempts']} attempt(s)"
        )

        print("\nColumns:")
        print(result["columns"])

        print("\nRows:")

        for row in result["rows"]:
            print(row)

    else:

        print("\nAgent failed after all retries.")

        print("\nLast SQL:")
        print(result["sql"])

        print("\nError:")
        print(result["error"])