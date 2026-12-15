from fastapi.testclient import TestClient

from api.index import app


client = TestClient(app)
FORM = {
    "monthly_income": "30000",
    "savings_target": "5000",
    "emergency_months": "6",
    "debt_payment": "0",
}
CSV = (
    "date,description,amount\n"
    "2026-11-01,Salary,30000\n"
    "2026-11-02,Hostel rent,-6500\n"
)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_analysis_api_returns_financial_summary_and_agent_trace():
    response = client.post(
        "/analyze",
        data=FORM,
        files={"file": ("statement.csv", CSV, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["summary"]["income"] == 30000
    assert data["summary"]["expenses"] == 6500
    assert data["transactions"][0]["date"] == "2026-11-01"
    assert len(data["agent_trace"]) == 7
    assert data["verification"].startswith("Verified:")


def test_empty_csv_and_missing_columns_return_clear_client_errors():
    empty = client.post(
        "/analyze",
        data=FORM,
        files={"file": ("empty.csv", "", "text/csv")},
    )
    missing_columns = client.post(
        "/analyze",
        data=FORM,
        files={"file": ("bad.csv", "date,amount\n2026-11-01,-5\n", "text/csv")},
    )

    assert empty.status_code == 400
    assert missing_columns.status_code == 422
    assert "Missing required columns" in missing_columns.json()["detail"]


def test_analysis_rejects_csv_without_usable_rows():
    response = client.post(
        "/analyze",
        data=FORM,
        files={"file": ("invalid.csv", "date,description,amount\nno-date,test,no-amount\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "No usable transactions" in response.json()["detail"]


def test_report_endpoints_download_csv_and_text():
    csv_response = client.post(
        "/report/csv",
        data=FORM,
        files={"file": ("statement.csv", CSV, "text/csv")},
    )
    text_response = client.post(
        "/report/txt",
        data=FORM,
        files={"file": ("statement.csv", CSV, "text/csv")},
    )

    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "2026-11-01" in csv_response.text
    assert text_response.status_code == 200
    assert "MONEYMENTOR FINANCIAL WELLBEING SUMMARY" in text_response.text
