import pandas as pd


def monthly_summary(tx):
    if tx.empty:
        return pd.DataFrame(columns=["month", "income", "expenses"])
    if not pd.api.types.is_datetime64_any_dtype(tx["date"]):
        raise ValueError("Transaction dates must be parsed before creating a monthly summary.")
    work = tx.copy()
    work["month"] = work.date.dt.to_period("M").astype(str)
    inc = work[work.amount > 0].groupby("month").amount.sum().rename("income")
    exp = -work[work.amount < 0].groupby("month").amount.sum().rename("expenses")
    return pd.concat([inc, exp], axis=1).fillna(0).reset_index()


def category_summary(tx):
    work = tx[tx.amount < 0].copy()
    if work.empty:
        return pd.DataFrame(columns=["category", "amount"])
    return work.groupby("category").amount.apply(lambda s: -s.sum()).reset_index(name="amount").sort_values("amount", ascending=False)
