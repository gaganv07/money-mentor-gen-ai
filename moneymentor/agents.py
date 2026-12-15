"""Specialist agents used by the MoneyMentor workflow.

The workflow is intentionally deterministic by default so it runs without a paid
LLM key. Each specialist has a narrow responsibility and returns structured data.
"""
import math
import pandas as pd


def categorisation_agent(tx: pd.DataFrame):
    counts = {str(category): int(count) for category, count in tx["category"].value_counts().items()}
    return {"category_counts": counts, "note": f"Categorised {len(tx)} transactions."}


def budget_agent(tx: pd.DataFrame, income: float, savings_target: float, debt_payment: float):
    expenses = tx.loc[tx.amount < 0].groupby("category").amount.apply(lambda s: float(-s.sum())).to_dict()
    income = round(income, 2)
    planned_savings = round(min(income, savings_target), 2)
    planned_debt = round(min(max(0.0, income - planned_savings), debt_payment), 2)
    available = round(max(0.0, income - planned_savings - planned_debt), 2)
    essentials = ["Housing", "Food & Groceries", "Transport", "Utilities", "Healthcare", "Education"]
    essential_total = sum(expenses.get(k, 0) for k in essentials)
    discretionary = sum(v for k, v in expenses.items() if k not in essentials and k != "Debt & EMI")
    # Allocate only the money left after the user's savings and debt plans.
    needs = round(available * 0.70, 2)
    wants = round(available - needs, 2)
    allocations = [
        ("Needs (housing, food, utilities, transport)", needs),
        ("Wants (shopping, entertainment, dining out)", wants),
        ("Savings and goals", planned_savings),
        ("Debt repayment", planned_debt),
    ]
    rows = [
        {
            "category": category,
            "target_amount": round(amount, 2),
            "share": f"{(amount / income * 100) if income > 0 else 0:.1f}%",
        }
        for category, amount in allocations
    ]
    return {"budget": rows, "observed_essential_spend": essential_total,
            "observed_discretionary_spend": discretionary, "available_after_targets": available}


def goal_agent(income: float, savings_target: float, emergency_months: int, tx: pd.DataFrame):
    essential_categories = ["Housing", "Food & Groceries", "Transport", "Utilities", "Healthcare", "Education"]
    essential = tx.loc[(tx.amount < 0) & tx.category.isin(essential_categories)].copy()
    if essential.empty:
        return {
            "target": 0.0,
            "monthly_essential_estimate": None,
            "months_in_statement": 0,
            "monthly_progress": 0.0,
            "months_to_target": None,
            "message": "An emergency-fund estimate is unavailable because no essential expenses were identified.",
            "progress_label": "Add essential expenses to the statement to estimate a target. This is educational planning, not financial advice.",
        }

    first_month = tx.date.min().to_period("M")
    last_month = tx.date.max().to_period("M")
    months = (last_month.year - first_month.year) * 12 + last_month.month - first_month.month + 1
    months = max(months, 1)
    monthly_essential = float(-essential.amount.sum()) / months
    target = monthly_essential * emergency_months
    months_to_target = (math.ceil(target / savings_target) if savings_target > 0 else None)
    return {
        "target": round(target, 2),
        "monthly_essential_estimate": round(monthly_essential, 2),
        "months_in_statement": months,
        "monthly_progress": min(savings_target / target, 1.0) if target > 0 else 0.0,
        "months_to_target": months_to_target,
        "message": (
            f"Illustrative emergency-fund estimate: ₹{target:,.0f} "
            f"({emergency_months} months based on essential transactions averaged across "
            f"{months} calendar month(s) in this statement)."
        ),
        "progress_label": (
            f"At ₹{savings_target:,.0f} per month, the planned contribution is "
            f"{min(savings_target / target, 1.0):.0%} of this target each month. "
            "This estimate assumes the statement reflects typical essential costs."
            if target > 0 else "A target could not be estimated from the available transactions."
        ),
    }


def subscription_detection_agent(tx: pd.DataFrame):
    expenses = tx.loc[tx.amount < 0].copy()
    if expenses.empty:
        return []

    expenses["merchant_key"] = expenses.description.str.strip().str.casefold()
    expenses["month"] = expenses.date.dt.to_period("M").astype(str)
    recurring = []
    for merchant, rows in expenses.groupby("merchant_key"):
        if not merchant or merchant == "unknown transaction":
            continue
        by_month = rows.groupby("month").amount.apply(lambda values: float(-values.sum()))
        if len(by_month) < 2:
            continue
        amounts = by_month.to_numpy()
        median = float(pd.Series(amounts).median())
        if median <= 0 or float(amounts.max() - amounts.min()) > max(median * 0.1, 25.0):
            continue
        recurring.append({
            "merchant": str(rows.description.iloc[0]),
            "months": len(by_month),
            "typical_amount": median,
        })
    return recurring


def risk_agent(tx: pd.DataFrame, debt_payment: float, income: float):
    findings = []
    recurring = subscription_detection_agent(tx)
    if recurring:
        names = ", ".join(item["merchant"] for item in recurring[:5])
        findings.append({"title": "Repeated merchant payments", "severity": "Review",
                         "detail": f"Similar payments in separate calendar months detected for: {names}. They may be subscriptions or recurring bills; verify the dates and amounts.",
                         "action": "Check whether each recurring payment is still needed and cancel only after confirming the service."})
    if income > 0 and debt_payment / income >= 0.30:
        findings.append({"title": "High stated debt-payment burden", "severity": "Warning",
                         "detail": f"Your stated monthly debt/EMI payments are {debt_payment / income:.0%} of take-home income.",
                         "action": "Review interest rates, due dates and repayment affordability. Contact your lender or a qualified adviser if repayments are becoming unmanageable."})
    elif income <= 0 and debt_payment > 0:
        findings.append({"title": "Debt-payment ratio unavailable", "severity": "Review",
                         "detail": "A debt-payment burden cannot be calculated because monthly take-home income is zero.",
                         "action": "Enter a representative monthly take-home income to compare the stated debt payments."})
    if income > 0:
        expenses = tx.loc[tx.amount < 0].copy()
        if not expenses.empty:
            expenses["month"] = expenses.date.dt.to_period("M").astype(str)
            monthly_expenses = -expenses.groupby("month").amount.sum()
            over_budget = monthly_expenses[monthly_expenses > income]
            if not over_budget.empty:
                month = str(over_budget.index[0])
                spend = float(over_budget.iloc[0])
                findings.append({"title": "Expenses exceed stated income", "severity": "Warning",
                                 "detail": f"Expenses in {month} total ₹{spend:,.0f}, above the stated monthly income of ₹{income:,.0f}. Check statement coverage and one-off purchases.",
                                 "action": "Separate one-time costs from recurring expenses before changing your budget."})
    if not findings:
        findings.append({"title": "No major rule-based warning detected", "severity": "Info",
                         "detail": "The basic checks did not identify a high debt-payment ratio or obvious overspending. This is not a complete financial health assessment.",
                         "action": "Continue reviewing transactions monthly."})
    return findings


def education_agent(findings, budget):
    lessons = [
        {"topic": "Needs vs. wants", "explanation": "Separate essential commitments from optional spending before setting limits. The right split depends on your living costs."},
        {"topic": "Emergency fund", "explanation": "Build accessible savings for unexpected essential costs. Start with a manageable milestone and increase it over time."},
        {"topic": "Subscription hygiene", "explanation": "Recurring small payments can accumulate. Review the merchant, billing frequency and cancellation terms before acting."},
        {"topic": "Debt basics", "explanation": "Track outstanding balance, interest rate, minimum payment and due date. Avoid taking new high-cost debt to cover routine spending."},
    ]
    return lessons


def verifier_agent(result):
    required = {"transactions", "summary", "budget", "goal_plan", "monthly_income"}
    if not required.issubset(result):
        raise ValueError("Verifier rejected inconsistent analysis output.")
    tx = result["transactions"]
    summary = result["summary"]
    if not {"income", "expenses", "net", "savings_rate"}.issubset(summary):
        raise ValueError("Verifier rejected inconsistent analysis output.")
    checks = []
    checks.append(all(math.isfinite(float(summary[key])) for key in ["income", "expenses", "net", "savings_rate"]))
    checks.append(summary["income"] >= 0 and summary["expenses"] >= 0)
    checks.append(abs(summary["net"] - (summary["income"] - summary["expenses"])) < 0.01)
    expected_income = float(tx.loc[tx.amount > 0, "amount"].sum())
    expected_expenses = float(-tx.loc[tx.amount < 0, "amount"].sum())
    checks.append(abs(summary["income"] - expected_income) < 0.01)
    checks.append(abs(summary["expenses"] - expected_expenses) < 0.01)
    checks.append(all(
        math.isfinite(float(row["target_amount"])) and row["target_amount"] >= 0
        for row in result["budget"]
    ))
    checks.append(sum(row["target_amount"] for row in result["budget"]) <= result["monthly_income"] + 0.01)
    checks.append(
        math.isfinite(float(result["goal_plan"]["target"]))
        and result["goal_plan"]["target"] >= 0
        and 0 <= result["goal_plan"]["monthly_progress"] <= 1
    )
    checks.append(all(column in tx.columns for column in ["date", "description", "amount", "category", "type"]))
    if not all(checks):
        raise ValueError("Verifier rejected inconsistent analysis output.")
    return "Verified: totals, required fields and budget allocations are consistent. Planning estimates require user review."
