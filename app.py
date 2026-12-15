import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from moneymentor.pipeline import run_moneymentor
from moneymentor.data import load_transactions, normalize_transactions
from moneymentor.reporting import monthly_summary, category_summary

st.set_page_config(page_title="MoneyMentor", page_icon="💰", layout="wide")
st.title("💰 MoneyMentor")
st.caption("Your budgeting and financial-wellbeing coach — educational guidance, not investment advice.")

with st.sidebar:
    st.header("Get started")
    st.write("Upload a bank statement in CSV format, or explore the included sample data.")
    uploaded = st.file_uploader("Bank statement (.csv)", type=["csv"])
    use_sample = st.checkbox("Use sample transactions", value=uploaded is None)
    st.divider()
    st.subheader("Your monthly plan")
    monthly_income = st.number_input("Monthly take-home income (₹)", min_value=0, value=30000, step=1000)
    savings_target = st.number_input("Monthly savings target (₹)", min_value=0, value=5000, step=500)
    emergency_months = st.slider("Emergency fund target (months of essential expenses)", 1, 12, 6)
    debt_payment = st.number_input("Monthly debt/EMI payments (₹)", min_value=0, value=0, step=500)
    st.caption("Use approximate figures if you prefer. Do not upload account numbers or other sensitive identifiers.")

try:
    if uploaded is not None:
        raw = pd.read_csv(uploaded)
        transactions = normalize_transactions(raw)
        rejected_rows = len(raw) - len(transactions)
        source_label = uploaded.name
    elif use_sample:
        transactions = load_transactions(Path(__file__).parent / "data" / "sample_transactions.csv")
        rejected_rows = 0
        source_label = "Sample dataset"
    else:
        st.info("Upload a CSV or select the sample dataset in the sidebar.")
        st.stop()
except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError, ValueError, OSError) as exc:
    st.error(f"Could not read the transaction file: {exc}")
    st.info("Required columns: date, description, amount. Positive amounts are income; negative amounts are expenses.")
    st.stop()

if transactions.empty:
    st.warning("No transactions were found.")
    st.stop()

st.success(f"Loaded {len(transactions)} transactions from {source_label}.")
if rejected_rows:
    st.warning(f"{rejected_rows} row(s) with missing or invalid dates or amounts were excluded.")
with st.expander("Preview transactions"):
    st.dataframe(transactions, use_container_width=True, hide_index=True)

if st.button("Analyse my finances", type="primary", use_container_width=True):
    with st.spinner("MoneyMentor agents are analysing your transactions..."):
        result = run_moneymentor(
            transactions=transactions,
            monthly_income=float(monthly_income),
            savings_target=float(savings_target),
            emergency_months=int(emergency_months),
            debt_payment=float(debt_payment),
        )
    st.session_state["result"] = result

result = st.session_state.get("result")
if result:
    summary = result["summary"]
    st.divider()
    st.subheader("Your financial snapshot")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Income in statement", f"₹{summary['income']:,.0f}")
    c2.metric("Expenses in statement", f"₹{summary['expenses']:,.0f}")
    c3.metric("Net cash flow", f"₹{summary['net']:,.0f}")
    c4.metric("Savings rate", f"{summary['savings_rate']:.1f}%")

    left, right = st.columns(2)
    with left:
        st.markdown("#### Spending by category")
        cats = category_summary(result["transactions"])
        if not cats.empty:
            fig = px.pie(cats, names="category", values="amount", hole=0.45)
            st.plotly_chart(fig, use_container_width=True)
    with right:
        st.markdown("#### Monthly cash flow")
        monthly = monthly_summary(result["transactions"])
        if not monthly.empty:
            fig = px.bar(monthly, x="month", y=["income", "expenses"], barmode="group")
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Recommended monthly budget")
    budget = pd.DataFrame(result["budget"])
    st.dataframe(budget, use_container_width=True, hide_index=True)
    st.caption("This is a starting allocation. Adjust it to your actual obligations and local cost of living.")

    st.subheader("Agent findings")
    for finding in result["findings"]:
        with st.expander(f"{finding['title']} · {finding['severity']}"):
            st.write(finding["detail"])
            if finding.get("action"):
                st.write("**Suggested next step:** " + finding["action"])

    st.subheader("Savings and emergency-fund plan")
    goal = result["goal_plan"]
    st.write(goal["message"])
    if goal["target"] > 0:
        st.progress(goal["monthly_progress"])
    st.caption(goal["progress_label"])

    st.subheader("Financial learning")
    for item in result["lessons"]:
        st.markdown(f"- **{item['topic']}** — {item['explanation']}")

    st.subheader("Agent execution and verification")
    st.caption(f"Workflow engine: {result['engine']}. Agents use deterministic rules; they are not autonomous LLM agents.")
    for step in result["agent_trace"]:
        st.markdown(f"- **{step['agent']}**: {step['status']} — {step['note']}")
    st.info(result["verification"])

    st.download_button(
        "Download analysis report (CSV)",
        data=result["transactions"].to_csv(index=False).encode("utf-8"),
        file_name="moneymentor_categorised_transactions.csv",
        mime="text/csv",
    )
    report_text = result["text_report"]
    st.download_button(
        "Download summary report (TXT)",
        data=report_text,
        file_name="moneymentor_report.txt",
        mime="text/plain",
    )

st.divider()
st.caption("Privacy: this demo processes uploaded data in the running app session. Avoid uploading credentials, full card numbers, account numbers, or other unnecessary personal information.")
