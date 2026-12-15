# MoneyMentor

MoneyMentor is a financial-wellbeing budgeting project. It analyses a user-provided transaction CSV, summarises income and spending, drafts a monthly budget, estimates an emergency-fund target from observed essential spending, and flags patterns for the user to review.

> **Educational use only.** MoneyMentor is not professional financial, investment, tax, legal, credit, or debt advice. It does not recommend investments or sell financial products. Review every estimate before using it.

## Features

- CSV upload and validation; common bank-statement column aliases are supported.
- Transaction categorisation, statement income/expense totals, net cash flow, savings rate, monthly summaries, and category totals.
- Monthly budget envelopes that account for the user's stated savings and debt plans.
- An illustrative emergency-fund estimate based on essential transactions and the calendar-month coverage of the uploaded statement.
- Recurring-payment review signals, debt-payment burden checks, and financial-literacy explanations.
- Seven distinct software agents coordinated by LangGraph, with a transparent sequential fallback.
- Verification of financial totals and budget allocations.
- Categorised CSV and text report downloads.
- Streamlit local demo and a Next.js + FastAPI Vercel Services deployment configuration.

Categorisation, risk checks, education, and planning are deterministic rules. These are cooperating software agents, not autonomous LLM agents; the app does not require an API key and does not generate fictional AI outputs.

## Architecture

```text
MoneyMentor_Project/
├── app.py                         # Streamlit local demonstration
├── api/
│   └── index.py                   # FastAPI API and report downloads
├── moneymentor/
│   ├── data.py                    # CSV validation, date parsing, categorisation
│   ├── agents.py                  # Seven deterministic agent responsibilities
│   ├── pipeline.py                # LangGraph workflow and sequential fallback
│   └── reporting.py               # Monthly and category summaries
├── frontend/
│   └── src/app/                   # Next.js responsive dashboard
├── tests/
├── requirements.txt
├── vercel.json                    # Frontend/backend Vercel Services routing
└── pyproject.toml
```

### Agent responsibilities

1. **Supervisor Agent** — starts and coordinates the request.
2. **Transaction Categorisation Agent** — reports category totals.
3. **Budget Planner Agent** — creates monthly budget envelopes.
4. **Savings Goal Planner Agent** — estimates an emergency-fund target.
5. **Risk Detection Agent** — flags repeated payments, debt burden, and monthly expenses above stated income.
6. **Financial Education Agent** — selects relevant foundational lessons.
7. **Verification Agent** — independently checks transaction totals, result fields, and budget bounds.

The workflow state is structured. LangGraph runs the seven nodes when available; the same seven functions run sequentially if LangGraph cannot be imported. The UI shows the agent trace and identifies the workflow engine used.

## Requirements

- Python 3.11+ for the local app (Python 3.11 recommended).
- Node.js 20.9+ and npm for the Next.js frontend.
- Vercel account and CLI for deployment. Vercel Services is currently a Beta feature; availability and limits may change.

## Run locally

### Streamlit demonstration

From the project directory:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Use the sample statement from the sidebar or upload your own. The sample data is only a local demonstration dataset; the hosted frontend does not show hardcoded financial results.

### Next.js frontend and FastAPI backend

Install the Python dependencies as above. In one terminal, start the API:

```powershell
$env:FRONTEND_ORIGINS = "http://localhost:3000"
python -m uvicorn api.index:app --reload --port 8000
```

In another terminal:

```powershell
Set-Location frontend
Copy-Item .env.example .env.local
```

Set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in `frontend/.env.local`, then run:

```powershell
npm install
npm run dev
```

Open `http://localhost:3000`. For the deployed Vercel Services setup, leave `NEXT_PUBLIC_API_BASE_URL` unset: the frontend calls `/api` on the same origin.

The API provides:

- `GET /health`
- `POST /analyze` — multipart CSV and monthly planning inputs; returns analysis JSON.
- `POST /report/csv` and `POST /report/txt` — reanalyse the uploaded CSV and stream a download.
- `GET /docs` — interactive local API documentation.

## CSV format and input handling

The minimum required columns are `date`, `description`, and `amount`. Common aliases including `transaction date`, `txn date`, `value date`, `narration`, `details`, `merchant`, `transaction amount`, and `amt` are accepted.

| Column | Meaning | Example |
|---|---|---|
| `date` | Transaction date | `2026-11-01` or `02/11/2026` |
| `description` | Merchant or narration | `Grocery supermarket` |
| `amount` | Positive is income; negative is expense | `-450.00` |

ISO dates are parsed as year-month-day. Slash-separated dates are interpreted as day/month/year. Invalid dates and amounts are excluded; the UI/API reports excluded rows, and a file with no usable rows is rejected. Exact duplicate-looking rows are preserved because identical same-day purchases can be legitimate separate transactions. If your bank exports debits as positive values, reverse the signs before upload.

Do not upload account numbers, full card numbers, credentials, or other unnecessary identifiers. The API limits CSV uploads to 5 MB.

## Calculation notes and limitations

- Statement income is the sum of positive transaction amounts; expenses are the positive magnitude of negative amounts; net cash flow is income minus expenses.
- Statement savings rate is net cash flow divided by statement income; it is 0% when statement income is zero. It describes the uploaded period, not a verified personal savings rate.
- The monthly expense warning compares each represented calendar month's expenses with the user's stated monthly income rather than comparing multi-month totals with one month of income.
- The debt-payment warning uses a 30% of take-home income review threshold; it is a simple rule, not a universal affordability standard.
- Budget envelopes reserve the stated savings contribution and debt payment (bounded by take-home income), then allocate the remainder 70% to needs and 30% to wants. They are starting estimates, not personal recommendations.
- The emergency fund estimate averages transactions classified as essential over the statement's inclusive calendar-month span and multiplies that estimate by the chosen number of months. Partial statement coverage, miscategorisation, and irregular expenses can materially change the estimate. The app does not know the user's actual savings balance.
- Repeated payments require similar monthly totals in at least two separate calendar months. This is a review signal, not proof that a charge is a subscription.
- Rules can miscategorise novel or unclear merchant descriptions. Users should review all results.
- No bank connection, user account, database, or persistent transaction storage is implemented.

## Tests and checks

```powershell
python -m pytest -q
Set-Location frontend
npm run build
npm run lint
npm audit --omit=dev
```

Tests cover date formats and invalid inputs, CSV import, calculations, budget and savings estimates, repeated payments and debt warnings, empty data, agent workflow and fallback, verification, API validation, and report downloads.

## Deploy to Vercel

The existing Streamlit interface is suitable as a local demo but is not deployed unchanged. The Vercel setup uses:

- **Frontend service:** Next.js / React.
- **Backend service:** FastAPI serving the existing Python analysis and LangGraph modules.
- **Routing:** `/api/*` to FastAPI and all other routes to Next.js, in one deployment.

The service composition in `vercel.json` follows the Vercel Services configuration. Services is currently in Beta. Confirm it is available for the target Vercel team/plan before deploying.

1. Verify Python and frontend tests pass.
2. From the project root, link the project with `vercel link` or import the Git repository in Vercel. Keep the configured frontend and backend service roots.
3. Do not configure any API key; none is required by this deterministic version. If an external integration is added later, store its secret as an encrypted Vercel environment variable, never in source control.
4. Deploy a preview with `vercel deploy`, test `/`, `/api/health`, a CSV analysis, validation errors, and both report downloads.
5. Promote only after the preview has been verified, for example with `vercel deploy --prod`.

`FRONTEND_ORIGINS` is only needed when the API is deployed on a separate origin; same-deployment Services traffic is same-origin. For a separate frontend/API deployment, set it to the exact frontend origin(s), and configure `NEXT_PUBLIC_API_BASE_URL` to the API base URL.

## Repository hygiene

`.gitignore` excludes Python environments/caches, Node modules, Next.js/Vercel build output, and local environment files. `.env.example` files contain placeholders only. Do not commit uploaded bank statements, actual `.env` files, API keys, or credentials.
