
import pandas as pd
import numpy as np


# ==========================================
# INCOME STATEMENT CATEGORIES
# ==========================================

PNL_CATEGORIES = [
    "Revenue",
    "Cost of Goods Sold",
    "Operating Expenses",
    "Depreciation & Amortisation",
    "Other Operating Income",
    "Other Operating Expenses",
    "Finance Income",
    "Finance Costs",
    "Income Tax",
    "Other Non-Operating Income",
    "Other Non-Operating Expenses"
]


# ==========================================
# FINANCIAL DATA VALIDATION
# ==========================================

def validate_engine_input(df):

    required_columns = [
        "date",
        "period",
        "account",
        "amount",
        "category",
        "statement"
    ]

    missing = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing required columns: {missing}"
        )

    if df.empty:

        raise ValueError(
            "Financial dataset is empty."
        )

    if df["category"].isna().any():

        raise ValueError(
            "Missing financial classifications."
        )

    if df["category"].eq("Unclassified").any():

        raise ValueError(
            "Unclassified accounts must be resolved."
        )

    if not pd.api.types.is_numeric_dtype(
        df["amount"]
    ):

        raise ValueError(
            "Financial amounts must be numeric."
        )

    if not np.isfinite(df["amount"]).all():

        raise ValueError(
            "Invalid financial amounts detected."
        )

    if df["date"].isna().any():

        raise ValueError(
            "Invalid financial dates detected."
        )

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ]

    if pnl.empty:

        raise ValueError(
            "No income statement records available."
        )

    if pnl["period"].isna().any():

        raise ValueError(
            "Missing reporting periods."
        )

    return True


# ==========================================
# SAFE FINANCIAL RATIOS
# ==========================================

def safe_ratio(numerator, denominator):

    if denominator == 0:

        return np.nan

    return numerator / denominator * 100


# ==========================================
# CALCULATE INCOME STATEMENT
# ==========================================

def calculate_income_statement(df):

    validate_engine_input(df)

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    totals = (
        pnl.groupby("category")["amount"]
        .sum()
        .to_dict()
    )

    def amount(category):

        return float(
            totals.get(category, 0)
        )

    # Revenue and direct costs

    revenue = amount("Revenue")

    cogs = amount("Cost of Goods Sold")

    gross_profit = revenue + cogs

    # Operating performance

    operating_expenses = amount(
        "Operating Expenses"
    )

    other_operating_income = amount(
        "Other Operating Income"
    )

    other_operating_expenses = amount(
        "Other Operating Expenses"
    )

    ebitda = (
        gross_profit
        + operating_expenses
        + other_operating_income
        + other_operating_expenses
    )

    depreciation = amount(
        "Depreciation & Amortisation"
    )

    ebit = ebitda + depreciation

    # Financing and non-operating items

    finance_income = amount(
        "Finance Income"
    )

    finance_costs = amount(
        "Finance Costs"
    )

    other_non_operating_income = amount(
        "Other Non-Operating Income"
    )

    other_non_operating_expenses = amount(
        "Other Non-Operating Expenses"
    )

    ebt = (
        ebit
        + finance_income
        + finance_costs
        + other_non_operating_income
        + other_non_operating_expenses
    )

    # Taxation and net profit

    income_tax = amount("Income Tax")

    net_profit = ebt + income_tax

    # Financial reconciliation

    source_total = float(
        pnl["amount"].sum()
    )

    reconciliation_difference = (
        source_total - net_profit
    )

    return {

        "Revenue": revenue,

        "Cost of Goods Sold": cogs,

        "Gross Profit": gross_profit,

        "Operating Expenses":
            operating_expenses,

        "Other Operating Income":
            other_operating_income,

        "Other Operating Expenses":
            other_operating_expenses,

        "EBITDA": ebitda,

        "Depreciation & Amortisation":
            depreciation,

        "EBIT": ebit,

        "Finance Income": finance_income,

        "Finance Costs": finance_costs,

        "Other Non-Operating Income":
            other_non_operating_income,

        "Other Non-Operating Expenses":
            other_non_operating_expenses,

        "EBT": ebt,

        "Income Tax": income_tax,

        "Net Profit": net_profit,

        "Gross Margin":
            safe_ratio(gross_profit, revenue),

        "EBITDA Margin":
            safe_ratio(ebitda, revenue),

        "Operating Margin":
            safe_ratio(ebit, revenue),

        "Net Profit Margin":
            safe_ratio(net_profit, revenue),

        "Source Total": source_total,

        "Reconciliation Difference":
            reconciliation_difference
    }


# ==========================================
# MONTHLY FINANCIAL PERFORMANCE
# ==========================================

def calculate_monthly_performance(df):

    validate_engine_input(df)

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    monthly_results = []

    for period, group in pnl.groupby(
        "period",
        sort=True
    ):

        results = calculate_income_statement(
            group
        )

        results["Period"] = str(period)

        monthly_results.append(results)

    monthly = pd.DataFrame(
        monthly_results
    )

    monthly["Period"] = pd.PeriodIndex(
        monthly["Period"],
        freq="M"
    )

    monthly = monthly.sort_values(
        "Period"
    ).reset_index(drop=True)

    # Calculate growth only between
    # consecutive reporting months

    previous_revenue = (
        monthly["Revenue"].shift(1)
    )

    consecutive = monthly["Period"].eq(
        monthly["Period"].shift(1) + 1
    )

    valid_growth = (
        consecutive
        & previous_revenue.gt(0)
    )

    monthly["Revenue Growth"] = np.nan

    monthly.loc[
        valid_growth,
        "Revenue Growth"
    ] = (
        (
            monthly.loc[
                valid_growth,
                "Revenue"
            ]
            - previous_revenue[valid_growth]
        )
        / previous_revenue[valid_growth]
        * 100
    )

    monthly["Period"] = (
        monthly["Period"].astype(str)
    )

    return monthly


# ==========================================
# EXECUTIVE FINANCIAL SUMMARY
# ==========================================

def calculate_executive_summary(df):

    results = calculate_income_statement(df)

    monthly = calculate_monthly_performance(df)

    first_revenue = float(
        monthly.iloc[0]["Revenue"]
    )

    latest_revenue = float(
        monthly.iloc[-1]["Revenue"]
    )

    if len(monthly) > 1 and first_revenue > 0:

        total_growth = (
            (latest_revenue - first_revenue)
            / first_revenue
            * 100
        )

    else:

        total_growth = np.nan

    results["Reporting Months"] = len(
        monthly
    )

    results["First Period"] = (
        monthly.iloc[0]["Period"]
    )

    results["Latest Period"] = (
        monthly.iloc[-1]["Period"]
    )

    results["First Period Revenue"] = (
        first_revenue
    )

    results["Latest Period Revenue"] = (
        latest_revenue
    )

    results["First-to-Last Revenue Growth"] = (
        total_growth
    )

    results["Latest Monthly Revenue Growth"] = (
        monthly.iloc[-1]["Revenue Growth"]
    )

    return results


# ==========================================
# FINANCIAL CONTROL REPORT
# ==========================================

def generate_financial_controls(df):

    validate_engine_input(df)

    results = calculate_income_statement(df)

    controls = []

    difference = results[
        "Reconciliation Difference"
    ]

    controls.append({

        "Control": "Income Statement Reconciliation",

        "Status": (
            "PASS"
            if abs(difference) < 0.01
            else "FAIL"
        ),

        "Details":
            f"Difference: {difference:.2f}"
    })

    expense_categories = [
        "Cost of Goods Sold",
        "Operating Expenses",
        "Depreciation & Amortisation",
        "Finance Costs",
        "Income Tax",
        "Other Operating Expenses",
        "Other Non-Operating Expenses"
    ]

    positive_expenses = df[
        df["category"].isin(expense_categories)
        & df["amount"].gt(0)
    ]

    controls.append({

        "Control": "Expense Sign Convention",

        "Status": (
            "PASS"
            if positive_expenses.empty
            else "REVIEW"
        ),

        "Details":
            f"{len(positive_expenses)} positive "
            "expense records detected."
    })

    income_categories = [
        "Revenue",
        "Other Operating Income",
        "Finance Income",
        "Other Non-Operating Income"
    ]

    negative_income = df[
        df["category"].isin(income_categories)
        & df["amount"].lt(0)
    ]

    controls.append({

        "Control": "Income Sign Convention",

        "Status": (
            "PASS"
            if negative_income.empty
            else "REVIEW"
        ),

        "Details":
            f"{len(negative_income)} negative "
            "income records detected."
    })

    excluded = df[
        df["category"].eq("Excluded")
    ]

    controls.append({

        "Control": "Excluded Financial Records",

        "Status": (
            "PASS"
            if excluded.empty
            else "REVIEW"
        ),

        "Details":
            f"{len(excluded)} excluded records; "
            f"net amount: "
            f"{excluded['amount'].sum():.2f}"
    })

    controls.append({

        "Control": "Revenue Availability",

        "Status": (
            "PASS"
            if results["Revenue"] > 0
            else "REVIEW"
        ),

        "Details":
            f"Revenue: {results['Revenue']:.2f}"
    })

    return pd.DataFrame(controls)
