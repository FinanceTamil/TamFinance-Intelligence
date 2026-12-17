
import re

import pandas as pd
import streamlit as st

from core.financial_engine import (
    PNL_CATEGORIES,
    calculate_income_statement,
    generate_financial_controls
)

from core.reporting_engine import (
    SUBTOTAL_ROWS,
    generate_income_statement,
    generate_vertical_analysis,
    generate_horizontal_analysis,
    generate_account_breakdown,
    generate_period_coverage,
    reconcile_financial_statement,
    export_financial_workbook
)

from components.ui import render_section

from components.executive_dashboard import (
    format_currency,
    format_percentage
)
from core.export_security import secure_csv_export


# ==========================================
# FINANCIAL TABLE STYLING
# ==========================================

def style_financial_table(
    table,
    percentage=False
):

    number_format = (
        "{:,.2f}%"
        if percentage
        else "{:,.2f}"
    )

    def highlight_subtotals(row):

        if row.name in SUBTOTAL_ROWS:

            return [
                "background-color: #12363D;"
                "color: #5EEAD4;"
                "font-weight: bold;"
            ] * len(row)

        return [""] * len(row)

    styled = (
        table.style
        .format(
            number_format,
            na_rep="N/A"
        )
        .apply(
            highlight_subtotals,
            axis=1
        )
    )

    return styled


# ==========================================
# SAFE EXPORT FILE NAME
# ==========================================

def create_report_filename(company):

    safe_name = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        company
    ).strip("_")

    if not safe_name:

        safe_name = "Company"

    return (
        f"{safe_name}_"
        "TamFinance_Financial_Report.xlsx"
    )


# ==========================================
# MAIN FINANCIAL REPORTING INTERFACE
# ==========================================

def render_financial_statements(
    df,
    company,
    industry,
    currency
):

    render_section(
        "Financial Reporting Intelligence",
        f"{company} | {industry} | {currency}"
    )

    if df is None or df.empty:

        st.warning(
            "No classified financial dataset is available. "
            "Complete account classification in "
            "Financial Data Centre."
        )

        return

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    if pnl.empty:

        st.warning(
            "No income statement records available."
        )

        return

    # ==========================================
    # REPORTING CONFIGURATION
    # ==========================================

    render_section(
        "01 — Reporting Configuration",
        "Configure the scope and frequency "
        "of your financial statements."
    )

    periods = sorted(
        pnl["period"]
        .dropna()
        .unique()
        .tolist()
    )

    departments = sorted(
        pnl["department"]
        .dropna()
        .unique()
        .tolist()
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        frequency = st.selectbox(
            "Reporting Frequency",
            [
                "Monthly",
                "Quarterly",
                "Annual"
            ],
            key="fs_frequency"
        )

    with c2:

        selected_periods = st.multiselect(
            "Reporting Months",
            options=periods,
            default=periods,
            key="fs_periods"
        )

    with c3:

        selected_departments = st.multiselect(
            "Departments",
            options=departments,
            default=departments,
            key="fs_departments"
        )

    filtered = df[
        df["period"].isin(selected_periods)
        & df["department"].isin(
            selected_departments
        )
    ].copy()

    if filtered.empty:

        st.warning(
            "No financial records match "
            "the selected reporting scope."
        )

        return

    if not filtered["category"].isin(
        PNL_CATEGORIES
    ).any():

        st.warning(
            "No income statement records match "
            "the selected reporting scope."
        )

        return

    if set(selected_departments) != set(departments):

        st.warning(
            "Department-level profitability may "
            "exclude shared costs and corporate "
            "overhead allocations."
        )

    st.caption(
        "Calendar-based reporting periods. "
        "Amounts are presented in the selected "
        "reporting currency without conversion."
    )

    # ==========================================
    # GENERATE FINANCIAL REPORTS
    # ==========================================

    try:

        summary = calculate_income_statement(
            filtered
        )

        statement = generate_income_statement(
            filtered,
            frequency
        )

        vertical = generate_vertical_analysis(
            statement
        )

        horizontal = generate_horizontal_analysis(
            statement,
            frequency
        )

        coverage = generate_period_coverage(
            filtered,
            frequency
        )

        reconciliation = (
            reconcile_financial_statement(
                filtered,
                statement
            )
        )

        controls = generate_financial_controls(
            filtered
        )

    except ValueError as error:

        st.error(
            f"Unable to generate report: {error}"
        )

        return

    # ==========================================
    # REPORTING WARNINGS
    # ==========================================

    if coverage["Status"].eq(
        "Partial period"
    ).any():

        st.warning(
            "The selected dataset contains partial "
            "reporting periods. Totals reflect "
            "available records only."
        )

    if not controls["Status"].eq("PASS").all():

        st.warning(
            "Financial controls identified items "
            "requiring review."
        )

        with st.expander(
            "View Financial Control Warnings"
        ):

            st.dataframe(
                controls[
                    controls["Status"] != "PASS"
                ],
                hide_index=True,
                use_container_width=True
            )

    # ==========================================
    # FINANCIAL SUMMARY
    # ==========================================

    render_section(
        "02 — Financial Reporting Summary",
        "Consolidated results for the selected scope."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Revenue",
        format_currency(
            summary["Revenue"],
            currency
        )
    )

    c2.metric(
        "Net Profit",
        format_currency(
            summary["Net Profit"],
            currency
        )
    )

    c3.metric(
        "Net Profit Margin",
        format_percentage(
            summary["Net Profit Margin"]
        )
    )

    c4.metric(
        "Reconciliation",
        reconciliation["Status"]
    )

    # ==========================================
    # FINANCIAL REPORTING TABS
    # ==========================================

    render_section(
        "03 — Financial Statement Analysis",
        "Explore consolidated financial statements "
        "and underlying account activity."
    )

    tabs = st.tabs([
        "Income Statement",
        "Vertical Analysis",
        "Horizontal Analysis",
        "Account Breakdown",
        "Period Coverage"
    ])

    # ==========================================
    # TAB 1 — INCOME STATEMENT
    # ==========================================

    with tabs[0]:

        st.subheader(
            "Consolidated Income Statement"
        )

        st.caption(
            f"All amounts in {currency}. "
            "Negative amounts represent net expenses "
            "or other negative balances."
        )

        show_zero_rows = st.checkbox(
            "Show zero-value financial categories",
            value=False,
            key="fs_show_zero"
        )

        display_statement = statement.copy()

        if not show_zero_rows:

            visible_rows = (
                display_statement.ne(0).any(axis=1)
                | display_statement.index.isin(
                    SUBTOTAL_ROWS
                )
            )

            display_statement = (
                display_statement.loc[visible_rows]
            )

        st.dataframe(
            style_financial_table(
                display_statement
            ),
            use_container_width=True,
            height=min(
                700,
                38 * len(display_statement) + 40
            )
        )

        st.download_button(
            "Download Income Statement CSV",
            data=secure_csv_export(statement, index=True),
            file_name="income_statement.csv",
            mime="text/csv",
            key="fs_income_download"
        )

    # ==========================================
    # TAB 2 — VERTICAL ANALYSIS
    # ==========================================

    with tabs[1]:

        st.subheader(
            "Common-Size Financial Statement"
        )

        st.caption(
            "Each financial item is expressed "
            "as a percentage of revenue. "
            "Negative values retain their accounting sign."
        )

        st.dataframe(
            style_financial_table(
                vertical,
                percentage=True
            ),
            use_container_width=True,
            height=620
        )

        st.info(
            "Vertical analysis allows comparison "
            "of cost structures and profitability "
            "across different reporting periods."
        )

        st.download_button(
            "Download Vertical Analysis CSV",
            data=secure_csv_export(vertical, index=True),
            file_name="vertical_analysis.csv",
            mime="text/csv",
            key="fs_vertical_download"
        )

    # ==========================================
    # TAB 3 — HORIZONTAL ANALYSIS
    # ==========================================

    with tabs[2]:

        st.subheader(
            "Period-on-Period Financial Analysis"
        )

        if horizontal.empty:

            st.info(
                "At least two reporting periods "
                "are required for horizontal analysis."
            )

        else:

            st.caption(
                "Change = (current value - previous value) "
                "/ absolute previous value × 100."
            )

            st.dataframe(
                style_financial_table(
                    horizontal,
                    percentage=True
                ),
                use_container_width=True,
                height=620
            )

            st.caption(
                "Negative changes in expense balances "
                "can indicate increased costs. "
                "Comparisons across missing periods "
                "or zero base values are unavailable."
            )

            st.download_button(
                "Download Horizontal Analysis CSV",
                data=secure_csv_export(horizontal, index=True),
                file_name="horizontal_analysis.csv",
                mime="text/csv",
                key="fs_horizontal_download"
            )

    # ==========================================
    # TAB 4 — ACCOUNT BREAKDOWN
    # ==========================================

    with tabs[3]:

        st.subheader(
            "Financial Account Intelligence"
        )

        available_categories = sorted(
            filtered.loc[
                filtered["category"].isin(
                    PNL_CATEGORIES
                ),
                "category"
            ].unique().tolist()
        )

        selected_category = st.selectbox(
            "Financial Category",
            ["All Categories"]
            + available_categories,
            key="fs_account_category"
        )

        category_filter = (
            None
            if selected_category == "All Categories"
            else selected_category
        )

        accounts = generate_account_breakdown(
            filtered,
            category=category_filter,
            frequency=frequency
        )

        st.dataframe(
            accounts.round(2),
            use_container_width=True,
            hide_index=True
        )

        drilldown = filtered[
            filtered["category"].isin(
                PNL_CATEGORIES
            )
        ].copy()

        if category_filter is not None:

            drilldown = drilldown[
                drilldown["category"]
                == category_filter
            ]

        account_names = sorted(
            drilldown["account"]
            .unique()
            .tolist()
        )

        selected_account = st.selectbox(
            "Investigate Financial Account",
            ["All Accounts"] + account_names,
            key="fs_account_detail"
        )

        if selected_account != "All Accounts":

            drilldown = drilldown[
                drilldown["account"]
                == selected_account
            ]

        c1, c2 = st.columns(2)

        c1.metric(
            "Financial Records",
            len(drilldown)
        )

        c2.metric(
            "Net Account Amount",
            format_currency(
                drilldown["amount"].sum(),
                currency
            )
        )

        with st.expander(
            "View Underlying Financial Records",
            expanded=True
        ):

            st.dataframe(
                drilldown.sort_values("date"),
                use_container_width=True,
                hide_index=True
            )

        st.download_button(
            "Download Account Details CSV",
            data=secure_csv_export(drilldown, index=False),
            file_name="financial_account_details.csv",
            mime="text/csv",
            key="fs_accounts_download"
        )

    # ==========================================
    # TAB 5 — PERIOD COVERAGE
    # ==========================================

    with tabs[4]:

        st.subheader(
            "Reporting Period Coverage"
        )

        st.dataframe(
            coverage,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Coverage":
                    st.column_config.ProgressColumn(
                        "Coverage",
                        min_value=0,
                        max_value=100,
                        format="%.0f%%"
                    )
            }
        )

        st.caption(
            "Coverage measures the number of reporting "
            "months represented in the selected dataset. "
            "It does not establish transaction completeness."
        )

    # ==========================================
    # FINANCIAL RECONCILIATION
    # ==========================================

    render_section(
        "04 — Financial Reconciliation",
        "Verify arithmetic consistency between "
        "source records and calculated net profit."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Source P&L Total",
        format_currency(
            reconciliation["Source Total"],
            currency
        )
    )

    c2.metric(
        "Calculated Net Profit",
        format_currency(
            reconciliation["Calculated Net Profit"],
            currency
        )
    )

    c3.metric(
        "Difference",
        format_currency(
            reconciliation["Difference"],
            currency
        )
    )

    if reconciliation["Status"] == "PASS":

        st.success(
            "Income statement arithmetic "
            "reconciliation passed."
        )

    else:

        st.error(
            "Reconciliation difference detected. "
            "Review the source data."
        )

    st.caption(
        "Arithmetic reconciliation does not verify "
        "accounting classification accuracy or "
        "source data completeness."
    )

    # ==========================================
    # EXCEL MANAGEMENT REPORT
    # ==========================================

    render_section(
        "05 — Management Reporting Export",
        "Generate a formatted Excel workbook "
        "from the selected financial reporting scope."
    )

    with st.container(border=True):

        st.subheader(
            "Excel Financial Reporting Package"
        )

        st.write(
            "The workbook includes the income statement, "
            "vertical analysis, horizontal analysis, "
            "account breakdown, period coverage "
            "and report information."
        )

        try:

            workbook = export_financial_workbook(
                df=filtered,
                company=company,
                currency=currency,
                frequency=frequency
            )

            st.download_button(
                "Download Excel Financial Report",
                data=workbook,
                file_name=create_report_filename(
                    company
                ),
                mime=(
                    "application/vnd.openxmlformats-"
                    "officedocument.spreadsheetml.sheet"
                ),
                type="primary",
                use_container_width=True,
                key="fs_excel_download"
            )

        except Exception as error:

            st.error(
                f"Unable to generate Excel report: {error}"
            )

    # ==========================================
    # FUTURE FINANCIAL STATEMENTS
    # ==========================================

    render_section(
        "06 — Additional Financial Statements",
        "Extended financial reporting capabilities."
    )

    c1, c2 = st.columns(2)

    with c1:

        with st.container(border=True):

            st.subheader("Balance Sheet")

            st.caption(
                "Requires appropriate opening and "
                "closing asset, liability and equity "
                "balances."
            )

            st.info("Planned module")

    with c2:

        with st.container(border=True):

            st.subheader("Cash Flow Statement")

            st.caption(
                "Requires cash movement information "
                "or sufficient balance sheet and "
                "non-cash adjustment data."
            )

            st.info("Planned module")
