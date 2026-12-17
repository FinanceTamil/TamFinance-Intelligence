
import numpy as np
import pandas as pd

from core.financial_engine import (
    PNL_CATEGORIES,
    validate_engine_input,
    calculate_monthly_performance
)


# ==========================================
# FORECAST CONFIGURATION
# ==========================================

FORECAST_METHODS = [
    "Historical Average",
    "Linear Trend",
    "Driver-Based"
]

FORECAST_HORIZONS = [3, 6, 12]

DEFAULT_ASSUMPTIONS = {
    "revenue_growth": 5.0,
    "gross_margin": 77.0,
    "opex_growth": 2.0,
    "tax_rate": 25.0
}

FORECAST_COLUMNS = [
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
    "Net Profit",
    "Gross Margin",
    "EBITDA Margin",
    "Operating Margin",
    "Net Profit Margin"
]


# ==========================================
# PREPARE HISTORICAL FINANCIAL DATA
# ==========================================

def prepare_forecast_history(df):

    validate_engine_input(df)

    history = calculate_monthly_performance(
        df
    ).copy()

    history["Period"] = pd.PeriodIndex(
        history["Period"].astype(str),
        freq="M"
    )

    history = history.sort_values(
        "Period"
    ).reset_index(drop=True)

    if history.empty:

        raise ValueError(
            "No historical financial data available."
        )

    if history["Period"].duplicated().any():

        raise ValueError(
            "Duplicate historical reporting periods."
        )

    return history


# ==========================================
# HISTORICAL DATA QUALITY
# ==========================================

def assess_forecast_readiness(df):

    history = prepare_forecast_history(df)

    expected_periods = pd.period_range(
        start=history["Period"].min(),
        end=history["Period"].max(),
        freq="M"
    )

    available_periods = set(
        history["Period"]
    )

    missing_periods = [
        str(period)
        for period in expected_periods
        if period not in available_periods
    ]

    months = len(history)

    warnings = []

    if months < 6:

        warnings.append(
            "Limited historical data. "
            "Forecast reliability cannot be established."
        )

    if months < 12:

        warnings.append(
            "Less than one year of history. "
            "Seasonal patterns cannot be assessed."
        )

    if missing_periods:

        warnings.append(
            "Historical reporting periods are missing."
        )

    if history["Revenue"].le(0).any():

        warnings.append(
            "Zero or negative historical revenue detected."
        )

    if history["Operating Expenses"].gt(0).any():

        warnings.append(
            "Positive net operating expenses detected. "
            "Review the accounting sign convention."
        )

    return {
        "Historical Months": months,

        "First Period": str(
            history["Period"].min()
        ),

        "Latest Period": str(
            history["Period"].max()
        ),

        "Missing Periods": missing_periods,

        "Historical Average Available": (
            months >= 1
        ),

        "Linear Trend Available": (
            months >= 6
            and not missing_periods
        ),

        "Driver-Based Available": (
            months >= 1
            and history.iloc[-1]["Revenue"] > 0
            and history.iloc[-1][
                "Operating Expenses"
            ] <= 0
        ),

        "Warnings": warnings
    }


# ==========================================
# FORECAST ASSUMPTION VALIDATION
# ==========================================

def validate_forecast_assumptions(
    assumptions
):

    validated = DEFAULT_ASSUMPTIONS.copy()

    if assumptions is not None:

        unknown = set(assumptions) - set(
            DEFAULT_ASSUMPTIONS
        )

        if unknown:

            raise ValueError(
                f"Unknown assumptions: {unknown}"
            )

        validated.update(assumptions)

    for key, value in validated.items():

        try:

            validated[key] = float(value)

        except (TypeError, ValueError):

            raise ValueError(
                f"Invalid assumption: {key}"
            )

        if not np.isfinite(validated[key]):

            raise ValueError(
                f"Non-finite assumption: {key}"
            )

    if not -100 < validated[
        "revenue_growth"
    ] <= 100:

        raise ValueError(
            "Monthly revenue growth must be "
            "greater than -100% and at most 100%."
        )

    if not 0 <= validated[
        "gross_margin"
    ] <= 100:

        raise ValueError(
            "Gross margin must be between 0% and 100%."
        )

    if not -100 < validated[
        "opex_growth"
    ] <= 100:

        raise ValueError(
            "Monthly operating expense growth must "
            "be greater than -100% and at most 100%."
        )

    if not 0 <= validated[
        "tax_rate"
    ] <= 100:

        raise ValueError(
            "Tax rate must be between 0% and 100%."
        )

    return validated


# ==========================================
# SAFE FINANCIAL RATIOS
# ==========================================

def forecast_margin(
    numerator,
    revenue
):

    if revenue <= 0:

        return np.nan

    return numerator / revenue * 100


# ==========================================
# CALCULATE FORECAST INCOME STATEMENT
# ==========================================

def build_forecast_statement(values):

    result = {
        category: float(
            values.get(category, 0)
        )
        for category in PNL_CATEGORIES
    }

    result["Gross Profit"] = (
        result["Revenue"]
        + result["Cost of Goods Sold"]
    )

    result["EBITDA"] = (
        result["Gross Profit"]
        + result["Operating Expenses"]
        + result["Other Operating Income"]
        + result["Other Operating Expenses"]
    )

    result["EBIT"] = (
        result["EBITDA"]
        + result["Depreciation & Amortisation"]
    )

    result["EBT"] = (
        result["EBIT"]
        + result["Finance Income"]
        + result["Finance Costs"]
        + result["Other Non-Operating Income"]
        + result["Other Non-Operating Expenses"]
    )

    result["Net Profit"] = (
        result["EBT"]
        + result["Income Tax"]
    )

    result["Gross Margin"] = forecast_margin(
        result["Gross Profit"],
        result["Revenue"]
    )

    result["EBITDA Margin"] = forecast_margin(
        result["EBITDA"],
        result["Revenue"]
    )

    result["Operating Margin"] = forecast_margin(
        result["EBIT"],
        result["Revenue"]
    )

    result["Net Profit Margin"] = forecast_margin(
        result["Net Profit"],
        result["Revenue"]
    )

    return result


# ==========================================
# HISTORICAL AVERAGE FORECAST
# ==========================================

def generate_average_forecast(
    history,
    horizon,
    lookback=3
):

    if not isinstance(lookback, int) or lookback < 1:

        raise ValueError(
            "Lookback must be a positive integer."
        )

    recent = history.tail(lookback)

    averages = {
        category: float(
            recent[category].mean()
        )
        for category in PNL_CATEGORIES
    }

    rows = []

    for month in range(1, horizon + 1):

        statement = build_forecast_statement(
            averages
        )

        statement["Period"] = str(
            history["Period"].max() + month
        )

        statement["Method"] = (
            "Historical Average"
        )

        rows.append(statement)

    return pd.DataFrame(rows)


# ==========================================
# LINEAR TREND FORECAST
# ==========================================

def generate_linear_forecast(
    history,
    horizon
):

    if len(history) < 6:

        raise ValueError(
            "Linear trend forecasting requires "
            "at least six historical months."
        )

    expected = pd.period_range(
        history["Period"].min(),
        history["Period"].max(),
        freq="M"
    )

    if len(expected) != len(history):

        raise ValueError(
            "Linear forecasting requires "
            "consecutive historical months."
        )

    x = np.arange(
        len(history),
        dtype=float
    )

    coefficients = {}

    for category in PNL_CATEGORIES:

        y = history[category].to_numpy(
            dtype=float
        )

        slope, intercept = np.polyfit(
            x,
            y,
            1
        )

        coefficients[category] = (
            slope,
            intercept
        )

    rows = []

    for month in range(1, horizon + 1):

        future_x = (
            len(history) - 1 + month
        )

        values = {}

        for category in PNL_CATEGORIES:

            slope, intercept = (
                coefficients[category]
            )

            values[category] = float(
                slope * future_x + intercept
            )

        statement = build_forecast_statement(
            values
        )

        statement["Period"] = str(
            history["Period"].max() + month
        )

        statement["Method"] = "Linear Trend"

        rows.append(statement)

    return pd.DataFrame(rows)


# ==========================================
# DRIVER-BASED FINANCIAL FORECAST
# ==========================================

def generate_driver_forecast(
    history,
    horizon,
    assumptions=None
):

    assumptions = (
        validate_forecast_assumptions(
            assumptions
        )
    )

    latest = history.iloc[-1]

    revenue = float(
        latest["Revenue"]
    )

    operating_expenses = float(
        latest["Operating Expenses"]
    )

    if revenue <= 0:

        raise ValueError(
            "Driver-based forecasting requires "
            "positive latest-month revenue."
        )

    if operating_expenses > 0:

        raise ValueError(
            "Review the operating expense "
            "sign convention before forecasting."
        )

    revenue_growth = (
        assumptions["revenue_growth"] / 100
    )

    gross_margin = (
        assumptions["gross_margin"] / 100
    )

    opex_growth = (
        assumptions["opex_growth"] / 100
    )

    tax_rate = (
        assumptions["tax_rate"] / 100
    )

    fixed_categories = [
        "Other Operating Income",
        "Other Operating Expenses",
        "Depreciation & Amortisation",
        "Finance Income",
        "Finance Costs",
        "Other Non-Operating Income",
        "Other Non-Operating Expenses"
    ]

    rows = []

    for month in range(1, horizon + 1):

        revenue *= (
            1 + revenue_growth
        )

        operating_expenses *= (
            1 + opex_growth
        )

        cogs = -revenue * (
            1 - gross_margin
        )

        values = {
            "Revenue": revenue,

            "Cost of Goods Sold": cogs,

            "Operating Expenses":
                operating_expenses,

            "Income Tax": 0.0
        }

        for category in fixed_categories:

            values[category] = float(
                latest[category]
            )

        pre_tax = build_forecast_statement(
            values
        )

        values["Income Tax"] = (
            -max(pre_tax["EBT"], 0)
            * tax_rate
        )

        statement = build_forecast_statement(
            values
        )

        statement["Period"] = str(
            history["Period"].max() + month
        )

        statement["Method"] = "Driver-Based"

        rows.append(statement)

    return pd.DataFrame(rows)


# ==========================================
# MAIN FORECAST GENERATOR
# ==========================================

def generate_financial_forecast(
    df,
    method="Driver-Based",
    horizon=6,
    assumptions=None,
    lookback=3
):

    if method not in FORECAST_METHODS:

        raise ValueError(
            f"Unsupported forecast method: {method}"
        )

    if horizon not in FORECAST_HORIZONS:

        raise ValueError(
            "Forecast horizon must be "
            "3, 6 or 12 months."
        )

    history = prepare_forecast_history(df)

    readiness = assess_forecast_readiness(df)

    if method == "Historical Average":

        forecast = generate_average_forecast(
            history,
            horizon,
            lookback
        )

    elif method == "Linear Trend":

        if not readiness[
            "Linear Trend Available"
        ]:

            raise ValueError(
                "Insufficient consecutive historical "
                "data for linear trend forecasting."
            )

        forecast = generate_linear_forecast(
            history,
            horizon
        )

    else:

        if not readiness[
            "Driver-Based Available"
        ]:

            raise ValueError(
                "Historical data is unsuitable "
                "for driver-based forecasting."
            )

        forecast = generate_driver_forecast(
            history,
            horizon,
            assumptions
        )

    ordered_columns = (
        ["Period", "Method"]
        + FORECAST_COLUMNS
    )

    forecast = forecast[
        ordered_columns
    ]

    monetary_columns = [
        column
        for column in FORECAST_COLUMNS
        if column not in [
            "Gross Margin",
            "EBITDA Margin",
            "Operating Margin",
            "Net Profit Margin"
        ]
    ]

    if not np.isfinite(
        forecast[monetary_columns].to_numpy(
            dtype=float
        )
    ).all():

        raise ValueError(
            "Forecast contains non-finite amounts."
        )

    return forecast


# ==========================================
# EXECUTIVE FORECAST SUMMARY
# ==========================================

def calculate_forecast_summary(forecast):

    if forecast.empty:

        raise ValueError(
            "Forecast dataset is empty."
        )

    revenue = float(
        forecast["Revenue"].sum()
    )

    gross_profit = float(
        forecast["Gross Profit"].sum()
    )

    ebitda = float(
        forecast["EBITDA"].sum()
    )

    ebit = float(
        forecast["EBIT"].sum()
    )

    net_profit = float(
        forecast["Net Profit"].sum()
    )

    return {

        "Forecast Months": len(forecast),

        "First Period":
            forecast["Period"].iloc[0],

        "Latest Period":
            forecast["Period"].iloc[-1],

        "Revenue": revenue,

        "Gross Profit": gross_profit,

        "EBITDA": ebitda,

        "EBIT": ebit,

        "Net Profit": net_profit,

        "Gross Margin": forecast_margin(
            gross_profit,
            revenue
        ),

        "EBITDA Margin": forecast_margin(
            ebitda,
            revenue
        ),

        "Net Profit Margin": forecast_margin(
            net_profit,
            revenue
        ),

        "Loss-Making Months": int(
            forecast["Net Profit"].lt(0).sum()
        )
    }


# ==========================================
# HISTORICAL AND FORECAST DATA COMBINATION
# ==========================================

def combine_actual_and_forecast(
    df,
    forecast
):

    history = prepare_forecast_history(
        df
    ).copy()

    history["Period"] = (
        history["Period"].astype(str)
    )

    history["Data Type"] = "Actual"

    projected = forecast.copy()

    projected["Data Type"] = "Forecast"

    columns = [
        "Period",
        "Data Type"
    ] + FORECAST_COLUMNS

    combined = pd.concat(
        [
            history[columns],
            projected[columns]
        ],
        ignore_index=True
    )

    return combined.sort_values(
        "Period"
    ).reset_index(drop=True)


# ==========================================
# FORECAST FINANCIAL CONTROLS
# ==========================================

def generate_forecast_controls(
    df,
    forecast
):

    history = prepare_forecast_history(df)

    readiness = assess_forecast_readiness(df)

    controls = []

    expected_periods = pd.period_range(
        start=history["Period"].max() + 1,
        periods=len(forecast),
        freq="M"
    ).astype(str).tolist()

    actual_periods = (
        forecast["Period"]
        .astype(str)
        .tolist()
    )

    controls.append({
        "Control": "Forecast Period Continuity",

        "Status": (
            "PASS"
            if expected_periods == actual_periods
            else "FAIL"
        ),

        "Details":
            "Forecast starts immediately after "
            "the latest historical month."
    })

    category_total = forecast[
        PNL_CATEGORIES
    ].sum(axis=1)

    difference = (
        category_total
        - forecast["Net Profit"]
    ).abs().max()

    controls.append({
        "Control": "Profit Reconciliation",

        "Status": (
            "PASS"
            if difference <= 0.01
            else "FAIL"
        ),

        "Details":
            f"Maximum difference: {difference:.4f}"
    })

    controls.append({
        "Control": "Historical Data Sufficiency",

        "Status": (
            "PASS"
            if readiness["Historical Months"] >= 12
            else "REVIEW"
        ),

        "Details": (
            f"{readiness['Historical Months']} "
            "historical months available. "
            "This is a coverage check, not an "
            "assessment of predictive accuracy."
        )
    })

    controls.append({
        "Control": "Historical Period Completeness",

        "Status": (
            "PASS"
            if not readiness["Missing Periods"]
            else "REVIEW"
        ),

        "Details": (
            f"{len(readiness['Missing Periods'])} "
            "missing historical months."
        )
    })

    negative_revenue = int(
        forecast["Revenue"].lt(0).sum()
    )

    controls.append({
        "Control": "Revenue Plausibility",

        "Status": (
            "PASS"
            if negative_revenue == 0
            else "REVIEW"
        ),

        "Details": (
            f"{negative_revenue} months with "
            "negative projected revenue."
        )
    })

    expense_categories = [
        "Cost of Goods Sold",
        "Operating Expenses",
        "Depreciation & Amortisation",
        "Other Operating Expenses",
        "Finance Costs",
        "Other Non-Operating Expenses",
        "Income Tax"
    ]

    positive_expenses = int(
        forecast[expense_categories]
        .gt(0)
        .sum()
        .sum()
    )

    controls.append({
        "Control": "Expense Sign Convention",

        "Status": (
            "PASS"
            if positive_expenses == 0
            else "REVIEW"
        ),

        "Details": (
            f"{positive_expenses} positive "
            "projected expense values."
        )
    })

    return pd.DataFrame(controls)
