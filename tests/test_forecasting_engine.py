
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core.data_mapper import (
    standardise_financial_data
)

from core.account_classifier import (
    generate_account_mapping,
    apply_account_mapping
)

from core.forecasting_engine import (
    assess_forecast_readiness,
    generate_financial_forecast,
    calculate_forecast_summary,
    combine_actual_and_forecast,
    generate_forecast_controls,
    validate_forecast_assumptions
)

from core.forecast_validation import (
    calculate_accuracy_metrics,
    assess_backtest_readiness,
    run_rolling_backtest,
    summarise_backtest,
    compare_forecast_models,
    rank_forecast_models,
    generate_backtest_controls
)


ROOT = Path(__file__).resolve().parent.parent


# ==========================================
# PREPARE CLASSIFIED FINANCIAL DATA
# ==========================================

def load_classified_dataset(filename):

    raw = pd.read_csv(
        ROOT / "data" / filename
    )

    df = standardise_financial_data(
        df=raw,
        date_column="Transaction Date",
        account_column="Account Name",
        amount_column="Amount",
        department_column="Department",
        date_format="%Y-%m-%d"
    )

    mapping = generate_account_mapping(df)

    mapping.loc[
        mapping["Account"].eq("Tax Expense"),
        "Final Category"
    ] = "Income Tax"

    mapping["Approved"] = True

    return apply_account_mapping(
        df,
        mapping
    )


@pytest.fixture(scope="module")
def short_history():

    return load_classified_dataset(
        "sample_financial_data.csv"
    )


@pytest.fixture(scope="module")
def extended_history():

    return load_classified_dataset(
        "sample_extended_financial_data.csv"
    )


# ==========================================
# HISTORICAL DATA TESTS
# ==========================================

def test_extended_record_count(
    extended_history
):

    assert len(extended_history) == 240


def test_extended_month_count(
    extended_history
):

    assert (
        extended_history["period"].nunique()
        == 24
    )


def test_short_history_readiness(
    short_history
):

    readiness = assess_forecast_readiness(
        short_history
    )

    assert readiness[
        "Historical Months"
    ] == 3

    assert readiness[
        "Driver-Based Available"
    ]

    assert not readiness[
        "Linear Trend Available"
    ]


def test_extended_history_readiness(
    extended_history
):

    readiness = assess_forecast_readiness(
        extended_history
    )

    assert readiness[
        "Linear Trend Available"
    ]

    assert not readiness[
        "Missing Periods"
    ]


# ==========================================
# FORECAST HORIZON TESTS
# ==========================================

@pytest.mark.parametrize(
    "horizon",
    [3, 6, 12]
)
def test_forecast_horizon(
    short_history,
    horizon
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=horizon
    )

    assert len(forecast) == horizon


def test_invalid_horizon(
    short_history
):

    with pytest.raises(ValueError):

        generate_financial_forecast(
            short_history,
            horizon=5
        )


def test_forecast_period_continuity(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=3
    )

    assert forecast["Period"].tolist() == [
        "2026-04",
        "2026-05",
        "2026-06"
    ]


# ==========================================
# DRIVER-BASED FINANCIAL ACCURACY
# ==========================================

@pytest.mark.parametrize(
    "metric,expected",
    [
        ("Revenue", 204750),
        ("Cost of Goods Sold", -47092.50),
        ("Gross Profit", 157657.50),
        ("Operating Expenses", -88740),
        ("EBITDA", 68917.50),
        ("EBIT", 65917.50),
        ("EBT", 63917.50),
        ("Income Tax", -15979.375),
        ("Net Profit", 47938.125)
    ]
)
def test_first_month_driver_forecast(
    short_history,
    metric,
    expected
):

    forecast = generate_financial_forecast(
        short_history,
        method="Driver-Based",
        horizon=3,
        assumptions={
            "revenue_growth": 5,
            "gross_margin": 77,
            "opex_growth": 2,
            "tax_rate": 25
        }
    )

    assert forecast.iloc[0][
        metric
    ] == pytest.approx(expected)


def test_revenue_compounding(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=3,
        assumptions={
            "revenue_growth": 5
        }
    )

    assert forecast.iloc[-1][
        "Revenue"
    ] == pytest.approx(
        195000 * 1.05 ** 3
    )


def test_loss_making_month_has_no_tax(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=3,
        assumptions={
            "revenue_growth": -50,
            "gross_margin": 20,
            "opex_growth": 10,
            "tax_rate": 25
        }
    )

    assert forecast["EBT"].lt(0).all()

    assert forecast["Income Tax"].eq(0).all()


# ==========================================
# ALTERNATIVE FORECAST METHODS
# ==========================================

def test_historical_average(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        method="Historical Average",
        horizon=3
    )

    assert forecast["Revenue"].tolist() == (
        pytest.approx(
            [175000, 175000, 175000]
        )
    )


def test_linear_forecast_rejects_short_history(
    short_history
):

    with pytest.raises(ValueError):

        generate_financial_forecast(
            short_history,
            method="Linear Trend",
            horizon=3
        )


def test_linear_forecast_extended_history(
    extended_history
):

    forecast = generate_financial_forecast(
        extended_history,
        method="Linear Trend",
        horizon=6
    )

    assert len(forecast) == 6

    assert forecast.iloc[0][
        "Period"
    ] == "2026-01"

    assert np.isfinite(
        forecast["Revenue"]
    ).all()


# ==========================================
# ASSUMPTION VALIDATION
# ==========================================

@pytest.mark.parametrize(
    "assumptions",
    [
        {"revenue_growth": -100},
        {"gross_margin": 110},
        {"opex_growth": -150},
        {"tax_rate": -5},
        {"revenue_growth": np.inf}
    ]
)
def test_invalid_assumptions(
    assumptions
):

    with pytest.raises(ValueError):

        validate_forecast_assumptions(
            assumptions
        )


# ==========================================
# FORECAST REPORTING TESTS
# ==========================================

def test_forecast_summary(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=6
    )

    summary = calculate_forecast_summary(
        forecast
    )

    assert summary["Forecast Months"] == 6

    assert summary["Revenue"] == (
        pytest.approx(
            forecast["Revenue"].sum()
        )
    )

    assert summary["Net Profit Margin"] == (
        pytest.approx(
            forecast["Net Profit"].sum()
            / forecast["Revenue"].sum()
            * 100
        )
    )


def test_combined_actual_forecast(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=6
    )

    combined = combine_actual_and_forecast(
        short_history,
        forecast
    )

    assert len(combined) == 9

    assert (
        combined["Data Type"]
        .eq("Actual")
        .sum()
        == 3
    )

    assert (
        combined["Data Type"]
        .eq("Forecast")
        .sum()
        == 6
    )


def test_forecast_reconciliation(
    short_history
):

    forecast = generate_financial_forecast(
        short_history,
        horizon=12
    )

    controls = generate_forecast_controls(
        short_history,
        forecast
    )

    assert not controls[
        "Status"
    ].eq("FAIL").any()


# ==========================================
# ACCURACY METRIC TESTS
# ==========================================

def test_accuracy_metrics():

    result = calculate_accuracy_metrics(
        [100, 200, 300],
        [110, 180, 330]
    )

    assert result["MAE"] == pytest.approx(20)

    assert result["RMSE"] == pytest.approx(
        np.sqrt(1400 / 3)
    )

    assert result["MAPE %"] == pytest.approx(10)

    assert result["WAPE %"] == pytest.approx(10)

    assert result["Bias"] == pytest.approx(
        20 / 3
    )


def test_zero_actual_handling():

    result = calculate_accuracy_metrics(
        [0, 100],
        [10, 110]
    )

    assert result["MAPE %"] == pytest.approx(10)

    assert result["WAPE %"] == pytest.approx(20)

    assert result[
        "Zero Actual Observations"
    ] == 1


def test_all_zero_actual_handling():

    result = calculate_accuracy_metrics(
        [0, 0],
        [10, 20]
    )

    assert np.isnan(result["MAPE %"])

    assert np.isnan(result["WAPE %"])

    assert result["MAE"] == pytest.approx(15)


def test_accuracy_input_mismatch():

    with pytest.raises(ValueError):

        calculate_accuracy_metrics(
            [100, 200],
            [110]
        )


# ==========================================
# BACKTEST READINESS
# ==========================================

def test_short_history_backtest_blocked(
    short_history
):

    readiness = assess_backtest_readiness(
        short_history
    )

    assert not readiness[
        "Ready for Backtesting"
    ]

    assert readiness[
        "Additional Months Required"
    ] == 6


def test_extended_backtest_readiness(
    extended_history
):

    readiness = assess_backtest_readiness(
        extended_history
    )

    assert readiness[
        "Ready for Backtesting"
    ]

    assert readiness[
        "Available Test Months"
    ] == 18


# ==========================================
# ROLLING BACKTEST TESTS
# ==========================================

@pytest.mark.parametrize(
    "method",
    [
        "Historical Average",
        "Linear Trend",
        "Driver-Based"
    ]
)
def test_rolling_backtest(
    extended_history,
    method
):

    results = run_rolling_backtest(
        extended_history,
        method=method
    )

    assert len(results) == 90

    assert results["Period"].nunique() == 18

    assert results["Method"].eq(method).all()


def test_no_lookahead_bias(
    extended_history
):

    results = run_rolling_backtest(
        extended_history
    )

    training_end = pd.PeriodIndex(
        results["Training End"],
        freq="M"
    )

    test_period = pd.PeriodIndex(
        results["Period"],
        freq="M"
    )

    assert (
        training_end < test_period
    ).all()


def test_backtest_accuracy_summary(
    extended_history
):

    results = run_rolling_backtest(
        extended_history
    )

    summary = summarise_backtest(
        results
    )

    assert len(summary) == 5

    assert summary[
        "Observations"
    ].eq(18).all()

    assert summary["MAE"].ge(0).all()


def test_model_comparison(
    extended_history
):

    comparison = compare_forecast_models(
        extended_history
    )

    assert len(
        comparison["Backtest Results"]
    ) == 270

    assert len(
        comparison["Accuracy Summary"]
    ) == 15

    assert comparison[
        "Unavailable Models"
    ].empty


def test_model_ranking(
    extended_history
):

    comparison = compare_forecast_models(
        extended_history
    )

    ranking = rank_forecast_models(
        comparison["Accuracy Summary"],
        financial_metric="Revenue",
        ranking_metric="WAPE %"
    )

    assert len(ranking) == 3

    assert ranking.iloc[0]["Rank"] == 1

    assert ranking[
        "WAPE %"
    ].is_monotonic_increasing


def test_backtest_controls(
    extended_history
):

    comparison = compare_forecast_models(
        extended_history
    )

    controls = generate_backtest_controls(
        comparison["Backtest Results"]
    )

    assert not controls[
        "Status"
    ].eq("FAIL").any()
