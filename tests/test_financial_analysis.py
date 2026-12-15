import pandas as pd
import pytest

from moneymentor.data import load_transactions
from moneymentor.agents import (
    budget_agent,
    goal_agent,
    risk_agent,
    subscription_detection_agent,
    verifier_agent,
)
from moneymentor.data import categorise_description, normalize_transactions
from moneymentor.pipeline import run_moneymentor
from moneymentor.reporting import category_summary, monthly_summary


def normalized(rows):
    return normalize_transactions(pd.DataFrame(rows, columns=["date", "description", "amount"]))


def test_iso_dd_mm_and_mixed_dates_keep_calendar_day():
    transactions = normalized([
        ("2026-11-01", "Salary", 1000),
        ("02/11/2026", "Grocery", -100),
        ("2026-11-03T08:30:00", "Bus", -20),
    ])

    assert transactions.date.dt.strftime("%Y-%m-%d").tolist() == [
        "2026-11-01",
        "2026-11-02",
        "2026-11-03",
    ]


def test_timezone_dates_are_normalized_and_short_category_keywords_match_words():
    transactions = normalized([
        ("2026-11-01T08:30:00+05:30", "Salary", 100),
        ("2026-11-02", "Business consulting", -10),
    ])

    assert transactions.date.dt.strftime("%Y-%m-%d").tolist() == ["2026-11-01", "2026-11-02"]
    assert transactions.category.tolist() == ["Income", "Other"]


def test_invalid_and_missing_dates_or_amounts_are_excluded():
    transactions = normalized([
        ("not-a-date", "Invalid date", -10),
        (None, "Missing date", -20),
        ("2026-11-01", "Invalid amount", "not-money"),
        ("2026-11-02", "Valid", "-₹1,200.50"),
    ])

    assert len(transactions) == 1
    assert transactions.iloc[0].amount == -1200.5


def test_empty_dataset_has_stable_columns_and_required_columns_are_validated():
    empty = normalize_transactions(pd.DataFrame())
    assert empty.empty
    assert {"date", "description", "amount", "category", "type", "amount_abs"} <= set(empty.columns)

    with pytest.raises(ValueError, match="Missing required columns"):
        normalize_transactions(pd.DataFrame({"date": ["2026-11-01"], "amount": [-1]}))


def test_csv_import_preserves_iso_dates(tmp_path):
    source = tmp_path / "transactions.csv"
    source.write_text(
        "date,description,amount\n2026-11-01,Salary,1000\n",
        encoding="utf-8",
    )

    transactions = load_transactions(source)

    assert transactions.iloc[0].date.strftime("%Y-%m-%d") == "2026-11-01"


def test_duplicate_looking_rows_are_preserved_as_separate_transactions():
    transactions = normalized([
        ("2026-11-01", "Grocery market", -25),
        ("2026-11-01", "Grocery market", -25),
    ])
    assert len(transactions) == 2
    assert transactions.amount.sum() == -50


def test_category_rules_and_category_totals():
    transactions = normalized([
        ("2026-11-01", "Salary credit", 1000),
        ("2026-11-02", "Metro card", -25),
        ("2026-11-03", "Grocery market", -75),
    ])

    assert transactions.category.tolist() == ["Income", "Transport", "Food & Groceries"]
    assert categorise_description("Netflix monthly subscription") == "Entertainment"
    summary = category_summary(transactions).set_index("category").amount.to_dict()
    assert summary == {"Food & Groceries": 75, "Transport": 25}


def test_monthly_summary_splits_months_and_missing_income_or_expense_as_zero():
    transactions = normalized([
        ("2026-11-30", "Salary", 1000),
        ("2026-12-01", "Rent", -300),
    ])

    assert monthly_summary(transactions).to_dict(orient="records") == [
        {"month": "2026-11", "income": 1000.0, "expenses": 0.0},
        {"month": "2026-12", "income": 0.0, "expenses": 300.0},
    ]
    assert monthly_summary(normalized([])).empty


def test_budget_respects_savings_and_debt_before_discretionary_allocations():
    tx = normalized([("2026-11-01", "Rent", -100)])
    result = budget_agent(tx, income=1000, savings_target=200, debt_payment=100)
    budget = {row["category"]: row["target_amount"] for row in result["budget"]}

    assert sum(budget.values()) == 1000
    assert budget["Savings and goals"] == 200
    assert budget["Debt repayment"] == 100
    assert budget["Needs (housing, food, utilities, transport)"] == 490
    assert budget["Wants (shopping, entertainment, dining out)"] == 210
    assert budget_agent(tx, 0, 0, 0)["budget"][0]["target_amount"] == 0


def test_emergency_fund_estimate_uses_essential_categories_and_statement_months():
    tx = normalized([
        ("2026-11-01", "Rent", -600),
        ("2026-11-02", "Grocery market", -200),
        ("2026-12-01", "Rent", -600),
        ("2026-12-02", "Grocery market", -200),
        ("2026-12-03", "Shopping", -1000),
    ])
    goal = goal_agent(income=1000, savings_target=200, emergency_months=3, tx=tx)

    assert goal["monthly_essential_estimate"] == 800
    assert goal["months_in_statement"] == 2
    assert goal["target"] == 2400
    assert goal["months_to_target"] == 12
    assert "estimate" in goal["message"].lower()


def test_emergency_fund_without_essential_transactions_is_unavailable_not_zero_fact():
    tx = normalized([("2026-11-01", "Unknown purchase", -100)])
    goal = goal_agent(income=1000, savings_target=0, emergency_months=3, tx=tx)

    assert goal["target"] == 0
    assert goal["monthly_essential_estimate"] is None
    assert goal["months_to_target"] is None
    assert "unavailable" in goal["message"]


def test_recurring_payments_need_matching_amounts_across_distinct_months():
    tx = normalized([
        ("2026-11-05", "StreamFlix", -100),
        ("2026-12-05", "StreamFlix", -105),
        ("2026-11-05", "Rent", -500),
        ("2026-11-20", "Rent", -500),
        ("2026-11-05", "Single month", -25),
        ("2026-11-20", "Single month", -25),
    ])

    assert [item["merchant"] for item in subscription_detection_agent(tx)] == ["StreamFlix"]
    assert any(item["title"] == "Repeated merchant payments" for item in risk_agent(tx, 0, 1000))


def test_debt_warning_and_monthly_expense_comparison_are_scoped_per_month():
    tx = normalized([
        ("2026-11-01", "Rent", -800),
        ("2026-12-01", "Rent", -800),
    ])
    findings = risk_agent(tx, debt_payment=300, income=1000)

    titles = {item["title"] for item in findings}
    assert "High stated debt-payment burden" in titles
    assert "Expenses exceed stated income" not in titles


def test_pipeline_runs_all_seven_agents_and_verifies_financial_totals():
    tx = normalized([
        ("2026-11-01", "Salary", 1000),
        ("2026-11-02", "Rent", -300),
    ])
    result = run_moneymentor(tx, 1000, 100, 3, 50)

    assert result["summary"] == {
        "income": 1000.0,
        "expenses": 300.0,
        "net": 700.0,
        "savings_rate": 70.0,
    }
    assert len(result["agent_trace"]) == 7
    assert len({step["agent"] for step in result["agent_trace"]}) == 7
    assert result["agent_trace"][-1]["status"] == "Passed"
    assert "Educational tool only" in result["text_report"]


def test_pipeline_sequential_fallback_runs_same_seven_agents(monkeypatch):
    import moneymentor.pipeline as pipeline

    monkeypatch.setattr(pipeline, "_langgraph_available", lambda: False)
    result = pipeline.run_moneymentor(normalized([]), 0, 0, 3, 0)

    assert result["engine"] == "sequential fallback"
    assert len(result["agent_trace"]) == 7
    assert result["summary"]["savings_rate"] == 0


@pytest.mark.parametrize(
    "values",
    [
        {"monthly_income": -1},
        {"savings_target": float("inf")},
        {"debt_payment": float("nan")},
        {"emergency_months": 0},
    ],
)
def test_pipeline_rejects_invalid_planning_inputs(values):
    params = {
        "monthly_income": 1000,
        "savings_target": 100,
        "emergency_months": 3,
        "debt_payment": 0,
    }
    params.update(values)
    with pytest.raises(ValueError):
        run_moneymentor(normalized([]), **params)


def test_verifier_rejects_inconsistent_cash_flow():
    with pytest.raises(ValueError, match="Verifier rejected"):
        verifier_agent({
            "transactions": normalized([]),
            "summary": {"income": 100, "expenses": 25, "net": 100, "savings_rate": 75},
            "budget": [],
            "monthly_income": 0,
        })
