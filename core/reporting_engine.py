
import io

import numpy as np
import pandas as pd

from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment
)

from openpyxl.utils import get_column_letter

from core.financial_engine import (
    PNL_CATEGORIES,
    validate_engine_input,
    calculate_income_statement
)
from core.export_security import protect_dataframe


# ==========================================
# FINANCIAL STATEMENT STRUCTURE
# ==========================================

STATEMENT_ROWS = [
    "Revenue",
    "Cost of Goods Sold",
    "Gross Profit",
    "Operating Expenses",
    "Other Operating Income",
    "Other Operating Expenses",
    "EBITDA",
    "Depreciation & Amortisation",
    "EBIT",
    "Finance Income",
    "Finance Costs",
    "Other Non-Operating Income",
    "Other Non-Operating Expenses",
    "EBT",
    "Income Tax",
    "Net Profit"
]

SUBTOTAL_ROWS = [
    "Revenue",
    "Gross Profit",
    "EBITDA",
    "EBIT",
    "EBT",
    "Net Profit"
]

REPORTING_FREQUENCIES = {
    "Monthly": "M",
    "Quarterly": "Q",
    "Annual": "Y"
}


# ==========================================
# GENERATE FINANCIAL STATEMENT
# ==========================================

def generate_income_statement(
    df,
    frequency="Monthly"
):

    validate_engine_input(df)

    if frequency not in REPORTING_FREQUENCIES:

        raise ValueError(
            "Unsupported reporting frequency."
        )

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    period_frequency = (
        REPORTING_FREQUENCIES[frequency]
    )

    pnl["reporting_period"] = (
        pd.to_datetime(pnl["date"])
        .dt.to_period(period_frequency)
    )

    statement = pd.DataFrame(
        index=STATEMENT_ROWS,
        dtype=float
    )

    for period, group in pnl.groupby(
        "reporting_period",
        sort=True
    ):

        results = calculate_income_statement(
            group
        )

        statement[str(period)] = [
            results[row]
            for row in STATEMENT_ROWS
        ]

    totals = calculate_income_statement(pnl)

    statement["Total"] = [
        totals[row]
        for row in STATEMENT_ROWS
    ]

    statement.index.name = "Financial Item"

    return statement


# ==========================================
# VERTICAL FINANCIAL ANALYSIS
# ==========================================

def generate_vertical_analysis(statement):

    if "Revenue" not in statement.index:

        raise ValueError(
            "Revenue is required for vertical analysis."
        )

    revenue = statement.loc["Revenue"]

    revenue = revenue.where(revenue > 0)

    vertical = (
        statement.div(revenue, axis=1)
        * 100
    )

    vertical.index.name = "Financial Item"

    return vertical


# ==========================================
# HORIZONTAL FINANCIAL ANALYSIS
# ==========================================

def generate_horizontal_analysis(
    statement,
    frequency="Monthly"
):

    if frequency not in REPORTING_FREQUENCIES:

        raise ValueError(
            "Unsupported reporting frequency."
        )

    periods = [
        column
        for column in statement.columns
        if column != "Total"
    ]

    horizontal = pd.DataFrame(
        index=statement.index,
        dtype=float
    )

    if len(periods) < 2:

        return horizontal

    period_frequency = (
        REPORTING_FREQUENCIES[frequency]
    )

    for i in range(1, len(periods)):

        previous_period = periods[i - 1]
        current_period = periods[i]

        previous = statement[previous_period]
        current = statement[current_period]

        previous_date = pd.Period(
            previous_period,
            freq=period_frequency
        )

        current_date = pd.Period(
            current_period,
            freq=period_frequency
        )

        comparison = (
            f"{current_period} vs "
            f"{previous_period}"
        )

        if current_date != previous_date + 1:

            horizontal[comparison] = np.nan

            continue

        denominator = previous.abs().replace(
            0,
            np.nan
        )

        horizontal[comparison] = (
            (current - previous)
            / denominator
            * 100
        )

    horizontal.index.name = "Financial Item"

    return horizontal


# ==========================================
# ACCOUNT-LEVEL DRILL-DOWN
# ==========================================

def generate_account_breakdown(
    df,
    category=None,
    frequency="Monthly"
):

    validate_engine_input(df)

    if frequency not in REPORTING_FREQUENCIES:

        raise ValueError(
            "Unsupported reporting frequency."
        )

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    if category is not None:

        pnl = pnl[
            pnl["category"] == category
        ].copy()

    if pnl.empty:

        return pd.DataFrame()

    pnl["Reporting Period"] = (
        pd.to_datetime(pnl["date"])
        .dt.to_period(
            REPORTING_FREQUENCIES[frequency]
        )
        .astype(str)
    )

    breakdown = pd.pivot_table(
        pnl,
        index=["category", "account"],
        columns="Reporting Period",
        values="amount",
        aggfunc="sum",
        fill_value=0
    )

    breakdown["Total"] = breakdown.sum(
        axis=1
    )

    breakdown = breakdown.reset_index()

    breakdown = breakdown.rename(
        columns={
            "category": "Financial Category",
            "account": "Financial Account"
        }
    )

    breakdown.columns.name = None

    return breakdown


# ==========================================
# REPORTING PERIOD COVERAGE
# ==========================================

def generate_period_coverage(
    df,
    frequency="Monthly"
):

    if frequency not in REPORTING_FREQUENCIES:

        raise ValueError(
            "Unsupported reporting frequency."
        )

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    pnl["month"] = (
        pd.to_datetime(pnl["date"])
        .dt.to_period("M")
    )

    pnl["reporting_period"] = (
        pd.to_datetime(pnl["date"])
        .dt.to_period(
            REPORTING_FREQUENCIES[frequency]
        )
    )

    expected_months = {
        "Monthly": 1,
        "Quarterly": 3,
        "Annual": 12
    }[frequency]

    coverage = (
        pnl.groupby("reporting_period")
        ["month"]
        .nunique()
        .reset_index(
            name="Months Available"
        )
    )

    coverage["Expected Months"] = (
        expected_months
    )

    coverage["Coverage"] = (
        coverage["Months Available"]
        .div(expected_months)
        .mul(100)
    )

    coverage["Status"] = np.where(
        coverage["Months Available"]
        == expected_months,
        "All months represented",
        "Partial period"
    )

    coverage["reporting_period"] = (
        coverage["reporting_period"]
        .astype(str)
    )

    return coverage.rename(
        columns={
            "reporting_period": "Reporting Period"
        }
    )


# ==========================================
# FINANCIAL STATEMENT RECONCILIATION
# ==========================================

def reconcile_financial_statement(
    df,
    statement
):

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ]

    source_total = float(
        pnl["amount"].sum()
    )

    calculated_profit = float(
        statement.loc["Net Profit", "Total"]
    )

    difference = (
        source_total - calculated_profit
    )

    return {
        "Source Total": source_total,
        "Calculated Net Profit": calculated_profit,
        "Difference": difference,
        "Status": (
            "PASS"
            if abs(difference) < 0.01
            else "FAIL"
        )
    }


# ==========================================
# PROFESSIONAL EXCEL EXPORT
# ==========================================

def export_financial_workbook(
    df,
    company,
    currency,
    frequency="Monthly"
):

    statement = generate_income_statement(
        df,
        frequency
    )

    vertical = generate_vertical_analysis(
        statement
    )

    horizontal = generate_horizontal_analysis(
        statement,
        frequency
    )

    accounts = generate_account_breakdown(
        df,
        frequency=frequency
    )

    coverage = generate_period_coverage(
        df,
        frequency
    )

    reconciliation = (
        reconcile_financial_statement(
            df,
            statement
        )
    )

    # Excel percentages require decimal values.

    vertical_excel = vertical / 100

    horizontal_excel = horizontal / 100

    metadata = pd.DataFrame({
        "Field": [
            "Company",
            "Reporting Currency",
            "Reporting Frequency",
            "Source Records",
            "Reconciliation Status",
            "Reconciliation Difference",
            "Reporting Basis",
            "Data Completeness",
            "Currency Conversion"
        ],
        "Value": [
            company,
            currency,
            frequency,
            len(df),
            reconciliation["Status"],
            reconciliation["Difference"],
            "Available classified P&L records",
            "Not independently verified",
            "Not performed"
        ]
    })

    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        protect_dataframe(metadata).to_excel(
            writer,
            sheet_name="Report Information",
            index=False
        )

        protect_dataframe(statement).to_excel(
            writer,
            sheet_name="Income Statement"
        )

        protect_dataframe(vertical_excel).to_excel(
            writer,
            sheet_name="Vertical Analysis"
        )

        protect_dataframe(horizontal_excel).to_excel(
            writer,
            sheet_name="Horizontal Analysis"
        )

        protect_dataframe(accounts).to_excel(
            writer,
            sheet_name="Account Breakdown",
            index=False
        )

        protect_dataframe(coverage).to_excel(
            writer,
            sheet_name="Period Coverage",
            index=False
        )

        # ==================================
        # WORKBOOK DESIGN SYSTEM
        # ==================================

        navy = "0D1726"
        teal = "0F766E"
        light_teal = "CCFBF1"
        white = "FFFFFF"

        amount_format = (
            '#,##0.00;[Red](#,##0.00);"-"'
        )

        percentage_format = (
            '0.00%;[Red](0.00%);"-"'
        )

        for sheet in writer.book.worksheets:

            sheet.sheet_view.showGridLines = False

            sheet.freeze_panes = "B2"

            for cell in sheet[1]:

                cell.fill = PatternFill(
                    "solid",
                    fgColor=navy
                )

                cell.font = Font(
                    color=white,
                    bold=True
                )

                cell.alignment = Alignment(
                    vertical="center",
                    wrap_text=True
                )

            sheet.row_dimensions[1].height = 30

            for row in sheet.iter_rows(
                min_row=2
            ):

                for cell in row:

                    if isinstance(
                        cell.value,
                        (int, float)
                    ):

                        if sheet.title in [
                            "Vertical Analysis",
                            "Horizontal Analysis"
                        ]:

                            cell.number_format = (
                                percentage_format
                            )

                        elif sheet.title in [
                            "Income Statement",
                            "Account Breakdown"
                        ]:

                            cell.number_format = (
                                amount_format
                            )

                    if (
                        sheet.title
                        == "Income Statement"
                        and row[0].value
                        in SUBTOTAL_ROWS
                    ):

                        cell.fill = PatternFill(
                            "solid",
                            fgColor=light_teal
                        )

                        cell.font = Font(
                            color=teal,
                            bold=True
                        )

            for column in sheet.columns:

                column_letter = (
                    get_column_letter(
                        column[0].column
                    )
                )

                max_length = max(
                    len(str(cell.value))
                    if cell.value is not None
                    else 0
                    for cell in column
                )

                sheet.column_dimensions[
                    column_letter
                ].width = min(
                    max(max_length + 4, 16),
                    48
                )

    output.seek(0)

    return output.getvalue()
