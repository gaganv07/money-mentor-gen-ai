import pandas as pd
from moneymentor.data import normalize_transactions, categorise_description

def test_normalize_transactions():
    df = pd.DataFrame({"date": ["2026-01-01"], "description": ["Salary credit"], "amount": [1000]})
    out = normalize_transactions(df)
    assert len(out) == 1
    assert out.iloc[0]["type"] == "Income"
    assert out.iloc[0]["category"] == "Income"

def test_categorise():
    assert categorise_description("Netflix monthly subscription") == "Entertainment"
