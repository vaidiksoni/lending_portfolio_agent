from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agents.graph import portfolio_graph


app = FastAPI(
    title="Lending Portfolio Analytics Agent",
    description=(
        "LLM-powered lending portfolio analytics API using "
        "LangGraph, Claude and SQLite."
    ),
    version="1.0.0"
)


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    question: str
    sql: Optional[str] = None
    interpretation: Optional[str] = None
    columns: list[str] = []
    rows: list[list[Any]] = []
    chart_path: Optional[str] = None
    attempts: Optional[int] = None
    success: bool


@app.get("/")
def root():
    return {
        "message": "Lending Portfolio Analytics Agent API",
        "docs": "/docs"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.post(
    "/query",
    response_model=QueryResponse
)
def query_portfolio(request: QueryRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:

        initial_state = {
            "question": question
        }

        final_state = portfolio_graph.invoke(
            initial_state
        )

        if not final_state.get("success"):
            raise HTTPException(
                status_code=500,
                detail={
                    "message": "Agent could not complete the query.",
                    "sql": final_state.get("sql"),
                    "error": final_state.get("sql_error")
                }
            )

        rows = [
            list(row)
            for row in final_state.get("rows", [])
        ]

        return QueryResponse(
            question=question,
            sql=final_state.get("sql"),
            interpretation=final_state.get("interpretation"),
            columns=final_state.get("columns", []),
            rows=rows,
            chart_path=final_state.get("chart_path"),
            attempts=final_state.get("attempts"),
            success=True
        )

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


@app.get("/chart")
def get_chart():

    chart_path = Path(
        "outputs/portfolio_chart.png"
    )

    if not chart_path.exists():
        raise HTTPException(
            status_code=404,
            detail="No chart has been generated yet."
        )

    return FileResponse(
        path=chart_path,
        media_type="image/png",
        filename="portfolio_chart.png"
    )