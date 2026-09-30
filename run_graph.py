from agents.graph import portfolio_graph


if __name__ == "__main__":

    print("=" * 80)
    print("LANGGRAPH LENDING PORTFOLIO AGENT")
    print("=" * 80)

    while True:

        question = input(
            "\nAsk a portfolio question: "
        ).strip()

        if question.lower() in [
            "exit",
            "quit"
        ]:
            print("\nAgent stopped.")
            break

        if not question:
            continue

        initial_state = {
            "question": question
        }

        try:

            final_state = portfolio_graph.invoke(
                initial_state
            )

            print("\n" + "=" * 80)
            print("FINAL RESPONSE")
            print("=" * 80)

            if final_state.get("success"):

                print("\nGenerated SQL:")
                print(
                    final_state.get("sql")
                )

                print("\nSQL Attempts:")
                print(
                    final_state.get("attempts")
                )

                print("\nRaw Result:")
                print(
                    final_state.get("columns")
                )

                for row in final_state.get(
                    "rows",
                    []
                ):
                    print(row)

                print("\nBusiness Interpretation:")
                print(
                    final_state.get(
                        "interpretation"
                    )
                )
                chart_path = final_state.get("chart_path")

                if chart_path:
                    print("\nChart generated:")
                    print(chart_path)

            else:

                print("\nAgent could not complete the query.")

                print("\nLast SQL:")
                print(
                    final_state.get("sql")
                )

                print("\nError:")
                print(
                    final_state.get("sql_error")
                )

        except KeyboardInterrupt:

            print("\n\nAgent stopped.")
            break

        except Exception as error:

            print("\nUnexpected error:")
            print(error)