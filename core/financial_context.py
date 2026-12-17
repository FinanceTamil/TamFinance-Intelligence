
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from core.financial_engine import (
    validate_engine_input,
    calculate_executive_summary,
    calculate_monthly_performance,
    generate_financial_controls
)

from core.budget_engine import (
    calculate_budget_summary,
    generate_budget_reconciliation
)

from core.forecasting_engine import (
    assess_forecast_readiness,
    generate_financial_forecast,
    calculate_forecast_summary
)

from core.scenario_engine import (
    get_default_scenarios,
    generate_scenario_forecasts,
    calculate_scenario_comparison
)

from core.risk_engine import (
    generate_risk_alerts,
    calculate_risk_summary,
    generate_anomaly_coverage
)


# ==========================================
# CONTEXT CONFIGURATION
# ==========================================

CONTEXT_VERSION = "1.0"

MAX_ACCOUNT_RECORDS = 15

MAX_RISK_ALERTS = 20

MAX_MONTHLY_PERIODS = 24


# ==========================================
# JSON SERIALISATION
# ==========================================

def make_json_safe(value):

    if value is None or value is pd.NA:
        return None

    if value is pd.NaT:
        return None

    if isinstance(value, pd.DataFrame):

        return make_json_safe(
            value.to_dict(orient="records")
        )

    if isinstance(value, pd.Series):

        return make_json_safe(
            value.to_dict()
        )

    if isinstance(value, dict):

        return {
            str(key): make_json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):

        return [
            make_json_safe(item)
            for item in value
        ]

    if isinstance(value, np.ndarray):

        return make_json_safe(
            value.tolist()
        )

    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    if isinstance(value, (int, np.integer)):
        return int(value)

    if isinstance(value, (float, np.floating)):

        if not np.isfinite(value):
            return None

        return float(value)

    if isinstance(value, pd.Period):
        return str(value)

    if isinstance(value, (datetime, pd.Timestamp)):
        return value.isoformat()

    if isinstance(value, str):
        return value

    return str(value)


# ==========================================
# STANDARD CONTEXT STRUCTURE
# ==========================================

def available_context(
    source,
    data,
    limitations=None
):

    return {
        "available": True,
        "source": source,
        "data": make_json_safe(data),
        "limitations": limitations or []
    }


def unavailable_context(
    source,
    reason
):

    return {
        "available": False,
        "source": source,
        "reason": str(reason),
        "data": None,
        "limitations": []
    }


# ==========================================
# FINANCIAL PERFORMANCE CONTEXT
# ==========================================

def build_performance_context(df):

    summary = calculate_executive_summary(df)

    monthly = calculate_monthly_performance(df)

    monthly = monthly.sort_values("Period")

    first = monthly.iloc[0]

    latest = monthly.iloc[-1]

    changes = {}

    metrics = [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "EBIT",
        "Net Profit"
    ]

    for metric in metrics:

        initial_value = float(first[metric])

        final_value = float(latest[metric])

        difference = final_value - initial_value

        percentage = (
            difference / abs(initial_value) * 100
            if initial_value != 0
            else None
        )

        changes[metric] = {
            "First Period Value": initial_value,
            "Latest Period Value": final_value,
            "Absolute Change": difference,
            "Percentage Change": percentage
        }

    margin_changes = {}

    for metric in [
        "Gross Margin",
        "EBITDA Margin",
        "Operating Margin",
        "Net Profit Margin"
    ]:

        margin_changes[metric] = {
            "First Period": first[metric],
            "Latest Period": latest[metric],
            "Change in Percentage Points": (
                latest[metric] - first[metric]
            )
        }

    data = {
        "Financial Summary": summary,
        "First-to-Last Period Changes": changes,
        "Margin Changes": margin_changes,
        "Latest Monthly Performance": latest,
        "Monthly Financial History": monthly.tail(
            MAX_MONTHLY_PERIODS
        ),
        "Total Historical Months": len(monthly)
    }

    return available_context(
        source="Financial Performance Engine",
        data=data,
        limitations=[
            "Results depend on uploaded and approved records.",
            "Missing financial categories are treated as zero.",
            "First-to-last changes are not annual growth rates.",
            "Reporting completeness is not independently verified.",
            "Monthly history is limited to the latest 24 observations."
        ]
    )


# ==========================================
# REVENUE COMPOSITION
# ==========================================

def build_revenue_context(df):

    revenue = df.loc[
        df["category"].eq("Revenue")
    ]

    if revenue.empty:

        return unavailable_context(
            "Revenue Composition",
            "No classified revenue records."
        )

    accounts = (
        revenue.groupby(
            "account",
            as_index=False
        )["amount"]
        .sum()
        .rename(columns={
            "account": "Account",
            "amount": "Revenue"
        })
        .sort_values(
            "Revenue",
            ascending=False
        )
    )

    total = float(
        accounts["Revenue"].sum()
    )

    valid_shares = (
        total > 0
        and not accounts["Revenue"].lt(0).any()
    )

    accounts["Revenue Share %"] = (
        accounts["Revenue"] / total * 100
        if valid_shares
        else np.nan
    )

    data = {
        "Total Revenue": total,
        "Revenue Accounts": len(accounts),
        "Top Revenue Accounts": accounts.head(
            MAX_ACCOUNT_RECORDS
        ),
        "Largest Revenue Account": (
            accounts.iloc[0].to_dict()
        )
    }

    return available_context(
        source="Revenue Composition",
        data=data,
        limitations=[
            "Account concentration is not customer concentration.",
            "Revenue share is unavailable when net account revenue is negative.",
            "Only the largest 15 revenue accounts are included."
        ]
    )


# ==========================================
# COST STRUCTURE CONTEXT
# ==========================================

def build_cost_context(df):

    operating = df.loc[
        df["category"].eq(
            "Operating Expenses"
        )
    ].copy()

    if operating.empty:

        return unavailable_context(
            "Operating Cost Analysis",
            "No classified operating expense records."
        )

    operating["Cost"] = -operating["amount"]

    accounts = (
        operating.groupby(
            "account",
            as_index=False
        )["Cost"]
        .sum()
        .rename(columns={
            "account": "Account"
        })
        .sort_values(
            "Cost",
            ascending=False
        )
    )

    total = float(
        accounts["Cost"].sum()
    )

    valid_shares = (
        total > 0
        and not accounts["Cost"].lt(0).any()
    )

    accounts["Share of OPEX %"] = (
        accounts["Cost"] / total * 100
        if valid_shares
        else np.nan
    )

    departments = pd.DataFrame()

    if "department" in operating.columns:

        departments = (
            operating.groupby(
                "department",
                as_index=False
            )["Cost"]
            .sum()
            .rename(columns={
                "department": "Department"
            })
            .sort_values(
                "Cost",
                ascending=False
            )
        )

    data = {
        "Total Operating Expenses": total,
        "Operating Expense Accounts": len(accounts),
        "Top Operating Expenses": accounts.head(
            MAX_ACCOUNT_RECORDS
        ),
        "Largest Operating Expense": (
            accounts.iloc[0].to_dict()
        ),
        "Department Operating Expenses": (
            departments.head(MAX_ACCOUNT_RECORDS)
        )
    }

    return available_context(
        source="Operating Cost Analysis",
        data=data,
        limitations=[
            "Operating expenses exclude COGS, depreciation, interest and tax.",
            "Expense credits and reversals can affect cost composition.",
            "Cost size alone does not establish inefficiency.",
            "Department allocations depend on uploaded data."
        ]
    )


# ==========================================
# BUDGET INTELLIGENCE CONTEXT
# ==========================================

def build_budget_context(
    actual_df,
    budget_df=None
):

    if budget_df is None or budget_df.empty:

        return unavailable_context(
            "Budget Intelligence Engine",
            "No confirmed budget dataset is available."
        )

    try:

        summary = calculate_budget_summary(
            actual_df,
            budget_df
        )

    except (ValueError, KeyError) as error:

        return unavailable_context(
            "Budget Intelligence Engine",
            error
        )

    return available_context(
        source="Budget Intelligence Engine",
        data={
            "Budget Summary": summary
        },
        limitations=[
            "Budget comparisons require reconciled actual and budget records.",
            "Variances are not proof of their underlying business causes.",
            "Budget assumptions have not been independently verified."
        ]
    )


# ==========================================
# FORECASTING CONTEXT
# ==========================================

def build_forecast_context(
    df,
    horizon=6,
    method="Driver-Based",
    assumptions=None
):

    readiness = assess_forecast_readiness(df)

    try:

        forecast = generate_financial_forecast(
            df=df,
            method=method,
            horizon=horizon,
            assumptions=assumptions
        )

        summary = calculate_forecast_summary(
            forecast
        )

    except (ValueError, KeyError) as error:

        return unavailable_context(
            "Forecasting Intelligence Engine",
            error
        )

    data = {
        "Forecast Method": method,
        "Forecast Horizon": horizon,
        "Forecast Summary": summary,
        "Forecast Readiness": readiness,
        "Monthly Forecast": forecast,
        "Assumption Source": (
            "User-provided assumptions"
            if assumptions is not None
            else "Engine defaults"
        ),
        "User Assumptions": assumptions
    }

    if method == "Driver-Based":

        from core.forecasting_engine import (
            validate_forecast_assumptions
        )

        data["Effective Driver Assumptions"] = (
            validate_forecast_assumptions(
                assumptions
            )
        )

    return available_context(
        source="Forecasting Intelligence Engine",
        data=data,
        limitations=[
            "Forecasts are projections, not guaranteed outcomes.",
            "Default assumptions are illustrative, not management guidance.",
            "The forecast is not independently validated by this context engine.",
            "No cash flow or balance-sheet forecast is included."
        ]
    )


# ==========================================
# SCENARIO INTELLIGENCE CONTEXT
# ==========================================

def build_scenario_context(
    df,
    horizon=6,
    scenarios=None
):

    if scenarios is None:

        scenarios = get_default_scenarios()

        assumption_source = (
            "Default illustrative scenarios"
        )

    else:

        assumption_source = (
            "User-provided scenarios"
        )

    try:

        forecasts = generate_scenario_forecasts(
            df=df,
            scenarios=scenarios,
            horizon=horizon
        )

        comparison = calculate_scenario_comparison(
            forecasts
        )

    except (ValueError, KeyError) as error:

        return unavailable_context(
            "Scenario Intelligence Engine",
            error
        )

    return available_context(
        source="Scenario Intelligence Engine",
        data={
            "Scenario Horizon": horizon,
            "Assumption Source": assumption_source,
            "Scenario Assumptions": scenarios,
            "Scenario Comparison": comparison
        },
        limitations=[
            "Scenarios are deterministic conditional projections.",
            "No probability is assigned to individual scenarios.",
            "Default scenarios are not company-approved forecasts.",
            "Scenario outputs are limited to income statement performance."
        ]
    )


# ==========================================
# RISK INTELLIGENCE CONTEXT
# ==========================================

def build_risk_context(
    df,
    thresholds=None
):

    alerts = generate_risk_alerts(
        df,
        thresholds
    )

    summary = calculate_risk_summary(
        alerts
    )

    coverage = generate_anomaly_coverage(
        df,
        thresholds
    )

    eligible_accounts = int(
        coverage["Monitoring Status"]
        .eq("Available")
        .sum()
    )

    data = {
        "Risk Summary": summary,
        "Priority Risk Alerts": alerts.head(
            MAX_RISK_ALERTS
        ),
        "Total Risk Alerts": len(alerts),
        "Included Risk Alerts": min(
            len(alerts),
            MAX_RISK_ALERTS
        ),
        "Monitored Accounts": len(coverage),
        "Eligible Anomaly Accounts": (
            eligible_accounts
        ),
        "Eligible Anomaly Observations": int(
            coverage[
                "Eligible Anomaly Observations"
            ].sum()
        ),
        "Monitoring Coverage": coverage.head(
            MAX_ACCOUNT_RECORDS
        )
    }

    return available_context(
        source="Risk Intelligence Engine",
        data=data,
        limitations=[
            "Risk alerts identify investigation priorities.",
            "Alerts do not establish fraud or insolvency.",
            "Alert counts are not financial distress probabilities.",
            "Only the highest-priority 20 alerts are included.",
            "Historical monitoring is subject to data availability."
        ]
    )


# ==========================================
# FINANCIAL CONTROL CONTEXT
# ==========================================

def build_control_context(df):

    controls = generate_financial_controls(df)

    data = {
        "Passed Controls": int(
            controls["Status"].eq("PASS").sum()
        ),
        "Review Controls": int(
            controls["Status"].eq("REVIEW").sum()
        ),
        "Failed Controls": int(
            controls["Status"].eq("FAIL").sum()
        ),
        "Financial Controls": controls
    }

    return available_context(
        source="Financial Control Engine",
        data=data,
        limitations=[
            "Arithmetic reconciliation is not an external audit.",
            "Controls do not establish accounting compliance.",
            "Source record accuracy remains the user's responsibility."
        ]
    )


# ==========================================
# DATA AVAILABILITY AND LIMITATIONS
# ==========================================

def build_data_availability(df):

    categories = sorted(
        df["category"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    periods = sorted(
        df.loc[
            df["statement"].eq("Income Statement"),
            "period"
        ]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    missing_periods = []

    if periods:

        expected = pd.period_range(
            periods[0],
            periods[-1],
            freq="M"
        ).astype(str)

        missing_periods = sorted(
            set(expected) - set(periods)
        )

    return {
        "Financial Records": len(df),
        "Financial Accounts": int(
            df["account"].nunique()
        ),
        "Reporting Months": len(periods),
        "First Reporting Period": (
            periods[0] if periods else None
        ),
        "Latest Reporting Period": (
            periods[-1] if periods else None
        ),
        "Missing Reporting Months": missing_periods,
        "Available Financial Categories": categories,
        "Income Statement Analysis": True,
        "Balance Sheet Analysis": False,
        "Cash Flow Analysis": False,
        "Working Capital Analysis": False,
        "Customer-Level Concentration": False,
        "Transaction-Level Fraud Detection": False
    }


# ==========================================
# UNIVERSAL FINANCIAL CONTEXT
# ==========================================

def build_financial_context(
    df,
    company,
    industry,
    currency,
    budget_df=None,
    forecast_horizon=6,
    forecast_method="Driver-Based",
    forecast_assumptions=None,
    scenarios=None,
    risk_thresholds=None
):

    validate_engine_input(df)

    if not str(company).strip():

        raise ValueError(
            "Company name is required."
        )

    if not str(currency).strip():

        raise ValueError(
            "Reporting currency is required."
        )

    context = {
        "Context Version": CONTEXT_VERSION,

        "Generated At": datetime.now(
            timezone.utc
        ).isoformat(),

        "Company": {
            "Name": str(company),
            "Industry": str(industry),
            "Reporting Currency": str(currency)
        },

        "Data Availability": (
            build_data_availability(df)
        ),

        "Financial Modules": {

            "Performance": (
                build_performance_context(df)
            ),

            "Revenue": (
                build_revenue_context(df)
            ),

            "Costs": (
                build_cost_context(df)
            ),

            "Budget": (
                build_budget_context(
                    df,
                    budget_df
                )
            ),

            "Forecast": (
                build_forecast_context(
                    df=df,
                    horizon=forecast_horizon,
                    method=forecast_method,
                    assumptions=forecast_assumptions
                )
            ),

            "Scenarios": (
                build_scenario_context(
                    df=df,
                    horizon=forecast_horizon,
                    scenarios=scenarios
                )
            ),

            "Risk": (
                build_risk_context(
                    df,
                    risk_thresholds
                )
            ),

            "Controls": (
                build_control_context(df)
            )
        },

        "Global Limitations": [
            "All financial results depend on supplied data and approved classifications.",
            "No external company information has been independently verified.",
            "Amounts use the selected reporting currency without FX conversion.",
            "Actual results must be distinguished from projections.",
            "Missing information must not be fabricated.",
            "Financial recommendations require management review."
        ]
    }

    return make_json_safe(context)


# ==========================================
# CONTEXT AVAILABILITY SUMMARY
# ==========================================

def summarise_context_availability(context):

    modules = context.get(
        "Financial Modules",
        {}
    )

    rows = []

    for name, module in modules.items():

        rows.append({
            "Financial Module": name,
            "Source": module.get("source"),
            "Status": (
                "Available"
                if module.get("available")
                else "Unavailable"
            ),
            "Details": (
                "Financial context generated."
                if module.get("available")
                else module.get(
                    "reason",
                    "Not available."
                )
            )
        })

    return pd.DataFrame(rows)


# ==========================================
# SELECTED CONTEXT EXTRACTION
# ==========================================

def select_financial_context(
    context,
    modules=None,
    anonymise_company=False
):

    if modules is None:

        modules = list(
            context["Financial Modules"]
        )

    unknown = (
        set(modules)
        - set(context["Financial Modules"])
    )

    if unknown:

        raise ValueError(
            f"Unknown context modules: {sorted(unknown)}"
        )

    selected = {
        "Context Version": context[
            "Context Version"
        ],

        "Generated At": context[
            "Generated At"
        ],

        "Company": dict(
            context["Company"]
        ),

        "Data Availability": context[
            "Data Availability"
        ],

        "Financial Modules": {
            name: context["Financial Modules"][name]
            for name in modules
        },

        "Global Limitations": context[
            "Global Limitations"
        ]
    }

    if anonymise_company:

        selected["Company"]["Name"] = (
            "Anonymised Company"
        )

    return make_json_safe(selected)


# ==========================================
# STRICT JSON EXPORT
# ==========================================

def serialise_financial_context(
    context,
    indent=2
):

    return json.dumps(
        make_json_safe(context),
        indent=indent,
        ensure_ascii=False,
        allow_nan=False
    )
