"""Cleaning rules for the dirty cafe sales dataset.

Raw file problems found:
  * "ERROR", "UNKNOWN" and empty cells in almost every column
  * Quantity, Price Per Unit and Total Spent are linked (Total = Qty x Price),
    and every item has one fixed price, so many bad cells can be recovered.

Anything that cannot be recovered is kept as "Unknown" (text columns) or
left empty (numbers / dates), never guessed.
"""
import numpy as np
import pandas as pd

REQUIRED = [
    "Transaction ID", "Item", "Quantity", "Price Per Unit",
    "Total Spent", "Payment Method", "Location", "Transaction Date",
]
BAD_VALUES = {"", "ERROR", "UNKNOWN", "NAN", "N/A", "NA", "NONE", "NULL"}
NUMERIC = ["Quantity", "Price Per Unit", "Total Spent"]
TEXT = ["Item", "Payment Method", "Location"]
QUALITY_COLS = ["Item", "Quantity", "Price Per Unit", "Total Spent",
                "Payment Method", "Location", "Transaction Date"]


def read_raw(source) -> pd.DataFrame:
    """Read the CSV as plain text so nothing is silently converted."""
    df = pd.read_csv(source, dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]
    return df


def clean(raw: pd.DataFrame):
    """Return (clean_df, quality_table)."""
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))

    df = raw[REQUIRED].copy()
    df = df.apply(lambda s: s.str.strip())

    # 1) ERROR / UNKNOWN / blank  ->  real missing values
    dirty = df.apply(lambda s: s.str.upper().isin(BAD_VALUES))
    df = df.mask(dirty)

    # 2) proper types
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["Transaction Date"] = pd.to_datetime(df["Transaction Date"], errors="coerce")

    before = df[QUALITY_COLS].isna().sum()
    core = ["Item", "Quantity", "Price Per Unit", "Total Spent"]
    was_missing = df[core].isna()

    # 3) recover what can be recovered
    known = df.dropna(subset=["Item", "Price Per Unit"])
    item_price = known.groupby("Item")["Price Per Unit"].agg(lambda s: s.mode().iloc[0])
    items_per_price = known.groupby("Price Per Unit")["Item"].unique()
    price_to_item = {p: v[0] for p, v in items_per_price.items() if len(v) == 1}

    # price from item (each item has one fixed price)
    m = df["Price Per Unit"].isna() & df["Item"].notna()
    df.loc[m, "Price Per Unit"] = df.loc[m, "Item"].map(item_price)

    # price from total / quantity
    m = df["Price Per Unit"].isna() & df["Quantity"].gt(0) & df["Total Spent"].notna()
    df.loc[m, "Price Per Unit"] = df.loc[m, "Total Spent"] / df.loc[m, "Quantity"]

    # quantity from total / price (only if it comes out as a whole number)
    m = df["Quantity"].isna() & df["Price Per Unit"].gt(0) & df["Total Spent"].notna()
    q = df.loc[m, "Total Spent"] / df.loc[m, "Price Per Unit"]
    ok = (q - q.round()).abs() < 1e-6
    df.loc[q[ok].index, "Quantity"] = q[ok].round()

    # item from price (only when that price belongs to exactly one item)
    m = df["Item"].isna() & df["Price Per Unit"].notna()
    df.loc[m, "Item"] = df.loc[m, "Price Per Unit"].round(2).map(price_to_item)

    # total from quantity x price
    m = df["Total Spent"].isna() & df["Quantity"].notna() & df["Price Per Unit"].notna()
    df.loc[m, "Total Spent"] = df.loc[m, "Quantity"] * df.loc[m, "Price Per Unit"]

    df["Repaired"] = (was_missing & df[core].notna()).any(axis=1)

    # 4) what is still unknown is labelled, not guessed
    for c in TEXT:
        df[c] = df[c].fillna("Unknown")

    # 5) helper columns for charts
    df["Month"] = df["Transaction Date"].dt.to_period("M").dt.to_timestamp()
    df["Weekday"] = df["Transaction Date"].dt.day_name()

    after = pd.Series({
        c: (df[c].eq("Unknown").sum() if c in TEXT else df[c].isna().sum())
        for c in QUALITY_COLS
    })
    quality = pd.DataFrame({
        "Column": QUALITY_COLS,
        "Bad or missing (raw)": before.values,
        "Still unknown (cleaned)": after.values,
    })
    quality["Recovered"] = quality["Bad or missing (raw)"] - quality["Still unknown (cleaned)"]
    return df, quality
