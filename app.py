from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from cleaning import clean, read_raw

# ---------------- Settings ----------------
CURRENCY = "$"          # change to "Rs " if you want rupees
DATA_FILE = Path(__file__).parent / "data" / "dirty_cafe_sales.csv"

# Validated categorical palette (fixed order: a colour always belongs to the same entity)
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
NEUTRAL = "#9c9c9c"
BLUE_RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

st.set_page_config(page_title="Cafe Sales Dashboard", page_icon="☕", layout="wide")


# ---------------- Data ----------------
@st.cache_data(show_spinner="Cleaning data...")
def prepare(raw_bytes: bytes):
    return clean(read_raw(BytesIO(raw_bytes)))


def money(x, decimals=0):
    return f"{CURRENCY}{x:,.{decimals}f}"


def color_map(values):
    known = sorted(v for v in values if v != "Unknown")
    cmap = {v: (SERIES[i] if i < len(SERIES) else NEUTRAL) for i, v in enumerate(known)}
    cmap["Unknown"] = NEUTRAL
    return cmap


def tidy(fig, legend=True):
    fig.update_layout(margin=dict(l=0, r=0, t=50, b=0), legend_title_text="",
                      showlegend=legend, title_font_size=16)
    return fig


st.sidebar.title("☕ Cafe Dashboard")
upload = st.sidebar.file_uploader("Use a different CSV (optional)", type="csv")

try:
    if upload is not None:
        data, quality = prepare(upload.getvalue())
    else:
        data, quality = prepare(DATA_FILE.read_bytes())
except FileNotFoundError:
    st.error(f"Data file not found: {DATA_FILE}. Keep it inside the data/ folder.")
    st.stop()
except ValueError as e:
    st.error(str(e))
    st.stop()

item_colors = color_map(data["Item"].unique())
pay_colors = color_map(data["Payment Method"].unique())

# ---------------- Filters ----------------
st.sidebar.header("Filters")
valid_dates = data["Transaction Date"].dropna()
mask = pd.Series(True, index=data.index)

if not valid_dates.empty:
    d_min, d_max = valid_dates.min().date(), valid_dates.max().date()
    picked = st.sidebar.date_input("Date range", (d_min, d_max), min_value=d_min, max_value=d_max)
    if len(picked) != 2:
        st.info("Pick an end date to continue.")
        st.stop()
    in_range = (data["Transaction Date"] >= pd.Timestamp(picked[0])) & \
               (data["Transaction Date"] <= pd.Timestamp(picked[1]))
    include_nodate = st.sidebar.checkbox("Include transactions with no date", value=True)
    mask = in_range | (data["Transaction Date"].isna() & include_nodate)

items = st.sidebar.multiselect("Item", sorted(data["Item"].unique()), default=sorted(data["Item"].unique()))
pays = st.sidebar.multiselect("Payment method", sorted(data["Payment Method"].unique()),
                              default=sorted(data["Payment Method"].unique()))
locs = st.sidebar.multiselect("Location", sorted(data["Location"].unique()),
                              default=sorted(data["Location"].unique()))

f = data[mask & data["Item"].isin(items) & data["Payment Method"].isin(pays) & data["Location"].isin(locs)]
if f.empty:
    st.warning("No transactions match these filters.")
    st.stop()

with_revenue = f[f["Total Spent"].notna()]
st.sidebar.caption(
    f"{len(f):,} transactions shown. {len(f) - len(with_revenue):,} have no usable total "
    "and are left out of revenue."
)

# ---------------- KPIs ----------------
st.title("Cafe Sales Dashboard")

by_item = (with_revenue.groupby("Item", as_index=False)
           .agg(Orders=("Transaction ID", "count"), Units=("Quantity", "sum"), Revenue=("Total Spent", "sum"))
           .sort_values("Revenue", ascending=False))
known_items = by_item[by_item["Item"] != "Unknown"]

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Revenue", money(with_revenue["Total Spent"].sum()))
k2.metric("Transactions", f"{len(f):,}")
k3.metric("Units sold", f"{f['Quantity'].sum():,.0f}")
k4.metric("Avg order value", money(with_revenue["Total Spent"].mean(), 2))
k5.metric("Top item", known_items.iloc[0]["Item"] if not known_items.empty else "-")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Overview", "Products", "Payments & Location", "Data quality", "Data"])

dated = with_revenue[with_revenue["Transaction Date"].notna()]

# ---------------- Overview ----------------
with tab1:
    monthly = dated.groupby("Month", as_index=False)["Total Spent"].sum()
    if monthly.empty:
        st.info("No dated transactions in this selection.")
    else:
        fig = px.line(monthly, x="Month", y="Total Spent", markers=True, title="Revenue by month",
                      labels={"Total Spent": "Revenue", "Month": ""})
        fig.update_traces(line=dict(color=SERIES[0], width=2), marker=dict(size=8, color=SERIES[0]))
        fig.update_yaxes(rangemode="tozero", tickprefix=CURRENCY)
        st.plotly_chart(tidy(fig, legend=False))

    c1, c2 = st.columns(2)
    fig = px.bar(by_item, x="Revenue", y="Item", orientation="h", color="Item",
                 color_discrete_map=item_colors, text_auto=",.0f", title="Revenue by item",
                 category_orders={"Item": by_item["Item"].tolist()})
    fig.update_yaxes(autorange="reversed", title="")
    fig.update_xaxes(tickprefix=CURRENCY)
    c1.plotly_chart(tidy(fig, legend=False))

    wk = (dated.groupby("Weekday")["Total Spent"].sum().reindex(WEEKDAYS).dropna().reset_index())
    if not wk.empty:
        fig = px.bar(wk, x="Weekday", y="Total Spent", title="Revenue by weekday",
                     labels={"Total Spent": "Revenue", "Weekday": ""}, text_auto=",.0f")
        fig.update_traces(marker_color=SERIES[0])
        fig.update_yaxes(tickprefix=CURRENCY)
        c2.plotly_chart(tidy(fig, legend=False))

# ---------------- Products ----------------
with tab2:
    table = by_item.copy()
    table["Share"] = table["Revenue"] / table["Revenue"].sum() * 100
    table["Units per order"] = table["Units"] / table["Orders"]
    st.dataframe(
        table[["Item", "Orders", "Units", "Revenue", "Units per order", "Share"]],
        hide_index=True,
        column_config={
            "Revenue": st.column_config.NumberColumn(format=f"{CURRENCY}%.0f"),
            "Units per order": st.column_config.NumberColumn(format="%.2f"),
            "Share": st.column_config.ProgressColumn("Share of revenue", format="%.1f%%",
                                                     min_value=0, max_value=100),
        },
    )
    if not dated.empty:
        dm = dated.assign(MonthLabel=dated["Month"].dt.strftime("%b %Y"))
        order = dm.sort_values("Month")["MonthLabel"].unique().tolist()
        heat = (dm.pivot_table(index="Item", columns="MonthLabel", values="Total Spent", aggfunc="sum")
                .reindex(columns=order).fillna(0))
        fig = px.imshow(heat, color_continuous_scale=BLUE_RAMP, aspect="auto",
                        title="Revenue by item and month (darker = more)",
                        labels=dict(color="Revenue", x="", y=""))
        fig.update_layout(margin=dict(l=0, r=0, t=50, b=0), title_font_size=16)
        st.plotly_chart(fig)

# ---------------- Payments & Location ----------------
with tab3:
    c1, c2 = st.columns(2)
    by_pay = (with_revenue.groupby("Payment Method", as_index=False)["Total Spent"].sum()
              .sort_values("Total Spent", ascending=False))
    fig = px.bar(by_pay, x="Payment Method", y="Total Spent", color="Payment Method",
                 color_discrete_map=pay_colors, text_auto=",.0f", title="Revenue by payment method",
                 labels={"Total Spent": "Revenue", "Payment Method": ""})
    fig.update_yaxes(tickprefix=CURRENCY)
    c1.plotly_chart(tidy(fig, legend=False))

    lp = with_revenue.groupby(["Location", "Payment Method"], as_index=False)["Total Spent"].sum()
    fig = px.bar(lp, x="Location", y="Total Spent", color="Payment Method", barmode="group",
                 color_discrete_map=pay_colors, title="Revenue by location and payment method",
                 labels={"Total Spent": "Revenue", "Location": ""})
    fig.update_yaxes(tickprefix=CURRENCY)
    c2.plotly_chart(tidy(fig))

    st.subheader("Transactions: location x payment method")
    st.dataframe(pd.crosstab(f["Location"], f["Payment Method"], margins=True, margins_name="Total"))

# ---------------- Data quality ----------------
with tab4:
    total_rows = len(data)
    repaired = int(data["Repaired"].sum())
    no_total = int(data["Total Spent"].isna().sum())
    q1, q2, q3 = st.columns(3)
    q1.metric("Rows in file", f"{total_rows:,}")
    q2.metric("Rows repaired", f"{repaired:,}")
    q3.metric("Rows with no usable total", f"{no_total:,}")

    st.markdown(
        "**How the file was cleaned**\n"
        "- `ERROR`, `UNKNOWN` and blank cells are treated as missing.\n"
        "- Missing price is taken from the item's usual price, or Total / Quantity.\n"
        "- Missing quantity is Total / Price, missing total is Quantity x Price.\n"
        "- Missing item is filled only when the price belongs to exactly one item.\n"
        "- Anything still unknown stays `Unknown` (or empty), it is never guessed."
    )
    st.dataframe(quality, hide_index=True)

# ---------------- Data ----------------
with tab5:
    view = f.drop(columns=["Month", "Weekday"])
    st.dataframe(view, hide_index=True)
    st.download_button("⬇️ Download cleaned CSV (current filters)",
                       view.to_csv(index=False).encode("utf-8"),
                       "cafe_sales_clean.csv", "text/csv")
