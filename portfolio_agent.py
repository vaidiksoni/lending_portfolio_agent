from sql_agent import run_sql_agent, call_llm


def format_results(columns, rows):
    """
    Convert raw SQL results into a clean format before
    sending them to Claude for interpretation.
    """

    formatted_rows = []

    for row in rows:
        values = []

        for column, value in zip(columns, row):
            column_lower = column.lower()

            # Percentage / rate fields
            if any(
                keyword in column_lower
                for keyword in ["percentage", "pct", "rate"]
            ):
                if isinstance(value, (int, float)):
                    value = f"{value:.2f}%"

            # Monetary fields
            elif any(
                    keyword in column_lower
                    for keyword in [
                        "current_os",
                        "outstanding",
                        "aum",
                        "disbursed_amount",
                        "sanctioned_amount"
                    ]
            ):
                if isinstance(value, (int, float)):
                    # Indian portfolio convention
                    crore_value = value / 10_000_000

                    value = (
                        f"₹{value:,.0f} "
                        f"(₹{crore_value:,.2f} crore)"
                    )

            # Other float values
            elif isinstance(value, float):
                value = round(value, 2)

            values.append(
                f"{column}: {value}"
            )

        formatted_rows.append(
            " | ".join(values)
        )

    return "\n".join(formatted_rows)


def interpret_result(question, sql, columns, rows):
    """
    Use Claude to convert verified SQL results into
    concise lending portfolio insights.
    """

    if not rows:
        return "No data was returned for this query."

    formatted_result = format_results(
        columns=columns,
        rows=rows
    )

    system_prompt = """
You are a senior credit-risk and lending portfolio analyst.

Your task is to interpret VERIFIED SQL results for a lending company.

Important rules:

1. The supplied SQL results have already been calculated by the database.

2. Never recalculate, rescale, multiply or divide the supplied numbers.

3. If a value contains the % symbol, it is already a percentage.
For example:
0.96% means 0.96%, not 96%.

4. Preserve numerical values exactly as supplied.

5. Correctly identify the highest and lowest values.

6. For risk grades:
Grade A represents better credit quality than B.
Grade B represents better credit quality than C.
Grade C represents better credit quality than D.
Grade D represents the weakest credit quality.

7. Explain meaningful portfolio-risk patterns visible in the results.

8. Do not invent reasons or causal explanations that are not supported
by the data.

9. Keep the response concise. Prefer 3-6 bullet points and a short conclusion.
Do not provide generic portfolio-management recommendations unless the
question asks for recommendations.

10. Focus on answering the original question.

11. All monetary values in this portfolio are denominated in Indian Rupees (INR).
Never convert them into dollars or another currency.

12. Do not infer information that is not explicitly available in the
verified results.
"""

    user_prompt = f"""
ORIGINAL QUESTION:

{question}


SQL EXECUTED:

{sql}


VERIFIED PORTFOLIO RESULTS:

{formatted_result}


Provide a concise business interpretation of these results.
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
        max_new_tokens=350
    )


def run_portfolio_agent(question):
    """
    Complete flow:

    User Question
        -> SQL Agent
        -> SQLite
        -> Verified Results
        -> Claude Interpretation
    """

    sql_result = run_sql_agent(question)

    if not sql_result["success"]:
        return {
            "success": False,
            "error": sql_result["error"],
            "sql": sql_result.get("sql"),
            "attempts": sql_result.get("attempts")
        }

    interpretation = interpret_result(
        question=question,
        sql=sql_result["sql"],
        columns=sql_result["columns"],
        rows=sql_result["rows"]
    )

    return {
        "success": True,
        "sql": sql_result["sql"],
        "columns": sql_result["columns"],
        "rows": sql_result["rows"],
        "interpretation": interpretation,
        "attempts": sql_result["attempts"]
    }


def print_result(result):
    """
    Display the final portfolio-agent response.
    """

    print("\n" + "=" * 80)
    print("PORTFOLIO AGENT RESPONSE")
    print("=" * 80)

    if not result["success"]:
        print("\nAgent failed.")

        if result.get("sql"):
            print("\nLast SQL:")
            print(result["sql"])

        print("\nError:")
        print(result["error"])

        return

    print("\nGenerated SQL:")
    print(result["sql"])

    print(
        f"\nSQL successful after "
        f"{result['attempts']} attempt(s)"
    )

    print("\nRaw Result:")
    print(result["columns"])

    for row in result["rows"]:
        print(row)

    print("\nBusiness Interpretation:")
    print(result["interpretation"])


if __name__ == "__main__":

    print("=" * 80)
    print("LENDING PORTFOLIO ANALYTICS AGENT")
    print("=" * 80)

    print(
        "\nAsk questions about the lending portfolio."
        "\nType 'exit' or 'quit' to stop."
    )

    while True:

        question = input(
            "\nAsk a portfolio question: "
        ).strip()

        if question.lower() in [
            "exit",
            "quit"
        ]:
            print("\nPortfolio agent stopped.")
            break

        if not question:
            continue

        try:
            result = run_portfolio_agent(
                question
            )

            print_result(result)

        except Exception as error:

            print("\n" + "=" * 80)
            print("UNEXPECTED ERROR")
            print("=" * 80)

            print(error)