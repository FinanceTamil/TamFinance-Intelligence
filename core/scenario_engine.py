
import numpy as np
import pandas as pd

from core.forecasting_engine import (
    prepare_forecast_history,
    generate_financial_forecast,
    calculate_forecast_summary,
    validate_forecast_assumptions
)


# ==========================================
# DEFAULT SCENARIO CONFIGURATION
# ==========================================

DEFAULT_SCENARIOS = {

    "Base Case": {
        "revenue_growth": 5.0,
        "gross_margin": 77.0,
        "opex_growth": 2.0,
        "tax_rate": 25.0
    },

    "Bull Case": {
        "revenue_growth": 10.0,
        "gross_margin": 82.0,
        "opex_growth": 1.0,
        "tax_rate": 25.0
    },

    "Bear Case": {
        "revenue_growth": -5.0,
        "gross_margin": 70.0,
        "opex_growth": 5.0,
        "tax_rate": 25.0
    }
}

SCENARIO_METRICS = [
    "Revenue",
    "Gross Profit",
    "EBITDA",
    "EBIT",
    "Net Profit"
]

SCENARIO_DRIVERS = [
    "revenue_growth",
    "gross_margin",
    "opex_growth",
    "tax_rate"
]


# ==========================================
# SCENARIO CONFIGURATION
# ==========================================

def get_default_scenarios():

    return {
        name: assumptions.copy()
        for name, assumptions
        in DEFAULT_SCENARIOS.items()
    }


def validate_scenarios(scenarios):

    if not isinstance(scenarios, dict):

        raise ValueError(
            "Scenarios must be a dictionary."
        )

    if not scenarios:

        raise ValueError(
            "At least one scenario is required."
        )

    if "Base Case" not in scenarios:

        raise ValueError(
            "A Base Case scenario is required "
            "for financial comparison."
        )

    validated = {}

    for name, assumptions in scenarios.items():

        if not isinstance(name, str):

            raise ValueError(
                "Scenario names must be strings."
            )

        if not name.strip():

            raise ValueError(
                "Scenario names cannot be empty."
            )

        if not isinstance(assumptions, dict):

            raise ValueError(
                f"Invalid assumptions for {name}."
            )

        missing = (
            set(SCENARIO_DRIVERS)
            - set(assumptions)
        )

        if missing:

            raise ValueError(
                f"Missing assumptions for "
                f"{name}: {sorted(missing)}"
            )

        validated[name] = (
            validate_forecast_assumptions(
                assumptions
            )
        )

    return validated


# ==========================================
# GENERATE MULTIPLE SCENARIOS
# ==========================================

def generate_scenario_forecasts(
    df,
    scenarios=None,
    horizon=6
):

    if scenarios is None:

        scenarios = get_default_scenarios()

    scenarios = validate_scenarios(
        scenarios
    )

    results = []

    for name, assumptions in scenarios.items():

        forecast = generate_financial_forecast(
            df=df,
            method="Driver-Based",
            horizon=horizon,
            assumptions=assumptions
        )

        forecast["Scenario"] = name

        results.append(forecast)

    return pd.concat(
        results,
        ignore_index=True
    )


# ==========================================
# EXECUTIVE SCENARIO COMPARISON
# ==========================================

def calculate_scenario_comparison(
    scenario_forecasts
):

    if scenario_forecasts.empty:

        raise ValueError(
            "No scenario forecasts available."
        )

    results = []

    for name, group in (
        scenario_forecasts.groupby(
            "Scenario",
            sort=False
        )
    ):

        group = group.sort_values(
            "Period"
        )

        summary = calculate_forecast_summary(
            group
        )

        results.append({

            "Scenario": name,

            **summary
        })

    comparison = pd.DataFrame(results)

    base = comparison.loc[
        comparison["Scenario"].eq(
            "Base Case"
        )
    ]

    if len(base) != 1:

        raise ValueError(
            "Exactly one Base Case "
            "summary is required."
        )

    base = base.iloc[0]

    for metric in SCENARIO_METRICS:

        difference = (
            comparison[metric]
            - base[metric]
        )

        comparison[
            f"{metric} vs Base"
        ] = difference

        if base[metric] != 0:

            comparison[
                f"{metric} vs Base %"
            ] = (
                difference
                / abs(base[metric])
                * 100
            )

        else:

            comparison[
                f"{metric} vs Base %"
            ] = np.nan

    return comparison


# ==========================================
# SENSITIVITY ANALYSIS
# ==========================================

def generate_sensitivity_matrix(
    df,
    base_assumptions,
    x_driver,
    x_values,
    y_driver,
    y_values,
    metric="Net Profit",
    horizon=6
):

    if x_driver not in SCENARIO_DRIVERS:

        raise ValueError(
            "Unsupported X-axis driver."
        )

    if y_driver not in SCENARIO_DRIVERS:

        raise ValueError(
            "Unsupported Y-axis driver."
        )

    if x_driver == y_driver:

        raise ValueError(
            "Sensitivity drivers must be different."
        )

    if metric not in SCENARIO_METRICS:

        raise ValueError(
            "Unsupported sensitivity metric."
        )

    assumptions = (
        validate_forecast_assumptions(
            base_assumptions
        )
    )

    x_values = [
        float(value)
        for value in x_values
    ]

    y_values = [
        float(value)
        for value in y_values
    ]

    if not x_values or not y_values:

        raise ValueError(
            "Sensitivity axes cannot be empty."
        )

    if (
        len(x_values) != len(set(x_values))
        or len(y_values) != len(set(y_values))
    ):

        raise ValueError(
            "Sensitivity axis values "
            "must be unique."
        )

    if len(x_values) * len(y_values) > 400:

        raise ValueError(
            "Sensitivity analysis is limited "
            "to 400 combinations per calculation."
        )

    for value in x_values:

        validate_forecast_assumptions({
            **assumptions,
            x_driver: value
        })

    for value in y_values:

        validate_forecast_assumptions({
            **assumptions,
            y_driver: value
        })

    matrix = []

    for y_value in y_values:

        row = []

        for x_value in x_values:

            current = assumptions.copy()

            current[x_driver] = x_value

            current[y_driver] = y_value

            forecast = generate_financial_forecast(
                df=df,
                method="Driver-Based",
                horizon=horizon,
                assumptions=current
            )

            summary = (
                calculate_forecast_summary(
                    forecast
                )
            )

            row.append(
                float(summary[metric])
            )

        matrix.append(row)

    result = pd.DataFrame(
        matrix,
        index=y_values,
        columns=x_values
    )

    result.index.name = y_driver

    result.columns.name = x_driver

    return result


# ==========================================
# BREAK-EVEN FINANCIAL INTELLIGENCE
# ==========================================

def calculate_break_even_analysis(
    forecast,
    assumptions
):

    assumptions = (
        validate_forecast_assumptions(
            assumptions
        )
    )

    if forecast.empty:

        raise ValueError(
            "Forecast cannot be empty."
        )

    if "Method" not in forecast.columns:

        raise ValueError(
            "Forecast method information missing."
        )

    if not forecast["Method"].eq(
        "Driver-Based"
    ).all():

        raise ValueError(
            "Break-even analysis requires "
            "a driver-based forecast."
        )

    gross_margin = (
        assumptions["gross_margin"] / 100
    )

    if gross_margin <= 0:

        raise ValueError(
            "Break-even revenue cannot be "
            "calculated with zero gross margin."
        )

    actual_margin = (
        forecast["Gross Profit"]
        / forecast["Revenue"]
    )

    if not np.allclose(
        actual_margin,
        gross_margin,
        atol=1e-8
    ):

        raise ValueError(
            "Forecast gross margin does not "
            "match the supplied assumptions."
        )

    results = []

    for _, row in forecast.iterrows():

        operating_balance = sum([
            row["Operating Expenses"],
            row["Other Operating Income"],
            row["Other Operating Expenses"]
        ])

        non_cash_balance = (
            row["Depreciation & Amortisation"]
        )

        financing_balance = sum([
            row["Finance Income"],
            row["Finance Costs"],
            row["Other Non-Operating Income"],
            row["Other Non-Operating Expenses"]
        ])

        ebitda_break_even = max(
            -operating_balance
            / gross_margin,
            0
        )

        ebit_break_even = max(
            -(
                operating_balance
                + non_cash_balance
            )
            / gross_margin,
            0
        )

        ebt_break_even = max(
            -(
                operating_balance
                + non_cash_balance
                + financing_balance
            )
            / gross_margin,
            0
        )

        revenue = float(
            row["Revenue"]
        )

        safety_margin = (
            revenue - ebt_break_even
        )

        safety_percentage = (
            safety_margin / revenue * 100
            if revenue > 0
            else np.nan
        )

        results.append({

            "Period": row["Period"],

            "Projected Revenue": revenue,

            "EBITDA Break-Even Revenue":
                ebitda_break_even,

            "EBIT Break-Even Revenue":
                ebit_break_even,

            "EBT Break-Even Revenue":
                ebt_break_even,

            "Revenue Safety Margin":
                safety_margin,

            "Revenue Safety Margin %":
                safety_percentage,

            "Status": (
                "Above Break-Even"
                if safety_margin > 0.01
                else "Below Break-Even"
                if safety_margin < -0.01
                else "At Break-Even"
            )
        })

    return pd.DataFrame(results)


# ==========================================
# REVERSE STRESS TESTING
# ==========================================

def calculate_reverse_stress_test(
    df,
    base_assumptions,
    horizon=6,
    lower_growth=-99.0,
    upper_growth=100.0,
    tolerance=0.000001,
    max_iterations=100
):

    assumptions = (
        validate_forecast_assumptions(
            base_assumptions
        )
    )

    if assumptions["gross_margin"] <= 0:

        raise ValueError(
            "Reverse stress testing requires "
            "a positive gross margin."
        )

    if assumptions["tax_rate"] >= 100:

        raise ValueError(
            "Reverse stress testing requires "
            "a tax rate below 100%."
        )

    if not (
        -100 < lower_growth < upper_growth <= 100
    ):

        raise ValueError(
            "Invalid stress testing boundaries."
        )

    if (
        not np.isfinite(tolerance)
        or tolerance <= 0
        or max_iterations < 1
    ):

        raise ValueError(
            "Invalid numerical search settings."
        )

    def evaluate(growth):

        current = assumptions.copy()

        current["revenue_growth"] = growth

        forecast = generate_financial_forecast(
            df=df,
            method="Driver-Based",
            horizon=horizon,
            assumptions=current
        )

        return float(
            forecast["Net Profit"].sum()
        )

    base_growth = assumptions[
        "revenue_growth"
    ]

    base_profit = evaluate(
        base_growth
    )

    lower_profit = evaluate(
        lower_growth
    )

    upper_profit = evaluate(
        upper_growth
    )

    result = {

        "Base Revenue Growth %":
            base_growth,

        "Base Net Profit":
            base_profit,

        "Forecast Months":
            horizon,

        "Lower Growth Bound %":
            lower_growth,

        "Upper Growth Bound %":
            upper_growth,

        "Lower Bound Net Profit":
            lower_profit,

        "Upper Bound Net Profit":
            upper_profit
    }

    if lower_profit > 0:

        result.update({

            "Break-Even Growth %": np.nan,

            "Growth Headroom (pp)": np.nan,

            "Status":
                "Profitable throughout tested range"
        })

        return result

    if upper_profit < 0:

        result.update({

            "Break-Even Growth %": np.nan,

            "Growth Headroom (pp)": np.nan,

            "Status":
                "Loss-making throughout tested range"
        })

        return result

    low = float(lower_growth)

    high = float(upper_growth)

    converged = False

    for _ in range(max_iterations):

        midpoint = (
            low + high
        ) / 2

        profit = evaluate(
            midpoint
        )

        if abs(profit) <= 0.01:

            converged = True

            break

        if high - low <= tolerance:

            converged = True

            break

        if profit < 0:

            low = midpoint

        else:

            high = midpoint

    if not converged:

        raise ValueError(
            "Reverse stress test did not converge."
        )

    threshold = midpoint

    result.update({

        "Break-Even Growth %":
            threshold,

        "Growth Headroom (pp)":
            base_growth - threshold,

        "Threshold Net Profit":
            evaluate(threshold),

        "Status": (
            "Base Case Profitable"
            if base_profit > 0.01
            else "Base Case Loss-Making"
            if base_profit < -0.01
            else "Base Case At Break-Even"
        )
    })

    return result


# ==========================================
# SCENARIO ASSUMPTION REPORT
# ==========================================

def generate_scenario_assumption_table(
    scenarios
):

    scenarios = validate_scenarios(
        scenarios
    )

    rows = []

    for name, assumptions in scenarios.items():

        rows.append({

            "Scenario": name,

            "Monthly Revenue Growth %":
                assumptions["revenue_growth"],

            "Gross Margin %":
                assumptions["gross_margin"],

            "Monthly OPEX Growth %":
                assumptions["opex_growth"],

            "Effective Tax Rate %":
                assumptions["tax_rate"]
        })

    return pd.DataFrame(rows)


# ==========================================
# SCENARIO FINANCIAL CONTROLS
# ==========================================

def generate_scenario_controls(
    scenario_forecasts
):

    if scenario_forecasts.empty:

        raise ValueError(
            "No scenario forecasts available."
        )

    controls = []

    duplicates = int(
        scenario_forecasts.duplicated(
            subset=[
                "Scenario",
                "Period"
            ]
        ).sum()
    )

    controls.append({

        "Control":
            "Unique Scenario Periods",

        "Status": (
            "PASS"
            if duplicates == 0
            else "FAIL"
        ),

        "Details":
            f"{duplicates} duplicate periods."
    })

    period_sets = (
        scenario_forecasts.groupby(
            "Scenario"
        )["Period"]
        .apply(
            lambda values:
                tuple(sorted(values))
        )
    )

    consistent_periods = (
        period_sets.nunique() == 1
    )

    controls.append({

        "Control":
            "Comparable Forecast Horizons",

        "Status": (
            "PASS"
            if consistent_periods
            else "FAIL"
        ),

        "Details":
            "All scenarios must cover "
            "identical forecast periods."
    })

    net_profit_difference = (
        scenario_forecasts["EBT"]
        + scenario_forecasts["Income Tax"]
        - scenario_forecasts["Net Profit"]
    ).abs().max()

    controls.append({

        "Control":
            "Net Profit Reconciliation",

        "Status": (
            "PASS"
            if net_profit_difference <= 0.01
            else "FAIL"
        ),

        "Details":
            f"Maximum difference: "
            f"{net_profit_difference:.6f}"
    })

    gross_profit_difference = (
        scenario_forecasts["Revenue"]
        + scenario_forecasts["Cost of Goods Sold"]
        - scenario_forecasts["Gross Profit"]
    ).abs().max()

    controls.append({

        "Control":
            "Gross Profit Reconciliation",

        "Status": (
            "PASS"
            if gross_profit_difference <= 0.01
            else "FAIL"
        ),

        "Details":
            f"Maximum difference: "
            f"{gross_profit_difference:.6f}"
    })

    invalid_tax = int(
        (
            scenario_forecasts["EBT"].le(0)
            & scenario_forecasts[
                "Income Tax"
            ].abs().gt(0.01)
        ).sum()
    )

    controls.append({

        "Control":
            "Loss-Making Period Tax Treatment",

        "Status": (
            "PASS"
            if invalid_tax == 0
            else "FAIL"
        ),

        "Details":
            f"{invalid_tax} inconsistent "
            "tax calculations."
    })

    invalid_amounts = int(
        (
            ~np.isfinite(
                scenario_forecasts[
                    SCENARIO_METRICS
                ].to_numpy(dtype=float)
            )
        ).sum()
    )

    controls.append({

        "Control":
            "Financial Amount Integrity",

        "Status": (
            "PASS"
            if invalid_amounts == 0
            else "FAIL"
        ),

        "Details":
            f"{invalid_amounts} non-finite "
            "financial amounts."
    })

    return pd.DataFrame(controls)
