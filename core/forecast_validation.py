
import numpy as np
import pandas as pd

from core.forecasting_engine import (
    prepare_forecast_history,
    generate_average_forecast,
    generate_linear_forecast,
    generate_driver_forecast
)


# ==========================================
# BACKTEST CONFIGURATION
# ==========================================

BACKTEST_METHODS = [
    "Historical Average",
    "Linear Trend",
    "Driver-Based"
]

BACKTEST_METRICS = [
    "Revenue",
    "Gross Profit",
    "EBITDA",
    "EBIT",
    "Net Profit"
]

MINIMUM_TRAINING_MONTHS = 6

MINIMUM_TEST_MONTHS = 3

RECOMMENDED_TEST_MONTHS = 12


# ==========================================
# FORECAST ACCURACY CALCULATIONS
# ==========================================

def calculate_accuracy_metrics(
    actual,
    predicted
):

    actual = np.asarray(
        actual,
        dtype=float
    )

    predicted = np.asarray(
        predicted,
        dtype=float
    )

    if actual.ndim != 1 or predicted.ndim != 1:

        raise ValueError(
            "Accuracy inputs must be "
            "one-dimensional arrays."
        )

    if len(actual) != len(predicted):

        raise ValueError(
            "Actual and forecast arrays "
            "must have equal lengths."
        )

    if len(actual) == 0:

        raise ValueError(
            "No observations available "
            "for accuracy measurement."
        )

    if not (
        np.isfinite(actual).all()
        and np.isfinite(predicted).all()
    ):

        raise ValueError(
            "Accuracy inputs contain "
            "non-finite values."
        )

    errors = predicted - actual

    absolute_errors = np.abs(errors)

    mae = float(
        absolute_errors.mean()
    )

    rmse = float(
        np.sqrt(
            np.mean(errors ** 2)
        )
    )

    nonzero_actual = actual != 0

    if nonzero_actual.any():

        mape = float(
            np.mean(
                absolute_errors[nonzero_actual]
                / np.abs(
                    actual[nonzero_actual]
                )
            ) * 100
        )

    else:

        mape = np.nan

    total_actual = float(
        np.abs(actual).sum()
    )

    if total_actual > 0:

        wape = float(
            absolute_errors.sum()
            / total_actual
            * 100
        )

        bias_percentage = float(
            errors.sum()
            / total_actual
            * 100
        )

    else:

        wape = np.nan

        bias_percentage = np.nan

    bias = float(
        errors.mean()
    )

    return {

        "Observations": len(actual),

        "MAE": mae,

        "RMSE": rmse,

        "MAPE %": mape,

        "WAPE %": wape,

        "Bias": bias,

        "Bias %": bias_percentage,

        "MAPE Observations": int(
            nonzero_actual.sum()
        ),

        "Zero Actual Observations": int(
            (~nonzero_actual).sum()
        )
    }


# ==========================================
# BACKTEST DATA SUFFICIENCY
# ==========================================

def assess_backtest_readiness(
    df,
    training_months=MINIMUM_TRAINING_MONTHS,
    minimum_test_months=MINIMUM_TEST_MONTHS
):

    if (
        not isinstance(training_months, int)
        or training_months < 6
    ):

        raise ValueError(
            "At least six training months "
            "are required."
        )

    if (
        not isinstance(minimum_test_months, int)
        or minimum_test_months < 3
    ):

        raise ValueError(
            "At least three test months "
            "are required."
        )

    history = prepare_forecast_history(df)

    historical_months = len(history)

    expected_periods = pd.period_range(
        start=history["Period"].min(),
        end=history["Period"].max(),
        freq="M"
    )

    available = set(
        history["Period"]
    )

    missing_periods = [
        str(period)
        for period in expected_periods
        if period not in available
    ]

    required_months = (
        training_months
        + minimum_test_months
    )

    available_tests = max(
        historical_months
        - training_months,
        0
    )

    ready = (
        historical_months >= required_months
        and not missing_periods
    )

    warnings = []

    if historical_months < required_months:

        warnings.append(
            f"At least {required_months} "
            "consecutive historical months "
            "are required for backtesting."
        )

    if missing_periods:

        warnings.append(
            "Missing historical months must "
            "be resolved before backtesting."
        )

    if available_tests < RECOMMENDED_TEST_MONTHS:

        warnings.append(
            "Limited out-of-sample observations. "
            "Accuracy estimates may be unstable."
        )

    return {

        "Historical Months": historical_months,

        "Training Months": training_months,

        "Required Months": required_months,

        "Available Test Months": available_tests,

        "Additional Months Required": max(
            required_months - historical_months,
            0
        ),

        "Missing Periods": missing_periods,

        "Ready for Backtesting": ready,

        "Warnings": warnings
    }


# ==========================================
# HISTORICAL DRIVER ESTIMATION
# ==========================================

def estimate_historical_assumptions(
    history,
    lookback=3
):

    if not isinstance(lookback, int) or lookback < 2:

        raise ValueError(
            "Driver estimation requires "
            "at least two lookback months."
        )

    recent = history.tail(
        lookback + 1
    ).copy()

    revenue = recent[
        "Revenue"
    ].to_numpy(dtype=float)

    opex = -recent[
        "Operating Expenses"
    ].to_numpy(dtype=float)

    if len(revenue) < 2:

        raise ValueError(
            "Insufficient driver estimation history."
        )

    if np.any(revenue <= 0):

        raise ValueError(
            "Historical driver estimation "
            "requires positive revenue."
        )

    if np.any(opex < 0):

        raise ValueError(
            "Review historical operating "
            "expense signs."
        )

    revenue_growth = (
        revenue[1:] / revenue[:-1] - 1
    ) * 100

    valid_opex = opex[:-1] > 0

    if valid_opex.any():

        opex_growth = (
            opex[1:][valid_opex]
            / opex[:-1][valid_opex]
            - 1
        ) * 100

        estimated_opex_growth = float(
            np.median(opex_growth)
        )

    elif np.all(opex == 0):

        estimated_opex_growth = 0.0

    else:

        raise ValueError(
            "Operating expense growth "
            "cannot be estimated reliably."
        )

    gross_margin = (
        recent["Gross Profit"].sum()
        / recent["Revenue"].sum()
        * 100
    )

    profitable = recent[
        recent["EBT"] > 0
    ]

    if not profitable.empty:

        tax_rate = (
            -profitable["Income Tax"].sum()
            / profitable["EBT"].sum()
            * 100
        )

    else:

        # Explicit fallback assumption.
        # Not a company-specific tax estimate.

        tax_rate = 25.0

    return {

        "revenue_growth": float(
            np.median(revenue_growth)
        ),

        "gross_margin": float(
            gross_margin
        ),

        "opex_growth":
            estimated_opex_growth,

        "tax_rate": float(
            tax_rate
        )
    }


# ==========================================
# GENERATE ONE-MONTH TEST FORECAST
# ==========================================

def generate_test_forecast(
    training_history,
    method,
    lookback=3
):

    if method == "Historical Average":

        forecast = generate_average_forecast(
            history=training_history,
            horizon=1,
            lookback=lookback
        )

    elif method == "Linear Trend":

        forecast = generate_linear_forecast(
            history=training_history,
            horizon=1
        )

    elif method == "Driver-Based":

        assumptions = (
            estimate_historical_assumptions(
                training_history,
                lookback=lookback
            )
        )

        forecast = generate_driver_forecast(
            history=training_history,
            horizon=1,
            assumptions=assumptions
        )

    else:

        raise ValueError(
            f"Unsupported backtest method: {method}"
        )

    return forecast.iloc[0]


# ==========================================
# ROLLING HISTORICAL BACKTEST
# ==========================================

def run_rolling_backtest(
    df,
    method="Historical Average",
    training_months=6,
    lookback=3
):

    if method not in BACKTEST_METHODS:

        raise ValueError(
            f"Unsupported method: {method}"
        )

    if not isinstance(lookback, int) or lookback < 2:

        raise ValueError(
            "Lookback must be an integer "
            "of at least two months."
        )

    readiness = assess_backtest_readiness(
        df,
        training_months=training_months
    )

    if not readiness[
        "Ready for Backtesting"
    ]:

        raise ValueError(
            "Historical data is insufficient "
            "or incomplete for backtesting."
        )

    history = prepare_forecast_history(df)

    results = []

    for index in range(
        training_months,
        len(history)
    ):

        training = history.iloc[
            :index
        ].copy()

        actual = history.iloc[index]

        predicted = generate_test_forecast(
            training_history=training,
            method=method,
            lookback=lookback
        )

        actual_period = str(
            actual["Period"]
        )

        forecast_period = str(
            predicted["Period"]
        )

        if actual_period != forecast_period:

            raise ValueError(
                "Forecast and actual "
                "reporting periods do not match."
            )

        for metric in BACKTEST_METRICS:

            actual_value = float(
                actual[metric]
            )

            predicted_value = float(
                predicted[metric]
            )

            error = (
                predicted_value
                - actual_value
            )

            results.append({

                "Period": actual_period,

                "Method": method,

                "Financial Metric": metric,

                "Training Start": str(
                    training["Period"].min()
                ),

                "Training End": str(
                    training["Period"].max()
                ),

                "Training Months": len(training),

                "Actual": actual_value,

                "Forecast": predicted_value,

                "Error": error,

                "Absolute Error": abs(error),

                "Absolute Percentage Error": (
                    abs(error)
                    / abs(actual_value)
                    * 100
                    if actual_value != 0
                    else np.nan
                )
            })

    return pd.DataFrame(results)


# ==========================================
# SUMMARISE BACKTEST ACCURACY
# ==========================================

def summarise_backtest(backtest):

    if backtest.empty:

        raise ValueError(
            "Backtest results are empty."
        )

    results = []

    groups = backtest.groupby(
        [
            "Method",
            "Financial Metric"
        ]
    )

    for (method, metric), group in groups:

        accuracy = calculate_accuracy_metrics(
            actual=group["Actual"],
            predicted=group["Forecast"]
        )

        results.append({

            "Method": method,

            "Financial Metric": metric,

            **accuracy
        })

    return pd.DataFrame(results)


# ==========================================
# COMPARE FORECASTING MODELS
# ==========================================

def compare_forecast_models(
    df,
    training_months=6,
    lookback=3
):

    readiness = assess_backtest_readiness(
        df,
        training_months=training_months
    )

    if not readiness[
        "Ready for Backtesting"
    ]:

        raise ValueError(
            "Insufficient historical data "
            "for model comparison."
        )

    completed = []

    failures = []

    for method in BACKTEST_METHODS:

        try:

            result = run_rolling_backtest(
                df=df,
                method=method,
                training_months=training_months,
                lookback=lookback
            )

            completed.append(result)

        except ValueError as error:

            failures.append({

                "Method": method,

                "Status": "Unavailable",

                "Reason": str(error)
            })

    if not completed:

        raise ValueError(
            "No forecasting model completed "
            "the backtest."
        )

    combined = pd.concat(
        completed,
        ignore_index=True
    )

    accuracy = summarise_backtest(
        combined
    )

    return {

        "Backtest Results": combined,

        "Accuracy Summary": accuracy,

        "Unavailable Models": pd.DataFrame(
            failures,
            columns=[
                "Method",
                "Status",
                "Reason"
            ]
        ),

        "Readiness": readiness
    }


# ==========================================
# MODEL RANKING
# ==========================================

def rank_forecast_models(
    accuracy_summary,
    financial_metric="Revenue",
    ranking_metric="WAPE %"
):

    allowed_ranking_metrics = [
        "MAE",
        "RMSE",
        "MAPE %",
        "WAPE %"
    ]

    if ranking_metric not in allowed_ranking_metrics:

        raise ValueError(
            "Unsupported ranking metric."
        )

    if financial_metric not in BACKTEST_METRICS:

        raise ValueError(
            "Unsupported financial metric."
        )

    selected = accuracy_summary.loc[
        accuracy_summary[
            "Financial Metric"
        ].eq(financial_metric)
    ].copy()

    selected = selected.dropna(
        subset=[ranking_metric]
    )

    selected = selected.sort_values(
        ranking_metric
    ).reset_index(drop=True)

    selected["Rank"] = (
        selected[ranking_metric]
        .rank(method="min")
        .astype(int)
    )

    return selected


# ==========================================
# HISTORICAL MODEL RECOMMENDATION
# ==========================================

def recommend_forecast_model(
    accuracy_summary,
    financial_metric="Revenue",
    ranking_metric="WAPE %"
):

    ranking = rank_forecast_models(
        accuracy_summary,
        financial_metric,
        ranking_metric
    )

    if ranking.empty:

        return {

            "Recommended Model": None,

            "Reason":
                "No valid accuracy results available."
        }

    best = ranking.iloc[0]

    tied_models = ranking.loc[
        ranking["Rank"].eq(1),
        "Method"
    ].tolist()

    if len(tied_models) > 1:

        return {

            "Recommended Model": None,

            "Tied Models": tied_models,

            "Reason":
                "Multiple models achieved "
                "the same best accuracy score."
        }

    return {

        "Recommended Model": best["Method"],

        "Financial Metric": financial_metric,

        "Ranking Metric": ranking_metric,

        "Accuracy Score": float(
            best[ranking_metric]
        ),

        "Observations": int(
            best["Observations"]
        ),

        "Reason":
            "Lowest observed historical "
            "out-of-sample error among "
            "successfully tested models.",

        "Limitation":
            "Historical model rankings do not "
            "guarantee future forecast accuracy."
    }


# ==========================================
# BACKTEST FINANCIAL CONTROLS
# ==========================================

def generate_backtest_controls(
    backtest
):

    if backtest.empty:

        raise ValueError(
            "No backtest results available."
        )

    controls = []

    training_end = pd.PeriodIndex(
        backtest["Training End"],
        freq="M"
    )

    test_period = pd.PeriodIndex(
        backtest["Period"],
        freq="M"
    )

    leakage = int(
        (training_end >= test_period).sum()
    )

    controls.append({

        "Control": "Look-Ahead Bias Check",

        "Status": (
            "PASS"
            if leakage == 0
            else "FAIL"
        ),

        "Details":
            f"{leakage} invalid training cutoffs."
    })

    duplicates = int(
        backtest.duplicated(
            subset=[
                "Period",
                "Method",
                "Financial Metric"
            ]
        ).sum()
    )

    controls.append({

        "Control": "Unique Forecast Observations",

        "Status": (
            "PASS"
            if duplicates == 0
            else "FAIL"
        ),

        "Details":
            f"{duplicates} duplicate observations."
    })

    recalculated = (
        backtest["Forecast"]
        - backtest["Actual"]
    )

    error_difference = (
        recalculated
        - backtest["Error"]
    ).abs().max()

    controls.append({

        "Control": "Forecast Error Reconciliation",

        "Status": (
            "PASS"
            if error_difference <= 0.01
            else "FAIL"
        ),

        "Details":
            f"Maximum difference: "
            f"{error_difference:.4f}"
    })

    observations = (
        backtest.groupby("Method")
        ["Period"].nunique()
    )

    minimum_observations = int(
        observations.min()
    )

    controls.append({

        "Control": "Out-of-Sample Coverage",

        "Status": (
            "PASS"
            if minimum_observations >= 12
            else "REVIEW"
        ),

        "Details":
            f"Minimum {minimum_observations} "
            "test months per model."
    })

    zero_actuals = int(
        backtest["Actual"].eq(0).sum()
    )

    controls.append({

        "Control": "Percentage Error Availability",

        "Status": (
            "PASS"
            if zero_actuals == 0
            else "REVIEW"
        ),

        "Details":
            f"{zero_actuals} zero actual values. "
            "MAPE excludes these observations."
    })

    return pd.DataFrame(controls)
