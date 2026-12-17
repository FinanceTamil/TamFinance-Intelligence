
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

from core.financial_engine import (
    PNL_CATEGORIES,
    calculate_income_statement,
    calculate_monthly_performance,
    calculate_executive_summary,
    generate_financial_controls
)

from components.ui import render_section
from core.export_security import secure_csv_export


# ==========================================
# TAMFINANCE VISUAL DESIGN SYSTEM
# ==========================================

COLORS = {
    "background": "#080F1C",
    "surface": "#111E30",
    "border": "#243449",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "teal": "#2DD4BF",
    "blue": "#60A5FA",
    "purple": "#A78BFA",
    "amber": "#F59E0B",
    "red": "#F87171"
}

CURRENCY_SYMBOLS = {
    "EUR": "€",
    "GBP": "£",
    "USD": "$",
    "INR": "₹",
    "CHF": "CHF ",
    "CAD": "C$",
    "AUD": "A$",
    "SGD": "S$",
    "JPY": "¥"
}


# ==========================================
# FINANCIAL FORMATTING
# ==========================================

def format_currency(value, currency):

    if pd.isna(value):
        return "N/A"

    symbol = CURRENCY_SYMBOLS.get(
        currency,
        currency + " "
    )

    sign = "-" if value < 0 else ""

    return f"{sign}{symbol}{abs(value):,.0f}"


def format_percentage(value):

    if pd.isna(value):
        return "N/A"

    return f"{value:.2f}%"


# ==========================================
# PLOTLY CHART DESIGN
# ==========================================

def style_chart(fig, height=380):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=COLORS["surface"],
        plot_bgcolor=COLORS["surface"],
        font=dict(
            color=COLORS["text"],
            family="Arial",
            size=12
        ),
        height=height,
        margin=dict(
            l=30,
            r=25,
            t=45,
            b=35
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0
        ),
        hoverlabel=dict(
            bgcolor=COLORS["surface"],
            font_color=COLORS["text"]
        )
    )

    fig.update_xaxes(
        gridcolor=COLORS["border"],
        showgrid=False,
        zeroline=False
    )

    fig.update_yaxes(
        gridcolor=COLORS["border"],
        zerolinecolor=COLORS["border"]
    )

    return fig


# ==========================================
# MONTHLY PERFORMANCE CHART
# ==========================================

def create_performance_chart(monthly, currency):

    fig = go.Figure()

    series = [
        ("Revenue", COLORS["teal"]),
        ("EBITDA", COLORS["blue"]),
        ("Net Profit", COLORS["purple"])
    ]

    for metric, color in series:

        fig.add_trace(
            go.Scatter(
                x=monthly["Period"],
                y=monthly[metric],
                name=metric,
                mode="lines+markers",
                line=dict(
                    color=color,
                    width=3
                ),
                marker=dict(size=8),
                connectgaps=False,
                hovertemplate=(
                    "%{x}<br>"
                    + metric
                    + ": %{y:,.0f} "
                    + currency
                    + "<extra></extra>"
                )
            )
        )

    fig.update_layout(
        yaxis_title=currency,
        xaxis_title=None,
        hovermode="x unified"
    )

    fig.update_xaxes(type="category")

    return style_chart(fig)


# ==========================================
# PROFITABILITY WATERFALL
# ==========================================

def create_waterfall_chart(summary, currency):

    labels = [
        "Revenue",
        "COGS",
        "Gross Profit",
        "Operating Expenses",
        "Other Operating Items",
        "EBITDA",
        "D&A",
        "EBIT",
        "Finance & Other Items",
        "EBT",
        "Income Tax",
        "Net Profit"
    ]

    other_operating = (
        summary["Other Operating Income"]
        + summary["Other Operating Expenses"]
    )

    finance_and_other = (
        summary["Finance Income"]
        + summary["Finance Costs"]
        + summary["Other Non-Operating Income"]
        + summary["Other Non-Operating Expenses"]
    )

    values = [
        summary["Revenue"],
        summary["Cost of Goods Sold"],
        0,
        summary["Operating Expenses"],
        other_operating,
        0,
        summary["Depreciation & Amortisation"],
        0,
        finance_and_other,
        0,
        summary["Income Tax"],
        0
    ]

    measures = [
        "absolute",
        "relative",
        "total",
        "relative",
        "relative",
        "total",
        "relative",
        "total",
        "relative",
        "total",
        "relative",
        "total"
    ]

    fig = go.Figure(
        go.Waterfall(
            x=labels,
            y=values,
            measure=measures,
            connector={
                "line": {
                    "color": COLORS["muted"]
                }
            },
            increasing={
                "marker": {
                    "color": COLORS["teal"]
                }
            },
            decreasing={
                "marker": {
                    "color": COLORS["red"]
                }
            },
            totals={
                "marker": {
                    "color": COLORS["blue"]
                }
            },
            hovertemplate=(
                "%{x}<br>%{y:,.0f} "
                + currency
                + "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        showlegend=False,
        yaxis_title=currency
    )

    fig.update_xaxes(
        tickangle=-35,
        automargin=True
    )

    return style_chart(fig, height=450)


# ==========================================
# PROFITABILITY MARGINS
# ==========================================

def create_margin_chart(monthly):

    fig = go.Figure()

    series = [
        ("Gross Margin", COLORS["teal"]),
        ("EBITDA Margin", COLORS["blue"]),
        ("Operating Margin", COLORS["amber"]),
        ("Net Profit Margin", COLORS["purple"])
    ]

    for metric, color in series:

        fig.add_trace(
            go.Scatter(
                x=monthly["Period"],
                y=monthly[metric],
                name=metric,
                mode="lines+markers",
                line=dict(
                    color=color,
                    width=2.5
                ),
                marker=dict(size=7),
                connectgaps=False,
                hovertemplate=(
                    "%{x}<br>"
                    + metric
                    + ": %{y:.2f}%"
                    + "<extra></extra>"
                )
            )
        )

    fig.update_layout(
        yaxis_title="Margin (%)",
        hovermode="x unified"
    )

    fig.update_xaxes(type="category")

    return style_chart(fig)


# ==========================================
# OPERATING COST STRUCTURE
# ==========================================

def create_cost_chart(df, currency):

    cost_categories = [
        "Cost of Goods Sold",
        "Operating Expenses",
        "Other Operating Expenses",
        "Depreciation & Amortisation"
    ]

    costs = df[
        df["category"].isin(cost_categories)
    ].copy()

    if costs.empty:
        return None

    cost_summary = (
        costs.groupby("account")["amount"]
        .sum()
        .mul(-1)
        .reset_index(name="Net Cost")
    )

    cost_summary = (
        cost_summary
        .assign(
            magnitude=cost_summary["Net Cost"].abs()
        )
        .nlargest(10, "magnitude")
        .sort_values("Net Cost")
    )

    fig = go.Figure(
        go.Bar(
            x=cost_summary["Net Cost"],
            y=cost_summary["account"],
            orientation="h",
            marker_color=[
                COLORS["blue"]
                if value >= 0
                else COLORS["teal"]
                for value in cost_summary["Net Cost"]
            ],
            hovertemplate=(
                "%{y}<br>"
                "%{x:,.0f} "
                + currency
                + "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        xaxis_title=currency,
        showlegend=False
    )

    fig.update_yaxes(automargin=True)

    return style_chart(fig, height=400)


# ==========================================
# MAIN EXECUTIVE DASHBOARD
# ==========================================

def render_executive_dashboard(
    df,
    company,
    industry,
    currency
):

    render_section(
        "Executive Financial Intelligence",
        f"{company} | {industry} | {currency}"
    )

    if df is None or df.empty:

        st.warning(
            "No classified financial dataset is available. "
            "Complete account classification in "
            "Financial Data Centre."
        )

        return

    pnl_data = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    if pnl_data.empty:

        st.warning(
            "No income statement records are available."
        )

        return

    # ==========================================
    # REPORTING FILTERS
    # ==========================================

    periods = sorted(
        pnl_data["period"].dropna().unique().tolist()
    )

    departments = sorted(
        pnl_data["department"]
        .dropna()
        .unique()
        .tolist()
    )

    c1, c2 = st.columns(2)

    with c1:

        selected_periods = st.multiselect(
            "Reporting Periods",
            options=periods,
            default=periods
        )

    with c2:

        selected_departments = st.multiselect(
            "Departments",
            options=departments,
            default=departments
        )

    filtered = df[
        df["period"].isin(selected_periods)
        & df["department"].isin(
            selected_departments
        )
    ].copy()

    if filtered.empty:

        st.warning(
            "No records match the selected filters."
        )

        return

    if not filtered["category"].isin(
        PNL_CATEGORIES
    ).any():

        st.warning(
            "No income statement records match "
            "the selected filters."
        )

        return

    if set(selected_departments) != set(departments):

        st.warning(
            "Department-filtered profitability reflects "
            "recorded departmental transactions only. "
            "Shared costs and corporate overheads "
            "may not be allocated."
        )

    st.caption(
        "Amounts use the selected reporting currency. "
        "Currency conversion is not performed."
    )

    st.caption(
        "Calculations reflect available classified records. "
        "Missing financial categories are treated as zero "
        "and may indicate incomplete source data."
    )

    # ==========================================
    # CALCULATE FINANCIAL RESULTS
    # ==========================================

    try:

        summary = calculate_executive_summary(
            filtered
        )

        monthly = calculate_monthly_performance(
            filtered
        )

        controls = generate_financial_controls(
            filtered
        )

    except ValueError as error:

        st.error(
            f"Financial calculation error: {error}"
        )

        return

    # ==========================================
    # FINANCIAL CONTROL WARNING
    # ==========================================

    if not controls["Status"].eq("PASS").all():

        st.warning(
            "Financial controls identified items requiring "
            "review. Interpret the calculated results "
            "with caution."
        )

    # ==========================================
    # EXECUTIVE KPI CARDS
    # ==========================================

    render_section(
        "01 — Financial Performance",
        "Key financial indicators for the selected scope."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Revenue",
        format_currency(
            summary["Revenue"],
            currency
        )
    )

    c2.metric(
        "Gross Profit",
        format_currency(
            summary["Gross Profit"],
            currency
        )
    )

    c3.metric(
        "EBITDA",
        format_currency(
            summary["EBITDA"],
            currency
        )
    )

    c4.metric(
        "Net Profit",
        format_currency(
            summary["Net Profit"],
            currency
        )
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Gross Margin",
        format_percentage(
            summary["Gross Margin"]
        )
    )

    c2.metric(
        "EBITDA Margin",
        format_percentage(
            summary["EBITDA Margin"]
        )
    )

    c3.metric(
        "Operating Margin",
        format_percentage(
            summary["Operating Margin"]
        )
    )

    c4.metric(
        "Net Profit Margin",
        format_percentage(
            summary["Net Profit Margin"]
        )
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Operating Profit (EBIT)",
        format_currency(
            summary["EBIT"],
            currency
        )
    )

    c2.metric(
        "Profit Before Tax",
        format_currency(
            summary["EBT"],
            currency
        )
    )

    c3.metric(
        "Latest Monthly Revenue Growth",
        format_percentage(
            summary["Latest Monthly Revenue Growth"]
        )
    )

    # ==========================================
    # MONTHLY FINANCIAL TRENDS
    # ==========================================

    render_section(
        "02 — Performance Intelligence",
        "Track revenue, profitability and margins "
        "across reporting periods."
    )

    c1, c2 = st.columns(2)

    with c1:

        with st.container(border=True):

            st.subheader(
                "Revenue & Profitability"
            )

            st.plotly_chart(
                create_performance_chart(
                    monthly,
                    currency
                ),
                use_container_width=True
            )

    with c2:

        with st.container(border=True):

            st.subheader(
                "Profitability Margins"
            )

            st.plotly_chart(
                create_margin_chart(monthly),
                use_container_width=True
            )

    # ==========================================
    # PROFITABILITY WATERFALL
    # ==========================================

    render_section(
        "03 — Profitability Bridge",
        "Understand how revenue translates "
        "into net profit."
    )

    with st.container(border=True):

        st.plotly_chart(
            create_waterfall_chart(
                summary,
                currency
            ),
            use_container_width=True
        )

    # ==========================================
    # COST INTELLIGENCE
    # ==========================================

    render_section(
        "04 — Cost Intelligence",
        "Identify the largest recorded operating "
        "cost accounts."
    )

    cost_chart = create_cost_chart(
        filtered,
        currency
    )

    if cost_chart is not None:

        with st.container(border=True):

            st.plotly_chart(
                cost_chart,
                use_container_width=True
            )

        st.caption(
            "Top 10 accounts by absolute net cost. "
            "Negative net costs represent credits "
            "or reversals."
        )

    else:

        st.info(
            "No operating cost records available."
        )

    # ==========================================
    # FINANCIAL CONTROL CENTRE
    # ==========================================

    render_section(
        "05 — Financial Control Centre",
        "Monitor financial consistency and "
        "potential data quality issues."
    )

    passed = int(
        controls["Status"].eq("PASS").sum()
    )

    review = int(
        controls["Status"].eq("REVIEW").sum()
    )

    failed = int(
        controls["Status"].eq("FAIL").sum()
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Controls Passed", passed)
    c2.metric("Review Required", review)
    c3.metric("Controls Failed", failed)

    for _, control in controls.iterrows():

        with st.container(border=True):

            c1, c2 = st.columns([4, 1])

            with c1:

                st.markdown(
                    f"**{control['Control']}**"
                )

                st.caption(control["Details"])

            with c2:

                if control["Status"] == "PASS":

                    st.success("PASS")

                elif control["Status"] == "REVIEW":

                    st.warning("REVIEW")

                else:

                    st.error("FAIL")

    # ==========================================
    # MONTHLY FINANCIAL REPORT
    # ==========================================

    render_section(
        "06 — Financial Performance Report",
        "Review and export calculated monthly results."
    )

    report_columns = [
        "Period",
        "Revenue",
        "Cost of Goods Sold",
        "Gross Profit",
        "Operating Expenses",
        "EBITDA",
        "EBIT",
        "EBT",
        "Net Profit",
        "Gross Margin",
        "EBITDA Margin",
        "Net Profit Margin",
        "Revenue Growth"
    ]

    report = monthly[
        report_columns
    ].copy()

    st.dataframe(
        report.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Financial Performance Report",
        data=secure_csv_export(monthly, index=False),
        file_name="tamfinance_monthly_performance.csv",
        mime="text/csv",
        use_container_width=True
    )

    summary_report = pd.DataFrame(
        list(summary.items()),
        columns=["Financial Metric", "Value"]
    )

    st.download_button(
        "Download Executive Financial Summary",
        data=secure_csv_export(summary_report, index=False),
        file_name="tamfinance_executive_summary.csv",
        mime="text/csv",
        use_container_width=True
    )
