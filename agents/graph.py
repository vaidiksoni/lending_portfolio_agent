from langgraph.graph import StateGraph, START, END

from agents.state import PortfolioAgentState
from agents.nodes import (
    generate_sql_node,
    review_sql_node,
    semantic_repair_node,
    execute_sql_node,
    repair_sql_node,
    interpret_result_node,
    visualization_intent_node,
    generate_chart_node,
    route_after_review,
    route_after_execution,
    route_visualization,
)
def build_graph():

    graph = StateGraph(PortfolioAgentState)

    graph.add_node(
        "generate_sql",
        generate_sql_node
    )

    graph.add_node(
        "execute_sql",
        execute_sql_node
    )

    graph.add_node(
        "repair_sql",
        repair_sql_node
    )

    graph.add_node(
        "interpret",
        interpret_result_node
    )

    graph.add_node(
        "review_sql",
        review_sql_node
    )

    graph.add_node(
        "semantic_repair",
        semantic_repair_node
    )

    graph.add_node(
        "visualization_intent",
        visualization_intent_node
    )

    graph.add_node(
        "generate_chart",
        generate_chart_node
    )

    graph.add_edge(
        START,
        "generate_sql"
    )

    graph.add_edge(
        "generate_sql",
        "review_sql"
    )

    graph.add_conditional_edges(
        "review_sql",
        route_after_review,
        {
            "execute": "execute_sql",
            "repair": "semantic_repair",
            "end": END
        }
    )

    graph.add_edge(
        "semantic_repair",
        "review_sql"
    )

    graph.add_conditional_edges(
        "execute_sql",
        route_after_execution,
        {
            "interpret": "interpret",
            "repair": "repair_sql",
            "end": END
        }
    )

    graph.add_edge(
        "repair_sql",
        "review_sql"
    )

    graph.add_edge(
        "interpret",
        "visualization_intent"
    )

    graph.add_conditional_edges(
        "visualization_intent",
        route_visualization,
        {
            "chart": "generate_chart",
            "end": END
        }
    )

    graph.add_edge(
        "generate_chart",
        END
    )

    return graph.compile()


portfolio_graph = build_graph()