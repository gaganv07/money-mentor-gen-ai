"""Vercel FastAPI service for MoneyMentor.

The Vercel service route strips the public /api prefix before requests arrive.
"""

from __future__ import annotations

import io
import logging
import os
from typing import Literal

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from pandas.errors import EmptyDataError, ParserError

from moneymentor.data import normalize_transactions
from moneymentor.pipeline import run_moneymentor
from moneymentor.reporting import category_summary, monthly_summary

logger = logging.getLogger("moneymentor.api")
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

app = FastAPI(
    title="MoneyMentor API",
    description="Educational transaction budgeting analysis; not professional financial advice.",
    version="1.0.0",
)
allowed_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


async def _analyse_upload(
    file: UploadFile,
    monthly_income: float,
    savings_target: float,
    emergency_months: int,
    debt_payment: float,
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Upload a CSV file.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="CSV uploads must be 5 MB or smaller.")
    if not content.strip():
        raise HTTPException(status_code=400, detail="The uploaded CSV is empty.")

    try:
        raw = pd.read_csv(io.BytesIO(content))
    except (EmptyDataError, ParserError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail="The uploaded file is not a readable CSV.") from exc

    try:
        transactions = normalize_transactions(raw)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if transactions.empty:
        raise HTTPException(
            status_code=422,
            detail="No usable transactions found. Check that rows contain valid dates and numeric amounts.",
        )

    try:
        result = run_moneymentor(
            transactions,
            monthly_income,
            savings_target,
            emergency_months,
            debt_payment,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    rejected_rows = len(raw) - len(transactions)
    result["input_warning"] = (
        f"{rejected_rows} row(s) with missing or invalid dates or amounts were excluded."
        if rejected_rows else None
    )
    result["monthly_summary"] = monthly_summary(transactions).to_dict(orient="records")
    result["category_summary"] = category_summary(transactions).to_dict(orient="records")
    return result


def _serialize_result(result: dict) -> dict:
    serialized = {key: value for key, value in result.items() if key != "transactions"}
    rows = result["transactions"].copy()
    rows["date"] = rows["date"].dt.strftime("%Y-%m-%d")
    serialized["transactions"] = rows.to_dict(orient="records")
    serialized["summary"] = {
        key: float(value) for key, value in result["summary"].items()
    }
    for key in ("monthly_summary", "category_summary"):
        serialized[key] = [
            {
                column: (float(value) if isinstance(value, (int, float)) else value)
                for column, value in row.items()
            }
            for row in serialized[key]
        ]
    return serialized


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "MoneyMentor API"}


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    monthly_income: float = Form(..., ge=0),
    savings_target: float = Form(..., ge=0),
    emergency_months: int = Form(..., ge=1, le=24),
    debt_payment: float = Form(0, ge=0),
) -> dict:
    return _serialize_result(await _analyse_upload(
        file, monthly_income, savings_target, emergency_months, debt_payment,
    ))


@app.post("/report/{report_format}")
async def download_report(
    report_format: Literal["csv", "txt"],
    file: UploadFile = File(...),
    monthly_income: float = Form(..., ge=0),
    savings_target: float = Form(..., ge=0),
    emergency_months: int = Form(..., ge=1, le=24),
    debt_payment: float = Form(0, ge=0),
):
    result = await _analyse_upload(
        file, monthly_income, savings_target, emergency_months, debt_payment,
    )
    if report_format == "csv":
        stream = io.StringIO()
        result["transactions"].to_csv(stream, index=False)
        return StreamingResponse(
            iter([stream.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="moneymentor_transactions.csv"'},
        )
    return PlainTextResponse(
        result["text_report"],
        headers={"Content-Disposition": 'attachment; filename="moneymentor_report.txt"'},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request, exc: Exception):
    logger.exception("Unexpected MoneyMentor API error")
    return PlainTextResponse("An unexpected error occurred while processing the request.", status_code=500)
