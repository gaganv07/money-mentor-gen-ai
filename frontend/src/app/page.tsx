"use client";

import { ChangeEvent, FormEvent, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

type Transaction = {
  date: string;
  description: string;
  amount: number;
  amount_abs: number;
  category: string;
  type: string;
};

type Analysis = {
  transactions: Transaction[];
  summary: { income: number; expenses: number; net: number; savings_rate: number };
  budget: { category: string; target_amount: number; share: string }[];
  goal_plan: {
    target: number;
    monthly_essential_estimate: number | null;
    months_in_statement: number;
    monthly_progress: number;
    months_to_target: number | null;
    message: string;
    progress_label: string;
  };
  findings: { title: string; severity: string; detail: string; action?: string }[];
  lessons: { topic: string; explanation: string }[];
  agent_trace: { agent: string; status: string; note: string }[];
  verification: string;
  engine: string;
  input_warning: string | null;
  monthly_summary: { month: string; income: number; expenses: number }[];
  category_summary: { category: string; amount: number }[];
};

const chartColors = ["#287d61", "#e9a23b", "#5a78b8", "#a274ba", "#42a9a0", "#dd755e", "#8b9b5b"];
const apiBase = (process.env.NEXT_PUBLIC_API_BASE_URL || "/api").replace(/\/$/, "");
const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

function amount(value: number) {
  return currency.format(value);
}

function formData(file: File, income: number, savings: number, months: number, debt: number) {
  const data = new FormData();
  data.append("file", file);
  data.append("monthly_income", String(income));
  data.append("savings_target", String(savings));
  data.append("emergency_months", String(months));
  data.append("debt_payment", String(debt));
  return data;
}

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [income, setIncome] = useState(30000);
  const [savings, setSavings] = useState(5000);
  const [months, setMonths] = useState(6);
  const [debt, setDebt] = useState(0);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [downloadBusy, setDownloadBusy] = useState(false);

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    setFile(event.target.files?.[0] ?? null);
    setError("");
    setAnalysis(null);
  }

  async function analyse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setError("Choose a CSV statement before analysing.");
      return;
    }

    setLoading(true);
    setError("");
    setAnalysis(null);
    try {
      const response = await fetch(`${apiBase}/analyze`, {
        method: "POST",
        body: formData(file, income, savings, months, debt),
      });
      if (!response.ok) {
        const contentType = response.headers.get("content-type") ?? "";
        const body = contentType.includes("application/json") ? await response.json() : null;
        throw new Error(body?.detail ?? "Could not analyse this statement. Check the CSV and try again.");
      }
      setAnalysis(await response.json() as Analysis);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The analysis request failed.");
    } finally {
      setLoading(false);
    }
  }

  async function download(format: "csv" | "txt") {
    if (!file) return;
    setDownloadBusy(true);
    setError("");
    try {
      const response = await fetch(`${apiBase}/report/${format}`, {
        method: "POST",
        body: formData(file, income, savings, months, debt),
      });
      if (!response.ok) {
        const contentType = response.headers.get("content-type") ?? "";
        const body = contentType.includes("application/json") ? await response.json() : null;
        throw new Error(body?.detail ?? "The report could not be downloaded.");
      }
      const blob = await response.blob();
      const href = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = href;
      link.download = format === "csv" ? "moneymentor_transactions.csv" : "moneymentor_report.txt";
      link.click();
      URL.revokeObjectURL(href);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The report download failed.");
    } finally {
      setDownloadBusy(false);
    }
  }

  const summary = analysis?.summary;
  const essentialsProgress = analysis?.goal_plan.target
    ? Math.min(analysis.goal_plan.monthly_progress * 100, 100)
    : 0;

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" aria-label="MoneyMentor home">
          <span className="brand-mark">M</span>
          <span>money<span className="brand-light">mentor</span></span>
        </a>
        <div className="sidebar-intro">
          <span className="eyebrow">YOUR FINANCIAL WELLBEING</span>
          <h1>Make your money feel more manageable.</h1>
          <p>Understand your spending, make a plan, and choose what works for you.</p>
        </div>

        <form className="setup-form" onSubmit={analyse}>
          <label className="field-label" htmlFor="statement">Transaction statement</label>
          <label className="upload-box" htmlFor="statement">
            <span className="upload-icon" aria-hidden="true">↑</span>
            <strong>{file ? file.name : "Choose a CSV file"}</strong>
            <span>{file ? `${(file.size / 1024).toFixed(1)} KB · ready to analyse` : "CSV up to 5 MB · date, description, amount"}</span>
          </label>
          <input id="statement" type="file" accept=".csv,text/csv" onChange={chooseFile} />
          <p className="privacy-note">Your statement is processed for this request only. Avoid account or card numbers.</p>

          <div className="form-divider" />
          <p className="field-label">Your monthly plan</p>
          <label className="input-label" htmlFor="income">Take-home income <span>₹</span></label>
          <input id="income" type="number" min="0" step="500" value={income} onChange={(event) => setIncome(Number(event.target.value))} />
          <label className="input-label" htmlFor="savings">Savings contribution <span>₹</span></label>
          <input id="savings" type="number" min="0" step="500" value={savings} onChange={(event) => setSavings(Number(event.target.value))} />
          <label className="input-label" htmlFor="debt">Monthly debt / EMI <span>₹</span></label>
          <input id="debt" type="number" min="0" step="500" value={debt} onChange={(event) => setDebt(Number(event.target.value))} />
          <label className="input-label" htmlFor="months">Emergency fund horizon <span>{months} months</span></label>
          <input id="months" type="range" min="1" max="12" value={months} onChange={(event) => setMonths(Number(event.target.value))} />

          <button className="primary-button" type="submit" disabled={loading || !file}>
            {loading ? <><span className="spinner" /> Analysing your statement…</> : <>Analyse my finances <span aria-hidden="true">→</span></>}
          </button>
        </form>

        <div className="sidebar-foot">
          <span className="privacy-lock" aria-hidden="true">●</span>
          <span>Private by design<br /><small>No account or statement storage</small></span>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <span className="eyebrow">MONEYMENTOR / OVERVIEW</span>
            <p>Educational budgeting assistance, not professional financial advice.</p>
          </div>
          <span className="status-pill"><span /> RULE-BASED ANALYSIS</span>
        </header>

        {!analysis && !loading && (
          <section className="welcome-panel">
            <div className="welcome-orbit" aria-hidden="true"><span>₹</span></div>
            <span className="eyebrow">A CLEARER VIEW STARTS HERE</span>
            <h2>Your statement, turned into a plan you can review.</h2>
            <p>Upload a CSV to see income and spending totals, monthly patterns, budget envelopes, savings estimates, and transaction-level review flags.</p>
            <div className="welcome-steps">
              <span><b>01</b> Upload your CSV</span>
              <span><b>02</b> Review the analysis</span>
              <span><b>03</b> Download your report</span>
            </div>
          </section>
        )}

        {loading && <div className="loading-panel" role="status">Reviewing categories, monthly totals, goals and risk signals…</div>}
        {error && <div className="alert alert-error" role="alert"><strong>Something needs attention</strong><span>{error}</span></div>}

        {analysis && summary && (
          <div className="dashboard">
            <div className="section-heading">
              <div>
                <span className="eyebrow">YOUR MONEY AT A GLANCE</span>
                <h2>Financial snapshot</h2>
                <p>{analysis.transactions.length} transactions analysed · totals reflect the uploaded statement period</p>
              </div>
              <div className="download-actions">
                <button className="secondary-button" onClick={() => download("csv")} disabled={downloadBusy}>↓ Categorised CSV</button>
                <button className="secondary-button" onClick={() => download("txt")} disabled={downloadBusy}>↓ Summary report</button>
              </div>
            </div>
            {analysis.input_warning && <div className="alert alert-warning">{analysis.input_warning}</div>}

            <div className="metric-grid">
              <article className="metric-card"><span>Statement income</span><strong>{amount(summary.income)}</strong><small>Credits in this statement</small><i className="metric-glyph income-glyph">↗</i></article>
              <article className="metric-card"><span>Statement expenses</span><strong>{amount(summary.expenses)}</strong><small>Debits in this statement</small><i className="metric-glyph expense-glyph">↘</i></article>
              <article className="metric-card"><span>Net cash flow</span><strong className={summary.net < 0 ? "negative" : ""}>{amount(summary.net)}</strong><small>Income less expenses</small><i className="metric-glyph flow-glyph">≈</i></article>
              <article className="metric-card"><span>Statement savings rate</span><strong>{summary.savings_rate.toFixed(1)}%</strong><small>Net cash flow ÷ statement income</small><i className="metric-glyph rate-glyph">%</i></article>
            </div>

            <div className="chart-grid">
              <article className="panel chart-panel">
                <div className="panel-title"><div><span className="eyebrow">WHERE IT WENT</span><h3>Spending by category</h3></div><span className="panel-badge">EXPENSES</span></div>
                {analysis.category_summary.length ? (
                  <div className="chart-content">
                    <div className="donut-wrap">
                      <ResponsiveContainer width="100%" height={220}>
                        <PieChart>
                          <Pie data={analysis.category_summary} dataKey="amount" nameKey="category" innerRadius={66} outerRadius={92} paddingAngle={3} stroke="none">
                            {analysis.category_summary.map((item, index) => <Cell key={item.category} fill={chartColors[index % chartColors.length]} />)}
                          </Pie>
                          <Tooltip formatter={(value) => amount(Number(value))} />
                        </PieChart>
                      </ResponsiveContainer>
                      <div className="donut-center"><small>SPENT</small><strong>{amount(summary.expenses)}</strong></div>
                    </div>
                    <div className="legend-list">
                      {analysis.category_summary.slice(0, 7).map((item, index) => (
                        <div className="legend-row" key={item.category}><i style={{ backgroundColor: chartColors[index % chartColors.length] }} /><span>{item.category}</span><b>{amount(item.amount)}</b></div>
                      ))}
                    </div>
                  </div>
                ) : <p className="empty-chart">No expenses were found in this statement.</p>}
              </article>
              <article className="panel chart-panel">
                <div className="panel-title"><div><span className="eyebrow">MONTHLY PATTERN</span><h3>Income &amp; expenses</h3></div><span className="panel-badge">BY MONTH</span></div>
                {analysis.monthly_summary.length ? (
                  <ResponsiveContainer width="100%" height={250}>
                    <BarChart data={analysis.monthly_summary} margin={{ top: 16, right: 12, left: 2, bottom: 4 }}>
                      <CartesianGrid stroke="#edf0eb" vertical={false} />
                      <XAxis dataKey="month" tickLine={false} axisLine={false} tick={{ fill: "#777f79", fontSize: 11 }} />
                      <YAxis tickLine={false} axisLine={false} tick={{ fill: "#777f79", fontSize: 11 }} tickFormatter={(value: number) => `₹${value / 1000}k`} />
                      <Tooltip formatter={(value) => amount(Number(value))} />
                      <Bar dataKey="income" name="Income" fill="#287d61" radius={[5, 5, 0, 0]} />
                      <Bar dataKey="expenses" name="Expenses" fill="#e9a23b" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : <p className="empty-chart">Monthly totals will appear after analysis.</p>}
              </article>
            </div>

            <div className="lower-grid">
              <article className="panel">
                <div className="panel-title"><div><span className="eyebrow">A STARTING POINT</span><h3>Recommended monthly budget</h3></div></div>
                <div className="table-wrap">
                  <table><thead><tr><th>ENVELOPE</th><th>SHARE</th><th>MONTHLY TARGET</th></tr></thead>
                    <tbody>{analysis.budget.map((row) => <tr key={row.category}><td>{row.category}</td><td>{row.share}</td><td>{amount(row.target_amount)}</td></tr>)}</tbody>
                  </table>
                </div>
                <p className="panel-footnote">Targets start with your savings and debt plans, then allocate the remainder. Adjust for actual obligations and local costs.</p>
              </article>
              <article className="panel goal-panel">
                <div className="panel-title"><div><span className="eyebrow">BUILD A BUFFER</span><h3>Emergency-fund estimate</h3></div><span className="goal-icon">✳</span></div>
                <strong className="goal-amount">{analysis.goal_plan.target ? amount(analysis.goal_plan.target) : "Not available"}</strong>
                <p>{analysis.goal_plan.message}</p>
                {analysis.goal_plan.target > 0 && <div className="progress-track"><span style={{ width: `${essentialsProgress}%` }} /></div>}
                <small className="goal-note">{analysis.goal_plan.progress_label}</small>
                {analysis.goal_plan.months_to_target !== null && <div className="goal-duration">At the planned contribution: <b>about {analysis.goal_plan.months_to_target} months</b></div>}
              </article>
            </div>

            <div className="lower-grid">
              <article className="panel">
                <div className="panel-title"><div><span className="eyebrow">REVIEW, DON’T ASSUME</span><h3>Risk &amp; recurring-payment checks</h3></div></div>
                <div className="finding-list">
                  {analysis.findings.map((item, index) => <div className={`finding finding-${item.severity.toLowerCase()}`} key={`${item.title}-${index}`}>
                    <span className="finding-dot" />
                    <div><div className="finding-heading"><strong>{item.title}</strong><span>{item.severity}</span></div><p>{item.detail}</p>{item.action && <small>Next step: {item.action}</small>}</div>
                  </div>)}
                </div>
              </article>
              <article className="panel">
                <div className="panel-title"><div><span className="eyebrow">LEARN AS YOU GO</span><h3>Financial learning</h3></div></div>
                <div className="lesson-list">{analysis.lessons.map((lesson) => <div className="lesson" key={lesson.topic}><span>↗</span><div><strong>{lesson.topic}</strong><p>{lesson.explanation}</p></div></div>)}</div>
              </article>
            </div>

            <article className="panel activity-panel">
              <div className="panel-title"><div><span className="eyebrow">TRANSPARENT &amp; REVIEWABLE</span><h3>Agent activity &amp; verification</h3></div><span className="engine-pill">{analysis.engine}</span></div>
              <div className="agent-grid">{analysis.agent_trace.map((step) => <div className="agent-step" key={step.agent}><span className={step.status === "Passed" ? "agent-check verified" : "agent-check"}>{step.status === "Passed" ? "✓" : "·"}</span><div><strong>{step.agent}</strong><p>{step.note}</p></div></div>)}</div>
              <div className="verification-note"><span>✓</span><p>{analysis.verification}</p></div>
            </article>

            <article className="panel transactions-panel">
              <div className="panel-title"><div><span className="eyebrow">YOUR DATA, MADE CLEAR</span><h3>Transaction review</h3></div><span className="panel-badge">{analysis.transactions.length} ROWS</span></div>
              <div className="table-wrap">
                <table><thead><tr><th>DATE</th><th>DESCRIPTION</th><th>CATEGORY</th><th>TYPE</th><th>AMOUNT</th></tr></thead>
                  <tbody>{analysis.transactions.map((transaction, index) => <tr key={`${transaction.date}-${index}`}><td>{transaction.date}</td><td>{transaction.description}</td><td><span className="category-chip">{transaction.category}</span></td><td>{transaction.type}</td><td className={transaction.amount < 0 ? "negative" : "positive"}>{amount(transaction.amount)}</td></tr>)}</tbody>
                </table>
              </div>
            </article>
          </div>
        )}
        <footer className="page-footer">MoneyMentor uses deterministic rules, not autonomous financial AI. Estimates are educational, based on the provided statement, and are not professional financial advice.</footer>
      </section>
    </main>
  );
}
