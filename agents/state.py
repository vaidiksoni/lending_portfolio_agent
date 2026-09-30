from typing import TypedDict, Optional, List, Tuple, Any


class PortfolioAgentState(TypedDict, total=False):
    # User input
    question: str

    # SQL workflow
    sql: str
    sql_error: Optional[str]
    attempts: int

    review_status: str
    review_feedback: Optional[str]

    # Query result
    columns: List[str]
    rows: List[Tuple[Any, ...]]

    # Final interpretation
    interpretation: str

    needs_visualization: bool
    chart_path: Optional[str]

    # Flow status
    success: bool

