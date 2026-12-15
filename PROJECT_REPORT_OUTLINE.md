# MoneyMentor — Project Report Outline

## 1. Introduction
MoneyMentor is an educational financial-wellbeing application that analyses user-provided transaction CSV files and gives transparent budgeting estimates. Its seven cooperating software agents use deterministic rules; they are not autonomous LLM agents.

## 2. Problem Statement
Students and first-time earners may find it difficult to understand spending patterns, plan monthly budgets, build emergency savings, and identify recurring costs.

## 3. Objectives
- Validate and categorise statement transactions.
- Summarise income, expenses, cash flow, savings rate, and monthly spending.
- Suggest budget envelopes based on user-entered monthly plans.
- Estimate an emergency-fund target from observed essential expenses.
- Flag patterns for human review and explain basic financial concepts.
- Verify calculation consistency and provide downloadable reports.

## 4. System Architecture
The local demonstration is implemented in Streamlit. The deployable application has a responsive Next.js and React frontend and a FastAPI backend that reuses the Python financial-analysis modules. Vercel Services composes the frontend and backend into one deployment. LangGraph coordinates seven structured agent nodes, with a sequential fallback.

## 5. Agent Responsibilities
1. Supervisor Agent — validates and coordinates workflow execution.
2. Transaction Categorisation Agent — reports transaction category totals.
3. Budget Planner Agent — creates monthly budget envelopes.
4. Savings Goal Planner Agent — estimates an emergency-fund target.
5. Risk Detection Agent — flags repeated payments, debt burden, and expenses above stated monthly income.
6. Financial Education Agent — selects foundational financial-literacy explanations.
7. Verification Agent — checks calculated totals, output fields, and budget bounds.

Supporting modules parse CSV inputs, prepare monthly/category summaries, expose API routes, and render Streamlit and Next.js interfaces.

## 6. Tools and Technologies
Python 3.11+, Streamlit, FastAPI, Pandas, Plotly, LangGraph, Next.js, React, Recharts, Vercel Services, and Pytest.

## 7. Testing
The automated tests cover CSV validation/import, ISO and day-first dates, mixed/invalid/missing dates, categorisation, financial totals, monthly/category summaries, budget allocation, emergency-fund estimates, repeated-payment detection, debt warnings, empty data, LangGraph execution, sequential fallback, verifier rejection, API validation, and report downloads. Include only measured test output and screenshots in the final submission.

## 8. Limitations
- Categorisation uses keyword rules; unknown merchants may be assigned to `Other`.
- Emergency-fund planning estimates essential monthly spending from the submitted statement and does not know the user's savings balance or whether statement coverage is complete.
- Repeated monthly charges are review signals; they do not prove that a charge is a subscription.
- The project does not connect to bank APIs or persist accounts or transaction records.
- MoneyMentor is an educational budgeting tool, not professional financial advice.

## 9. Future Enhancements
After privacy and security design review: consent-based bank-data connectivity, secure user accounts, multilingual explanations, improved categorisation evaluation, and additional monitoring. The Vercel configuration is prepared, but a production deployment must be built and live-tested before claiming production availability.
