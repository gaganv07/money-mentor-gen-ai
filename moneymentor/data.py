from pathlib import Path
from datetime import date, datetime
import math
import re
import pandas as pd

REQUIRED = {"date", "description", "amount"}

def normalize_transactions(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["date", "description", "amount", "category", "type", "amount_abs"])
    work = df.copy()
    work.columns = [str(c).strip().lower() for c in work.columns]
    # Accept common statement column aliases.
    aliases = {
        "transaction date": "date", "txn date": "date", "value date": "date",
        "narration": "description", "details": "description", "merchant": "description",
        "debit/credit": "amount", "transaction amount": "amount", "amt": "amount",
    }
    work = work.rename(columns={c: aliases.get(c, c) for c in work.columns})
    if work.columns.duplicated().any():
        raise ValueError("Duplicate column names after applying supported aliases.")
    missing = REQUIRED - set(work.columns)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
    work = work[["date", "description", "amount"]].copy()
    work["date"] = work["date"].map(_parse_transaction_date)
    work["description"] = (
        work["description"].fillna("Unknown transaction").astype(str).str.strip()
        .replace("", "Unknown transaction")
    )
    # Statement exports vary: this demo expects positive income and negative expenses.
    work["amount"] = pd.to_numeric(
        work["amount"].astype(str).str.replace(",", "", regex=False).str.replace("₹", "", regex=False).str.strip(),
        errors="coerce"
    )
    valid_amounts = work["amount"].map(lambda value: math.isfinite(value) if pd.notna(value) else False)
    work = work.loc[work["date"].notna() & valid_amounts].copy()
    work["category"] = work["description"].apply(categorise_description)
    work["type"] = work["amount"].apply(lambda x: "Income" if x > 0 else ("Expense" if x < 0 else "Transfer/Zero"))
    work["amount_abs"] = work["amount"].abs()
    return work.sort_values("date").reset_index(drop=True)


def _parse_transaction_date(value):
    if pd.isna(value) or (isinstance(value, str) and not value.strip()):
        return pd.NaT
    if isinstance(value, (pd.Timestamp, datetime, date)):
        timestamp = pd.Timestamp(value)
        return timestamp.tz_localize(None) if timestamp.tz is not None else timestamp

    text = str(value).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])", text):
        parsed = pd.to_datetime(text, errors="coerce", format="ISO8601")
    else:
        parsed = pd.to_datetime(text, errors="coerce", dayfirst=True)
    if isinstance(parsed, pd.Timestamp) and parsed.tz is not None:
        return parsed.tz_localize(None)
    return parsed


def categorise_description(description: str) -> str:
    text = description.lower()
    rules = {
        "Housing": ["rent", "hostel", "pg", "maintenance"],
        "Food & Groceries": ["swiggy", "zomato", "restaurant", "cafe", "grocery", "supermarket", "food"],
        "Transport": ["uber", "ola", "metro", "fuel", "petrol", "bus", "train", "rapido"],
        "Utilities": ["electricity", "water bill", "internet", "broadband", "mobile recharge", "gas bill"],
        "Shopping": ["amazon", "flipkart", "myntra", "shopping", "store"],
        "Entertainment": ["netflix", "spotify", "prime video", "movie", "cinema", "steam"],
        "Healthcare": ["pharmacy", "hospital", "clinic", "medical", "doctor"],
        "Education": ["course", "college", "university", "books", "udemy", "coursera"],
        "Debt & EMI": ["emi", "loan", "credit card payment", "interest"],
        "Income": ["salary", "stipend", "freelance", "refund", "interest received"],
    }
    for category, keywords in rules.items():
        if any(
            word in text if " " in word else re.search(rf"\b{re.escape(word)}\b", text)
            for word in keywords
        ):
            return category
    return "Other"

def load_transactions(path: Path) -> pd.DataFrame:
    return normalize_transactions(pd.read_csv(path))
