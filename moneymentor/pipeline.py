"""Orchestration for MoneyMentor's deterministic financial-analysis agents."""

import math
from typing import Any, TypedDict

import pandas as pd

from .agents import (
    budget_agent,
    categorisation_agent,
    education_agent,
    goal_agent,
    risk_agent,
    verifier_agent,
)


class MoneyState(TypedDict, total=False):
    transactions: pd.DataFrame
    monthly_income: float
    savings_target: float
    emergency_months: int
    debt_payment: float
    categorisation: dict
    budget_result: dict
    goal: dict
    findings: list
    lessons: list
    result: dict
    trace: list
    verification: str


def _summarise(tx: pd.DataFrame) -> dict[str, float]:
    income = float(tx.loc[tx.amount > 0, "amount"].sum())
    expenses = float(-tx.loc[tx.amount < 0, "amount"].sum())
    net = income - expenses
    rate = net / income * 100 if income > 0 else 0.0
    return {"income": income, "expenses": expenses, "net": net, "savings_rate": rate}


def _supervisor(state: MoneyState) -> dict[str, list]:
    return {
        "trace": [{
            "agent": "Supervisor Agent",
            "status": "Complete",
            "note": "Validated the request and assigned work to specialist agents.",
        }]
    }


def _categorise(state: MoneyState) -> dict[str, Any]:
    info = categorisation_agent(state["transactions"])
    return {
        "categorisation": info,
        "trace": state["trace"] + [{
            "agent": "Transaction Categorisation Agent",
            "status": "Complete",
            "note": info["note"],
        }],
    }


def _plan_budget(state: MoneyState) -> dict[str, Any]:
    budget = budget_agent(
        state["transactions"],
        state["monthly_income"],
        state["savings_target"],
        state["debt_payment"],
    )
    return {
        "budget_result": budget,
        "trace": state["trace"] + [{
            "agent": "Budget Planner Agent",
            "status": "Complete",
            "note": "Prepared monthly envelopes after savings and debt plans.",
        }],
    }


def _plan_goal(state: MoneyState) -> dict[str, Any]:
    goal = goal_agent(
        state["monthly_income"],
        state["savings_target"],
        state["emergency_months"],
        state["transactions"],
    )
    return {
        "goal": goal,
        "trace": state["trace"] + [{
            "agent": "Savings Goal Planner Agent",
            "status": "Complete",
            "note": "Estimated an emergency fund from observed essential spending.",
        }],
    }


def _risk(state: MoneyState) -> dict[str, Any]:
    findings = risk_agent(
        state["transactions"],
        state["debt_payment"],
        state["monthly_income"],
    )
    return {
        "findings": findings,
        "trace": state["trace"] + [{
            "agent": "Risk Detection Agent",
            "status": "Complete",
            "note": f"Generated {len(findings)} review finding(s).",
        }],
    }


def _educate(state: MoneyState) -> dict[str, Any]:
    lessons = education_agent(state["findings"], state["budget_result"])
    return {
        "lessons": lessons,
        "trace": state["trace"] + [{
            "agent": "Financial Education Agent",
            "status": "Complete",
            "note": "Selected foundational financial-wellbeing lessons.",
        }],
    }


def _verify(state: MoneyState) -> dict[str, Any]:
    result = {
        "transactions": state["transactions"],
        "summary": _summarise(state["transactions"]),
        "budget": state["budget_result"]["budget"],
        "goal_plan": state["goal"],
        "findings": state["findings"],
        "lessons": state["lessons"],
        "monthly_income": state["monthly_income"],
    }
    verification = verifier_agent(result)
    return {
        "result": result,
        "verification": verification,
        "trace": state["trace"] + [{
            "agent": "Verification Agent",
            "status": "Passed",
            "note": "Checked totals, required fields and budget allocations.",
        }],
    }


def _run_with_langgraph(state: MoneyState) -> MoneyState:
    """Build and execute the seven-node LangGraph workflow."""
    from langgraph.graph import END, StateGraph

    graph = StateGraph(MoneyState)
    graph.add_node("supervisor", _supervisor)
    graph.add_node("categorisation", _categorise)
    graph.add_node("budget_planner", _plan_budget)
    graph.add_node("savings_goal_planner", _plan_goal)
    graph.add_node("risk_detection", _risk)
    graph.add_node("financial_education", _educate)
    graph.add_node("verification", _verify)
    graph.set_entry_point("supervisor")
    graph.add_edge("supervisor", "categorisation")
    graph.add_edge("categorisation", "budget_planner")
    graph.add_edge("budget_planner", "savings_goal_planner")
    graph.add_edge("savings_goal_planner", "risk_detection")
    graph.add_edge("risk_detection", "financial_education")
    graph.add_edge("financial_education", "verification")
    graph.add_edge("verification", END)
    return graph.compile().invoke(state)


def _langgraph_available() -> bool:
    try:
        import langgraph.graph  # noqa: F401
    except ImportError:
        return False
    return True


def _run_sequential(state: MoneyState) -> MoneyState:
    """Run the same seven nodes in order when LangGraph is not installed."""
    for agent in (
        _supervisor,
        _categorise,
        _plan_budget,
        _plan_goal,
        _risk,
        _educate,
        _verify,
    ):
        state.update(agent(state))
    return state


def run_moneymentor(
    transactions: pd.DataFrame,
    monthly_income: float,
    savings_target: float,
    emergency_months: int,
    debt_payment: float,
) -> dict[str, Any]:
    """Validate inputs, run the seven agents, and return a report-ready result."""
    required = {"date", "description", "amount", "category", "type"}
    if not isinstance(transactions, pd.DataFrame) or not required.issubset(transactions.columns):
        raise ValueError("Transactions must be normalized and include date, description, amount, category and type.")
    if not transactions.empty and not pd.api.types.is_datetime64_any_dtype(transactions["date"]):
        raise ValueError("Transaction dates must be parsed before analysis.")

    values = {
        "monthly_income": monthly_income,
        "savings_target": savings_target,
        "debt_payment": debt_payment,
    }
    for name, value in values.items():
        try:
            numeric_value = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name.replace('_', ' ').capitalize()} must be a non-negative number.") from exc
        if not math.isfinite(numeric_value) or numeric_value < 0:
            raise ValueError(f"{name.replace('_', ' ').capitalize()} must be a non-negative number.")
        values[name] = numeric_value
    if isinstance(emergency_months, bool) or not isinstance(emergency_months, int) or emergency_months < 1:
        raise ValueError("Emergency fund months must be a positive whole number.")
    if not transactions.empty and not transactions["amount"].map(
        lambda value: math.isfinite(float(value)) if pd.notna(value) else False
    ).all():
        raise ValueError("Transaction amounts must be finite numbers.")

    state: MoneyState = {
        "transactions": transactions.copy(),
        "monthly_income": values["monthly_income"],
        "savings_target": values["savings_target"],
        "emergency_months": emergency_months,
        "debt_payment": values["debt_payment"],
        "trace": [],
    }
    if _langgraph_available():
        final_state = _run_with_langgraph(state)
        engine = "LangGraph"
    else:
        final_state = _run_sequential(state)
        engine = "sequential fallback"

    result = final_state["result"]
    result["agent_trace"] = final_state["trace"]
    result["verification"] = final_state["verification"]
    result["engine"] = engine
    result["text_report"] = make_text_report(result)
    return result


def make_text_report(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "MONEYMENTOR FINANCIAL WELLBEING SUMMARY",
        "=" * 42,
        f"Income in uploaded statement: Rs {summary['income']:,.2f}",
        f"Expenses in uploaded statement: Rs {summary['expenses']:,.2f}",
        f"Net cash flow: Rs {summary['net']:,.2f}",
        f"Statement savings rate: {summary['savings_rate']:.1f}%",
        "",
        "FINDINGS",
    ]
    for finding in result["findings"]:
        lines.append(f"- [{finding['severity']}] {finding['title']}: {finding['detail']}")
    lines.extend([
        "",
        "VERIFICATION",
        result["verification"],
        "",
        "Educational tool only. Not investment, tax, legal or credit advice.",
    ])
    return "\n".join(lines)
