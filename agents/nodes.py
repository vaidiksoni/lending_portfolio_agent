from sql_agent import (
    generate_sql,
    execute_sql,
    repair_sql,
review_sql
)

from portfolio_agent import interpret_result

from pathlib import Path
import matplotlib.pyplot as plt


def generate_sql_node(state):
    """
    Takes the user's natural-language question
    and generates SQL.
    """

    question = state["question"]
    print("\n[NODE] generate_sql")

    sql = generate_sql(question)

    return {
        "sql": sql,
        "attempts": 1,
        "sql_error": None,
        "success": False
    }


def execute_sql_node(state):
    """
    Executes the SQL against SQLite.

    If execution succeeds:
        stores columns + rows

    If execution fails:
        stores the error so the graph can route
        to the repair node.
    """

    sql = state["sql"]
    print("\n[NODE] execute_sql")
    try:
        columns, rows = execute_sql(sql)

        return {
            "columns": columns,
            "rows": rows,
            "sql_error": None,
            "success": True
        }

    except Exception as error:
        print(f"[ERROR] {error}")

        return {
            "sql_error": str(error),
            "success": False
        }


def repair_sql_node(state):
    """
    Uses Claude to repair a failed SQL query.
    """
    print("\n[NODE] repair_sql")

    question = state["question"]
    sql = state["sql"]
    sql_error = state["sql_error"]

    repaired_sql = repair_sql(
        question=question,
        failed_sql=sql,
        error_message=sql_error
    )

    attempts = state.get("attempts", 1) + 1

    return {
        "sql": repaired_sql,
        "attempts": attempts,
        "sql_error": None
    }

def review_sql_node(state):

    print("\n[NODE] review_sql")

    review = review_sql(
        question=state["question"],
        sql=state["sql"]
    )

    if review.strip().upper().startswith("APPROVED"):

        return {
            "review_status": "approved",
            "review_feedback": None
        }

    return {
        "review_status": "rejected",
        "review_feedback": review
    }

def semantic_repair_node(state):

    print("\n[NODE] semantic_repair")

    question = state["question"]
    sql = state["sql"]
    feedback = state["review_feedback"]

    repaired_sql = repair_sql(
        question=question,
        failed_sql=sql,
        error_message=f"Semantic review failed: {feedback}"
    )

    attempts = state.get("attempts", 1) + 1

    return {
        "sql": repaired_sql,
        "review_status": "",
        "review_feedback": None,
        "sql_error": None,
        "attempts": attempts
    }

def route_after_review(state):

    if state["review_status"] == "approved":
        print("[ROUTE] review_sql -> execute_sql")
        return "execute"

    if state.get("attempts", 1) >= 3:
        print("[ROUTE] review_sql -> END")
        return "end"

    print("[ROUTE] review_sql -> semantic_repair")
    return "repair"


def interpret_result_node(state):
    """
    Converts verified SQL output into a
    lending portfolio interpretation.
    """

    interpretation = interpret_result(
        question=state["question"],
        sql=state["sql"],
        columns=state["columns"],
        rows=state["rows"]
    )
    print("\n[NODE] interpret_result")
    return {
        "interpretation": interpretation
    }


def route_after_execution(state):
    """
    Conditional routing function.

    Success:
        execute_sql -> interpret_result

    Failure:
        execute_sql -> repair_sql

    Stop retrying after 3 attempts.
    """

    if state["success"]:
        print("[ROUTE] execute_sql -> interpret")
        return "interpret"

    if state.get("attempts", 1) >= 3:
        print("[ROUTE] execute_sql -> END")
        return "end"

    print("[ROUTE] execute_sql -> repair_sql")
    return "repair"


def visualization_intent_node(state):

    print("\n[NODE] visualization_intent")

    question = state["question"].lower()

    visualization_keywords = [
        "plot",
        "chart",
        "graph",
        "visualize",
        "visualise"
    ]

    needs_visualization = any(
        keyword in question
        for keyword in visualization_keywords
    )

    return {
        "needs_visualization": needs_visualization
    }

def route_visualization(state):

    if state.get("needs_visualization"):
        print("[ROUTE] visualization_intent -> generate_chart")
        return "chart"

    print("[ROUTE] visualization_intent -> END")
    return "end"

def generate_chart_node(state):

    print("\n[NODE] generate_chart")

    columns = state["columns"]
    rows = state["rows"]

    if not rows or len(columns) < 2:
        return {
            "chart_path": None
        }

    x_values = [row[0] for row in rows]
    y_values = [row[1] for row in rows]

    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    chart_path = output_dir / "portfolio_chart.png"

    plt.figure(figsize=(10, 5))

    # Use a line chart when the first column is MOB
    if columns[0].lower() == "mob":

        plt.plot(
            x_values,
            y_values,
            marker="o"
        )

    else:

        plt.bar(
            [str(x) for x in x_values],
            y_values
        )

    plt.xlabel(columns[0])
    plt.ylabel(columns[1])

    plt.title(
        f"{columns[1]} by {columns[0]}"
    )

    plt.xticks(rotation=45)
    plt.tight_layout()

    plt.savefig(chart_path)
    plt.close()

    return {
        "chart_path": str(chart_path)
    }