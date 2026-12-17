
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
    generate_financial_forecast
)

from core.scenario_engine import (
    get_default_scenarios,
    validate_scenarios,
    generate_scenario_forecasts,
    calculate_scenario_comparison,
    generate_sensitivity_matrix,
    calculate_break_even_analysis,
    calculate_reverse_stress_test,
    generate_scenario_assumption_table,
    generate_scenario_controls
)


ROOT = Path(__file__).resolve().parent.parent


# ==========================================
# FINANCIAL DATA FIXTURE
# ==========================================

@pytest.fixture(scope="module")
def classified_data():

    raw = pd.read_csv(
        ROOT / "data" / "sample_financial_data.csv"
    )

    standardised = standardise_financial_data(
        df=raw,
        date_column="Transaction Date",
        account_column="Account Name",
        amount_column="Amount",
        department_column="Department",
        date_format="%Y-%m-%d"
    )

    mapping = generate_account_mapping(
        standardised
    )

    mapping.loc[
        mapping["Account"].eq("Tax Expense"),
        "Final Category"
    ] = "Income Tax"

    mapping["Approved"] = True

    return apply_account_mapping(
        standardised,
        mapping
    )


@pytest.fixture(scope="module")
def scenarios():

    return get_default_scenarios()


@pytest.fixture(scope="module")
def scenario_forecasts(
    classified_data,
    scenarios
):

    return generate_scenario_forecasts(
        df=classified_data,
        scenarios=scenarios,
        horizon=6
    )


@pytest.fixture(scope="module")
def base_forecast(scenario_forecasts):

    return scenario_forecasts.loc[
        scenario_forecasts["Scenario"].eq(
            "Base Case"
        )
    ].copy()


# ==========================================
# SCENARIO CONFIGURATION TESTS
# ==========================================

def test_default_scenario_names():

    scenarios = get_default_scenarios()

    assert set(scenarios) == {
        "Base Case",
        "Bull Case",
        "Bear Case"
    }


def test_default_scenarios_are_independent():

    first = get_default_scenarios()

    first["Base Case"][
        "revenue_growth"
    ] = 99

    second = get_default_scenarios()

    assert second["Base Case"][
        "revenue_growth"
    ] == 5


def test_missing_base_case():

    scenarios = get_default_scenarios()

    del scenarios["Base Case"]

    with pytest.raises(ValueError):

        validate_scenarios(scenarios)


def test_empty_scenarios():

    with pytest.raises(ValueError):

        validate_scenarios({})


def test_missing_scenario_assumption():

    scenarios = get_default_scenarios()

    del scenarios["Base Case"]["tax_rate"]

    with pytest.raises(ValueError):

        validate_scenarios(scenarios)


@pytest.mark.parametrize(
    "driver,value",
    [
        ("revenue_growth", -100),
        ("gross_margin", 110),
        ("opex_growth", -150),
        ("tax_rate", -10)
    ]
)
def test_invalid_scenario_assumptions(
    driver,
    value
):

    scenarios = get_default_scenarios()

    scenarios["Base Case"][driver] = value

    with pytest.raises(ValueError):

        validate_scenarios(scenarios)


# ==========================================
# SCENARIO FORECAST GENERATION
# ==========================================

@pytest.mark.parametrize(
    "horizon",
    [3, 6, 12]
)
def test_scenario_forecast_horizons(
    classified_data,
    horizon
):

    forecast = generate_scenario_forecasts(
        classified_data,
        horizon=horizon
    )

    assert len(forecast) == horizon * 3

    assert (
        forecast.groupby("Scenario")
        .size()
        .eq(horizon)
        .all()
    )


def test_scenario_periods(
    scenario_forecasts
):

    expected = [
        "2026-04",
        "2026-05",
        "2026-06",
        "2026-07",
        "2026-08",
        "2026-09"
    ]

    for _, group in (
        scenario_forecasts.groupby(
            "Scenario"
        )
    ):

        assert sorted(
            group["Period"].tolist()
        ) == expected


@pytest.mark.parametrize(
    "scenario,expected_revenue",
    [
        ("Base Case", 204750),
        ("Bull Case", 214500),
        ("Bear Case", 185250)
    ]
)
def test_first_month_revenue(
    scenario_forecasts,
    scenario,
    expected_revenue
):

    selected = scenario_forecasts.loc[
        scenario_forecasts["Scenario"].eq(
            scenario
        )
    ]

    assert selected.iloc[0][
        "Revenue"
    ] == pytest.approx(
        expected_revenue
    )


@pytest.mark.parametrize(
    "scenario,expected_profit",
    [
        ("Base Case", 47938.125),
        ("Bull Case", 62265.0),
        ("Bear Case", 24993.75)
    ]
)
def test_first_month_net_profit(
    scenario_forecasts,
    scenario,
    expected_profit
):

    selected = scenario_forecasts.loc[
        scenario_forecasts["Scenario"].eq(
            scenario
        )
    ]

    assert selected.iloc[0][
        "Net Profit"
    ] == pytest.approx(
        expected_profit
    )


def test_custom_scenario(
    classified_data
):

    scenarios = get_default_scenarios()

    scenarios["Custom Case"] = {
        "revenue_growth": 0,
        "gross_margin": 75,
        "opex_growth": 0,
        "tax_rate": 25
    }

    forecasts = generate_scenario_forecasts(
        classified_data,
        scenarios=scenarios,
        horizon=3
    )

    assert len(forecasts) == 12

    custom = forecasts.loc[
        forecasts["Scenario"].eq(
            "Custom Case"
        )
    ]

    assert custom[
        "Revenue"
    ].tolist() == pytest.approx(
        [195000, 195000, 195000]
    )


# ==========================================
# SCENARIO COMPARISON TESTS
# ==========================================

def test_scenario_comparison_count(
    scenario_forecasts
):

    comparison = (
        calculate_scenario_comparison(
            scenario_forecasts
        )
    )

    assert len(comparison) == 3


def test_base_case_variance(
    scenario_forecasts
):

    comparison = (
        calculate_scenario_comparison(
            scenario_forecasts
        )
    )

    base = comparison.loc[
        comparison["Scenario"].eq(
            "Base Case"
        )
    ].iloc[0]

    assert base[
        "Revenue vs Base"
    ] == pytest.approx(0)

    assert base[
        "Net Profit vs Base"
    ] == pytest.approx(0)


def test_default_scenario_profit_order(
    scenario_forecasts
):

    comparison = (
        calculate_scenario_comparison(
            scenario_forecasts
        )
        .set_index("Scenario")
    )

    bull = comparison.loc[
        "Bull Case",
        "Net Profit"
    ]

    base = comparison.loc[
        "Base Case",
        "Net Profit"
    ]

    bear = comparison.loc[
        "Bear Case",
        "Net Profit"
    ]

    assert bull > base > bear


def test_scenario_variance_calculation(
    scenario_forecasts
):

    comparison = (
        calculate_scenario_comparison(
            scenario_forecasts
        )
        .set_index("Scenario")
    )

    base = comparison.loc[
        "Base Case",
        "Net Profit"
    ]

    bull = comparison.loc[
        "Bull Case",
        "Net Profit"
    ]

    assert comparison.loc[
        "Bull Case",
        "Net Profit vs Base"
    ] == pytest.approx(
        bull - base
    )

    assert comparison.loc[
        "Bull Case",
        "Net Profit vs Base %"
    ] == pytest.approx(
        (bull - base) / abs(base) * 100
    )


# ==========================================
# SENSITIVITY ANALYSIS TESTS
# ==========================================

@pytest.fixture(scope="module")
def sensitivity_matrix(
    classified_data,
    scenarios
):

    return generate_sensitivity_matrix(
        df=classified_data,
        base_assumptions=scenarios[
            "Base Case"
        ],
        x_driver="revenue_growth",
        x_values=[-5, 0, 5, 10],
        y_driver="gross_margin",
        y_values=[70, 77, 82],
        metric="Net Profit",
        horizon=6
    )


def test_sensitivity_matrix_dimensions(
    sensitivity_matrix
):

    assert sensitivity_matrix.shape == (
        3,
        4
    )


def test_sensitivity_base_case(
    sensitivity_matrix,
    base_forecast
):

    assert sensitivity_matrix.loc[
        77,
        5
    ] == pytest.approx(
        base_forecast["Net Profit"].sum()
    )


def test_revenue_growth_sensitivity(
    sensitivity_matrix
):

    for _, row in (
        sensitivity_matrix.iterrows()
    ):

        assert row.is_monotonic_increasing


def test_gross_margin_sensitivity(
    sensitivity_matrix
):

    for column in sensitivity_matrix:

        assert sensitivity_matrix[
            column
        ].is_monotonic_increasing


def test_identical_sensitivity_drivers(
    classified_data,
    scenarios
):

    with pytest.raises(ValueError):

        generate_sensitivity_matrix(
            df=classified_data,
            base_assumptions=scenarios[
                "Base Case"
            ],
            x_driver="revenue_growth",
            x_values=[0, 5],
            y_driver="revenue_growth",
            y_values=[5, 10]
        )


def test_invalid_sensitivity_value(
    classified_data,
    scenarios
):

    with pytest.raises(ValueError):

        generate_sensitivity_matrix(
            df=classified_data,
            base_assumptions=scenarios[
                "Base Case"
            ],
            x_driver="revenue_growth",
            x_values=[0, 5],
            y_driver="gross_margin",
            y_values=[77, 110]
        )


# ==========================================
# BREAK-EVEN FINANCIAL TESTS
# ==========================================

@pytest.fixture(scope="module")
def break_even(
    base_forecast,
    scenarios
):

    return calculate_break_even_analysis(
        forecast=base_forecast,
        assumptions=scenarios[
            "Base Case"
        ]
    )


@pytest.mark.parametrize(
    "metric,expected",
    [
        (
            "EBITDA Break-Even Revenue",
            88740 / 0.77
        ),
        (
            "EBIT Break-Even Revenue",
            91740 / 0.77
        ),
        (
            "EBT Break-Even Revenue",
            93740 / 0.77
        )
    ]
)
def test_break_even_thresholds(
    break_even,
    metric,
    expected
):

    assert break_even.iloc[0][
        metric
    ] == pytest.approx(expected)


def test_revenue_safety_margin(
    break_even
):

    expected = (
        204750 - 93740 / 0.77
    )

    assert break_even.iloc[0][
        "Revenue Safety Margin"
    ] == pytest.approx(expected)


def test_revenue_safety_margin_percentage(
    break_even
):

    expected = (
        (204750 - 93740 / 0.77)
        / 204750
        * 100
    )

    assert break_even.iloc[0][
        "Revenue Safety Margin %"
    ] == pytest.approx(expected)


def test_base_case_above_break_even(
    break_even
):

    assert break_even[
        "Status"
    ].eq("Above Break-Even").all()


def test_zero_gross_margin_break_even(
    classified_data,
    scenarios
):

    assumptions = scenarios[
        "Base Case"
    ].copy()

    assumptions["gross_margin"] = 0

    forecast = generate_financial_forecast(
        classified_data,
        horizon=3,
        assumptions=assumptions
    )

    with pytest.raises(ValueError):

        calculate_break_even_analysis(
            forecast,
            assumptions
        )


def test_break_even_assumption_mismatch(
    base_forecast,
    scenarios
):

    assumptions = scenarios[
        "Base Case"
    ].copy()

    assumptions["gross_margin"] = 80

    with pytest.raises(ValueError):

        calculate_break_even_analysis(
            base_forecast,
            assumptions
        )


# ==========================================
# REVERSE STRESS TESTING
# ==========================================

@pytest.fixture(scope="module")
def stress_result(
    classified_data,
    scenarios
):

    return calculate_reverse_stress_test(
        df=classified_data,
        base_assumptions=scenarios[
            "Base Case"
        ],
        horizon=6
    )


def test_stress_threshold_exists(
    stress_result
):

    assert np.isfinite(
        stress_result[
            "Break-Even Growth %"
        ]
    )


def test_stress_threshold_reconciliation(
    stress_result
):

    assert abs(
        stress_result[
            "Threshold Net Profit"
        ]
    ) < 0.10


def test_stress_growth_headroom(
    stress_result
):

    expected = (
        stress_result[
            "Base Revenue Growth %"
        ]
        - stress_result[
            "Break-Even Growth %"
        ]
    )

    assert stress_result[
        "Growth Headroom (pp)"
    ] == pytest.approx(expected)

    assert expected > 0


def test_stress_threshold_direction(
    classified_data,
    scenarios,
    stress_result
):

    threshold = stress_result[
        "Break-Even Growth %"
    ]

    downside = scenarios[
        "Base Case"
    ].copy()

    upside = downside.copy()

    downside[
        "revenue_growth"
    ] = threshold - 0.5

    upside[
        "revenue_growth"
    ] = threshold + 0.5

    downside_forecast = (
        generate_financial_forecast(
            classified_data,
            horizon=6,
            assumptions=downside
        )
    )

    upside_forecast = (
        generate_financial_forecast(
            classified_data,
            horizon=6,
            assumptions=upside
        )
    )

    assert downside_forecast[
        "Net Profit"
    ].sum() < 0

    assert upside_forecast[
        "Net Profit"
    ].sum() > 0


def test_stress_invalid_boundaries(
    classified_data,
    scenarios
):

    with pytest.raises(ValueError):

        calculate_reverse_stress_test(
            classified_data,
            scenarios["Base Case"],
            lower_growth=20,
            upper_growth=-20
        )


def test_stress_profitable_range(
    classified_data,
    scenarios
):

    result = calculate_reverse_stress_test(
        classified_data,
        scenarios["Base Case"],
        lower_growth=5,
        upper_growth=10
    )

    assert result["Status"] == (
        "Profitable throughout tested range"
    )

    assert np.isnan(
        result["Break-Even Growth %"]
    )


def test_stress_loss_making_range(
    classified_data,
    scenarios
):

    result = calculate_reverse_stress_test(
        classified_data,
        scenarios["Base Case"],
        lower_growth=-90,
        upper_growth=-50
    )

    assert result["Status"] == (
        "Loss-making throughout tested range"
    )

    assert np.isnan(
        result["Break-Even Growth %"]
    )


# ==========================================
# SCENARIO REPORTING AND CONTROLS
# ==========================================

def test_scenario_assumption_table(
    scenarios
):

    table = generate_scenario_assumption_table(
        scenarios
    )

    assert table.shape == (3, 5)

    assert table.loc[
        table["Scenario"].eq(
            "Base Case"
        ),
        "Gross Margin %"
    ].iloc[0] == 77


def test_scenario_controls(
    scenario_forecasts
):

    controls = generate_scenario_controls(
        scenario_forecasts
    )

    assert len(controls) == 6

    assert controls[
        "Status"
    ].eq("PASS").all()


def test_duplicate_scenario_detection(
    scenario_forecasts
):

    corrupted = pd.concat(
        [
            scenario_forecasts,
            scenario_forecasts.head(1)
        ],
        ignore_index=True
    )

    controls = generate_scenario_controls(
        corrupted
    )

    selected = controls.loc[
        controls["Control"].eq(
            "Unique Scenario Periods"
        )
    ]

    assert selected.iloc[0][
        "Status"
    ] == "FAIL"


def test_profit_reconciliation_failure(
    scenario_forecasts
):

    corrupted = scenario_forecasts.copy()

    corrupted.loc[
        corrupted.index[0],
        "Net Profit"
    ] += 1000

    controls = generate_scenario_controls(
        corrupted
    )

    selected = controls.loc[
        controls["Control"].eq(
            "Net Profit Reconciliation"
        )
    ]

    assert selected.iloc[0][
        "Status"
    ] == "FAIL"


def test_empty_scenario_forecasts():

    with pytest.raises(ValueError):

        calculate_scenario_comparison(
            pd.DataFrame()
        )
