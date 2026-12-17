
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

from core.risk_engine import (
    ALERT_COLUMNS,
    get_default_risk_thresholds,
    validate_risk_thresholds,
    calculate_modified_zscore,
    detect_monthly_financial_risks,
    detect_revenue_concentration,
    detect_account_anomalies,
    detect_data_integrity_risks,
    generate_risk_alerts,
    calculate_risk_summary,
    generate_risk_distribution,
    generate_monthly_risk_trend,
    generate_anomaly_coverage,
    generate_risk_controls
)


ROOT = Path(__file__).resolve().parent.parent


# ==========================================
# FINANCIAL DATA FIXTURES
# ==========================================

def load_classified_dataset(filename):

    raw = pd.read_csv(
        ROOT / "data" / filename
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
def classified_data():

    return load_classified_dataset(
        "sample_financial_data.csv"
    )


@pytest.fixture(scope="module")
def extended_data():

    return load_classified_dataset(
        "sample_extended_financial_data.csv"
    )


@pytest.fixture(scope="module")
def original_alerts(classified_data):

    return generate_risk_alerts(
        classified_data
    )


# ==========================================
# RISK CONFIGURATION TESTS
# ==========================================

def test_default_thresholds():

    config = get_default_risk_thresholds()

    assert config["revenue_decline_medium"] == 10

    assert config["revenue_decline_high"] == 20

    assert config["anomaly_min_history"] == 6

    assert config["anomaly_zscore"] == 3.5


def test_threshold_independence():

    first = get_default_risk_thresholds()

    first["anomaly_zscore"] = 99

    second = get_default_risk_thresholds()

    assert second["anomaly_zscore"] == 3.5


def test_custom_thresholds():

    config = validate_risk_thresholds({
        "revenue_decline_medium": 5
    })

    assert config[
        "revenue_decline_medium"
    ] == 5

    assert config[
        "revenue_decline_high"
    ] == 20


@pytest.mark.parametrize(
    "thresholds",
    [
        {"unknown_threshold": 10},
        {"anomaly_zscore": -1},
        {"anomaly_zscore": np.nan},
        {"anomaly_zscore": np.inf},
        {"revenue_decline_medium": 30},
        {"concentration_high": 110},
        {"anomaly_min_history": 2},
        {"anomaly_min_history": 6.5},
        {"anomaly_lookback": 3}
    ]
)
def test_invalid_thresholds(thresholds):

    with pytest.raises(ValueError):

        validate_risk_thresholds(
            thresholds
        )


# ==========================================
# ROBUST STATISTICAL TESTS
# ==========================================

def test_modified_zscore_calculation():

    history = [
        100, 110, 120,
        130, 140
    ]

    result = calculate_modified_zscore(
        200,
        history
    )

    assert result["Median"] == 120

    assert result["MAD"] == 10

    assert result[
        "Modified Z-Score"
    ] == pytest.approx(
        0.67448975 * 8
    )


def test_negative_modified_zscore():

    result = calculate_modified_zscore(
        40,
        [100, 110, 120, 130, 140]
    )

    assert result[
        "Modified Z-Score"
    ] < 0


def test_zero_mad_no_change():

    result = calculate_modified_zscore(
        100,
        [100, 100, 100, 100]
    )

    assert result["MAD"] == 0

    assert result[
        "Modified Z-Score"
    ] == 0


def test_zero_mad_with_change():

    result = calculate_modified_zscore(
        200,
        [100, 100, 100, 100]
    )

    assert np.isnan(
        result["Modified Z-Score"]
    )

    assert result[
        "Absolute Deviation"
    ] == 100


@pytest.mark.parametrize(
    "history",
    [
        [],
        [100, np.nan],
        [100, np.inf],
        [[100, 200]]
    ]
)
def test_invalid_statistical_history(history):

    with pytest.raises(ValueError):

        calculate_modified_zscore(
            200,
            history
        )


# ==========================================
# MONTHLY FINANCIAL RISK TESTS
# ==========================================

def test_original_monthly_performance(
    classified_data
):

    alerts = detect_monthly_financial_risks(
        classified_data
    )

    assert alerts.empty


def test_revenue_decline_detection(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-03")
        & data["category"].eq("Revenue")
    )

    data.loc[mask, "amount"] *= 0.5

    alerts = detect_monthly_financial_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Revenue Deterioration"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Severity"
    ] == "HIGH"

    assert selected.iloc[0][
        "Period"
    ] == "2026-03"

    expected = (
        (97500 - 175000)
        / 175000
        * 100
    )

    assert selected.iloc[0][
        "Deviation"
    ] == pytest.approx(expected)


def test_operating_cost_escalation(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-03")
        & data["category"].eq(
            "Operating Expenses"
        )
    )

    data.loc[mask, "amount"] *= 1.5

    alerts = detect_monthly_financial_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Operating Cost Escalation"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Severity"
    ] == "HIGH"


def test_margin_compression(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-03")
        & data["category"].eq(
            "Cost of Goods Sold"
        )
    )

    data.loc[mask, "amount"] *= 2

    alerts = detect_monthly_financial_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "EBITDA Margin Compression"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Severity"
    ] == "HIGH"


def test_loss_making_period(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-03")
        & data["category"].eq("Revenue")
    )

    data.loc[mask, "amount"] *= 0.1

    alerts = detect_monthly_financial_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Loss-Making Period"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Observed Value"
    ] < 0


def test_nonconsecutive_months(
    classified_data
):

    data = classified_data.loc[
        classified_data["period"].ne(
            "2026-02"
        )
    ].copy()

    mask = (
        data["period"].eq("2026-03")
        & data["category"].eq("Revenue")
    )

    data.loc[mask, "amount"] *= 0.5

    alerts = detect_monthly_financial_risks(
        data
    )

    assert not alerts[
        "Risk Indicator"
    ].eq(
        "Revenue Deterioration"
    ).any()


# ==========================================
# REVENUE CONCENTRATION TESTS
# ==========================================

def test_original_revenue_concentration(
    classified_data
):

    alerts = detect_revenue_concentration(
        classified_data
    )

    assert len(alerts) == 3

    assert alerts[
        "Account"
    ].eq("Product Sales").all()

    assert alerts[
        "Severity"
    ].eq("MEDIUM").all()


def test_revenue_concentration_percentage(
    classified_data
):

    alerts = detect_revenue_concentration(
        classified_data
    )

    january = alerts.loc[
        alerts["Period"].eq("2026-01")
    ].iloc[0]

    assert january[
        "Observed Value"
    ] == pytest.approx(
        120000 / 155000 * 100
    )


def test_high_revenue_concentration(
    classified_data
):

    data = classified_data.copy()

    mask = data["account"].eq(
        "Service Revenue"
    )

    data.loc[mask, "amount"] = 1000

    alerts = detect_revenue_concentration(
        data
    )

    assert len(alerts) == 3

    assert alerts[
        "Severity"
    ].eq("HIGH").all()


def test_concentration_with_negative_revenue(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-01")
        & data["account"].eq(
            "Service Revenue"
        )
    )

    data.loc[mask, "amount"] = -1000

    alerts = detect_revenue_concentration(
        data
    )

    assert not alerts[
        "Period"
    ].eq("2026-01").any()


# ==========================================
# STATISTICAL ANOMALY TESTS
# ==========================================

def test_insufficient_anomaly_history(
    classified_data
):

    alerts = detect_account_anomalies(
        classified_data
    )

    assert alerts.empty


def test_extended_anomaly_coverage(
    extended_data
):

    coverage = generate_anomaly_coverage(
        extended_data
    )

    assert len(coverage) == 10

    assert coverage[
        "Observed Months"
    ].eq(24).all()

    assert coverage[
        "Eligible Anomaly Observations"
    ].eq(18).all()


def test_injected_technology_anomaly(
    extended_data
):

    data = extended_data.copy()

    mask = (
        data["period"].eq("2025-07")
        & data["account"].eq(
            "Technology Costs"
        )
    )

    assert mask.any()

    data.loc[mask, "amount"] -= 100000

    alerts = detect_account_anomalies(
        data
    )

    selected = alerts.loc[
        alerts["Period"].eq("2025-07")
        & alerts["Account"].eq(
            "Technology Costs"
        )
    ]

    assert len(selected) >= 1


def test_no_lookahead_bias(
    extended_data
):

    full = detect_account_anomalies(
        extended_data
    )

    truncated = extended_data.loc[
        extended_data["period"].le(
            "2025-07"
        )
    ].copy()

    partial = detect_account_anomalies(
        truncated
    )

    expected = full.loc[
        full["Period"].le("2025-07")
    ].reset_index(drop=True)

    pd.testing.assert_frame_equal(
        expected,
        partial.reset_index(drop=True),
        check_dtype=False
    )


def test_materiality_filter(
    extended_data
):

    alerts = detect_account_anomalies(
        extended_data,
        thresholds={
            "anomaly_min_amount": 1e12
        }
    )

    assert alerts.empty


def test_stable_baseline_deviation(
    extended_data
):

    data = extended_data.copy()

    account_mask = data["account"].eq(
        "Office Rent"
    )

    data.loc[
        account_mask,
        "amount"
    ] = -5000

    anomaly_mask = (
        account_mask
        & data["period"].eq("2025-07")
    )

    data.loc[
        anomaly_mask,
        "amount"
    ] = -15000

    alerts = detect_account_anomalies(
        data
    )

    selected = alerts.loc[
        alerts["Account"].eq("Office Rent")
        & alerts["Period"].eq("2025-07")
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Risk Indicator"
    ] == "Stable Baseline Deviation"

    assert selected.iloc[0][
        "Deviation"
    ] == pytest.approx(10000)


# ==========================================
# DATA INTEGRITY TESTS
# ==========================================

def test_clean_data_integrity(
    classified_data
):

    alerts = detect_data_integrity_risks(
        classified_data
    )

    assert alerts.empty


def test_duplicate_detection(
    classified_data
):

    data = pd.concat(
        [
            classified_data,
            classified_data.head(1)
        ],
        ignore_index=True
    )

    alerts = detect_data_integrity_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Potential Duplicate Records"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Observed Value"
    ] == 1


def test_unexpected_expense_sign(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-01")
        & data["account"].eq(
            "Staff Salaries"
        )
    )

    data.loc[mask, "amount"] *= -1

    alerts = detect_data_integrity_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Unexpected Accounting Sign"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Account"
    ] == "Staff Salaries"


def test_unexpected_revenue_sign(
    classified_data
):

    data = classified_data.copy()

    mask = (
        data["period"].eq("2026-01")
        & data["account"].eq(
            "Product Sales"
        )
    )

    data.loc[mask, "amount"] *= -1

    alerts = detect_data_integrity_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Unexpected Accounting Sign"
        )
    ]

    assert len(selected) == 1


def test_missing_period_detection(
    classified_data
):

    data = classified_data.loc[
        classified_data["period"].ne(
            "2026-02"
        )
    ].copy()

    alerts = detect_data_integrity_risks(
        data
    )

    selected = alerts.loc[
        alerts["Risk Indicator"].eq(
            "Missing Financial Period"
        )
    ]

    assert len(selected) == 1

    assert selected.iloc[0][
        "Period"
    ] == "2026-02"


# ==========================================
# UNIFIED RISK REPORTING TESTS
# ==========================================

def test_alert_schema(original_alerts):

    assert original_alerts.columns.tolist() == (
        ALERT_COLUMNS
    )


def test_original_total_alerts(original_alerts):

    assert len(original_alerts) == 3


def test_original_risk_summary(
    original_alerts
):

    summary = calculate_risk_summary(
        original_alerts
    )

    assert summary["Total Alerts"] == 3

    assert summary["Medium Alerts"] == 3

    assert summary["High Alerts"] == 0

    assert summary["Critical Alerts"] == 0

    assert summary[
        "Weighted Alert Count"
    ] == 6

    assert summary[
        "Monitoring Status"
    ] == "REVIEW REQUIRED"


def test_risk_distribution(
    original_alerts
):

    distribution = generate_risk_distribution(
        original_alerts
    )

    assert distribution[
        "Total Alerts"
    ].sum() == len(original_alerts)


def test_monthly_risk_trend(
    classified_data,
    original_alerts
):

    trend = generate_monthly_risk_trend(
        classified_data,
        original_alerts
    )

    assert len(trend) == 3

    assert trend[
        "Total Alerts"
    ].tolist() == [1, 1, 1]


def test_original_anomaly_coverage(
    classified_data
):

    coverage = generate_anomaly_coverage(
        classified_data
    )

    assert len(coverage) == 10

    assert coverage[
        "Monitoring Status"
    ].eq(
        "Insufficient History"
    ).all()


def test_original_risk_controls(
    classified_data,
    original_alerts
):

    controls = generate_risk_controls(
        classified_data,
        original_alerts
    )

    assert controls[
        "Status"
    ].eq("PASS").sum() == 3

    assert controls[
        "Status"
    ].eq("REVIEW").sum() == 1

    assert not controls[
        "Status"
    ].eq("FAIL").any()


def test_extended_risk_controls(
    extended_data
):

    alerts = generate_risk_alerts(
        extended_data
    )

    controls = generate_risk_controls(
        extended_data,
        alerts
    )

    assert controls[
        "Status"
    ].eq("PASS").all()


def test_empty_alert_summary():

    alerts = pd.DataFrame(
        columns=ALERT_COLUMNS
    )

    summary = calculate_risk_summary(
        alerts
    )

    assert summary["Total Alerts"] == 0

    assert summary[
        "Monitoring Status"
    ] == "NO ALERTS DETECTED"


def test_empty_alert_distribution():

    alerts = pd.DataFrame(
        columns=ALERT_COLUMNS
    )

    distribution = generate_risk_distribution(
        alerts
    )

    assert distribution.empty


def test_invalid_alert_severity(
    classified_data,
    original_alerts
):

    corrupted = original_alerts.copy()

    corrupted.loc[
        corrupted.index[0],
        "Severity"
    ] = "UNKNOWN"

    controls = generate_risk_controls(
        classified_data,
        corrupted
    )

    selected = controls.loc[
        controls["Control"].eq(
            "Risk Severity Integrity"
        )
    ]

    assert selected.iloc[0][
        "Status"
    ] == "FAIL"


def test_missing_alert_explanation(
    classified_data,
    original_alerts
):

    corrupted = original_alerts.copy()

    corrupted.loc[
        corrupted.index[0],
        "Explanation"
    ] = ""

    controls = generate_risk_controls(
        classified_data,
        corrupted
    )

    selected = controls.loc[
        controls["Control"].eq(
            "Alert Explainability"
        )
    ]

    assert selected.iloc[0][
        "Status"
    ] == "FAIL"
