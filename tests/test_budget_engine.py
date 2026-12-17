
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from core.data_mapper import standardise_financial_data

from core.account_classifier import (
    generate_account_mapping,
    apply_account_mapping
)

from core.budget_manager import (
    generate_budget_account_mapping,
    generate_budget_department_mapping,
    apply_budget_mappings
)

from core.budget_engine import (
    reconcile_budget_accounts,
    generate_budget_reconciliation,
    calculate_budget_variances,
    calculate_budget_summary,
    calculate_monthly_budget_performance,
    calculate_department_variances,
    calculate_profit_variance_bridge,
    detect_material_variances,
    generate_budget_controls,
    add_variance_metrics
)


ROOT = Path(__file__).resolve().parent.parent


# ==========================================
# PREPARE TEST DATASETS
# ==========================================

@pytest.fixture
def datasets():

    actual_raw = pd.read_csv(
        ROOT / "data/sample_financial_data.csv"
    )

    budget_raw = pd.read_csv(
        ROOT / "data/sample_budget_data.csv"
    )

    def standardise(df):

        return standardise_financial_data(
            df=df,
            date_column="Transaction Date",
            account_column="Account Name",
            amount_column="Amount",
            department_column="Department",
            date_format="%Y-%m-%d"
        )

    actual = standardise(actual_raw)

    budget = standardise(budget_raw)

    mapping = generate_account_mapping(actual)

    mapping.loc[
        mapping["Account"] == "Tax Expense",
        "Final Category"
    ] = "Income Tax"

    mapping["Approved"] = True

    actual = apply_account_mapping(
        actual,
        mapping
    )

    account_mapping = (
        generate_budget_account_mapping(
            budget,
            actual
        )
    )

    department_mapping = (
        generate_budget_department_mapping(
            budget,
            actual
        )
    )

    account_mapping["Approved"] = True

    department_mapping["Approved"] = True

    budget = apply_budget_mappings(
        budget_df=budget,
        actual_df=actual,
        account_mapping=account_mapping,
        department_mapping=department_mapping
    )

    return actual, budget


# ==========================================
# DATA INTEGRITY TESTS
# ==========================================

def test_actual_record_count(datasets):

    actual, budget = datasets

    assert len(actual) == 30


def test_budget_record_count(datasets):

    actual, budget = datasets

    assert len(budget) == 30


def test_account_count(datasets):

    actual, budget = datasets

    assert actual["account"].nunique() == 10

    assert budget["account"].nunique() == 10


def test_department_count(datasets):

    actual, budget = datasets

    assert actual["department"].nunique() == 7

    assert budget["department"].nunique() == 7


# ==========================================
# RECONCILIATION TESTS
# ==========================================

def test_complete_reconciliation(datasets):

    actual, budget = datasets

    comparison = reconcile_budget_accounts(
        actual,
        budget
    )

    result = generate_budget_reconciliation(
        comparison
    )

    assert result["Matched Records"] == 30

    assert result["Match Rate"] == 100

    assert result["Ready for Analysis"] is True


def test_missing_budget_detection(datasets):

    actual, budget = datasets

    incomplete_budget = budget.iloc[1:].copy()

    comparison = reconcile_budget_accounts(
        actual,
        incomplete_budget
    )

    result = generate_budget_reconciliation(
        comparison
    )

    assert result["Missing Budget Records"] == 1

    assert result["Ready for Analysis"] is False


def test_missing_actual_detection(datasets):

    actual, budget = datasets

    incomplete_actual = actual.iloc[1:].copy()

    comparison = reconcile_budget_accounts(
        incomplete_actual,
        budget
    )

    result = generate_budget_reconciliation(
        comparison
    )

    assert result["Missing Actual Records"] == 1


def test_incomplete_reconciliation_blocks_analysis(
    datasets
):

    actual, budget = datasets

    with pytest.raises(ValueError):

        calculate_budget_variances(
            actual,
            budget.iloc[1:].copy()
        )


# ==========================================
# FINANCIAL ACCURACY TESTS
# ==========================================

@pytest.mark.parametrize(
    "metric,expected_actual,expected_budget,expected_variance",
    [
        ("Revenue", 525000, 515000, 10000),
        ("Gross Profit", 405000, 398000, 7000),
        ("EBITDA", 158000, 158000, 0),
        ("EBIT", 149000, 149000, 0),
        ("Net Profit", 107000, 107000, 0)
    ]
)
def test_financial_summary(
    datasets,
    metric,
    expected_actual,
    expected_budget,
    expected_variance
):

    actual, budget = datasets

    summary = calculate_budget_summary(
        actual,
        budget
    )

    result = summary[metric]

    assert result["Actual"] == pytest.approx(
        expected_actual
    )

    assert result["Budget"] == pytest.approx(
        expected_budget
    )

    assert result["Variance"] == pytest.approx(
        expected_variance
    )


def test_revenue_variance_percentage(datasets):

    actual, budget = datasets

    summary = calculate_budget_summary(
        actual,
        budget
    )

    assert summary["Revenue"][
        "Variance %"
    ] == pytest.approx(
        10000 / 515000 * 100
    )


def test_operating_expense_variance(datasets):

    actual, budget = datasets

    result = calculate_budget_variances(
        actual,
        budget
    )

    row = result.loc[
        result["Financial Item"]
        == "Operating Expenses"
    ].iloc[0]

    assert row["Variance"] == -7000

    assert row["Impact"] == "Unfavourable"


# ==========================================
# MONTHLY PERFORMANCE TESTS
# ==========================================

@pytest.mark.parametrize(
    "period,expected_actual,expected_budget",
    [
        ("2026-01", 28000, 33000),
        ("2026-02", 35000, 34000),
        ("2026-03", 44000, 40000)
    ]
)
def test_monthly_profit(
    datasets,
    period,
    expected_actual,
    expected_budget
):

    actual, budget = datasets

    monthly = (
        calculate_monthly_budget_performance(
            actual,
            budget
        )
    )

    row = monthly.loc[
        monthly["Period"].eq(period)
        & monthly["Financial Item"].eq(
            "Net Profit"
        )
    ].iloc[0]

    assert row["Actual"] == expected_actual

    assert row["Budget"] == expected_budget


# ==========================================
# DEPARTMENT PERFORMANCE TESTS
# ==========================================

def test_marketing_variance(datasets):

    actual, budget = datasets

    departments = calculate_department_variances(
        actual,
        budget
    )

    marketing = departments.loc[
        departments["Department"]
        == "Marketing"
    ]

    assert marketing["Variance"].sum() == -4000


def test_hr_variance(datasets):

    actual, budget = datasets

    departments = calculate_department_variances(
        actual,
        budget
    )

    hr = departments.loc[
        departments["Department"] == "HR"
    ]

    assert hr["Variance"].sum() == -3000


# ==========================================
# VARIANCE EDGE CASES
# ==========================================

def test_zero_budget_percentage():

    table = pd.DataFrame({
        "Actual": [-5000],
        "Budget": [0]
    })

    result = add_variance_metrics(table)

    assert np.isnan(
        result.iloc[0]["Variance %"]
    )

    assert result.iloc[0][
        "Impact"
    ] == "Unfavourable"


def test_expense_underspending():

    table = pd.DataFrame({
        "Actual": [-8000],
        "Budget": [-10000]
    })

    result = add_variance_metrics(table)

    assert result.iloc[0]["Variance"] == 2000

    assert result.iloc[0][
        "Impact"
    ] == "Favourable"


def test_budget_utilisation():

    table = pd.DataFrame({
        "Actual": [-12000],
        "Budget": [-10000]
    })

    result = add_variance_metrics(table)

    assert result.iloc[0][
        "Budget Utilisation %"
    ] == pytest.approx(120)


def test_missing_values_require_review():

    table = pd.DataFrame({
        "Actual": [5000],
        "Budget": [np.nan]
    })

    result = add_variance_metrics(table)

    assert result.iloc[0][
        "Impact"
    ] == "Review Required"

    assert np.isnan(
        result.iloc[0]["Variance"]
    )


# ==========================================
# MATERIAL VARIANCE TESTS
# ==========================================

def test_material_variances(datasets):

    actual, budget = datasets

    comparison = reconcile_budget_accounts(
        actual,
        budget
    )

    material = detect_material_variances(
        comparison,
        amount_threshold=1000,
        percentage_threshold=5
    )

    assert len(material) == 14


def test_materiality_threshold_change(datasets):

    actual, budget = datasets

    comparison = reconcile_budget_accounts(
        actual,
        budget
    )

    material = detect_material_variances(
        comparison,
        amount_threshold=5000,
        percentage_threshold=100
    )

    assert len(material) == 3


# ==========================================
# PROFIT BRIDGE TEST
# ==========================================

def test_profit_bridge_reconciliation(datasets):

    actual, budget = datasets

    bridge = calculate_profit_variance_bridge(
        actual,
        budget
    )

    starting_profit = bridge.loc[
        bridge["Type"] == "absolute",
        "Amount"
    ].sum()

    variance_drivers = bridge.loc[
        bridge["Type"] == "relative",
        "Amount"
    ].sum()

    ending_profit = bridge.loc[
        bridge["Type"] == "total",
        "Amount"
    ].sum()

    assert (
        starting_profit + variance_drivers
    ) == pytest.approx(ending_profit)


# ==========================================
# FINANCIAL CONTROL TESTS
# ==========================================

def test_all_budget_controls_pass(datasets):

    actual, budget = datasets

    controls = generate_budget_controls(
        actual,
        budget
    )

    assert controls["Status"].eq(
        "PASS"
    ).all()


def test_empty_budget_rejected(datasets):

    actual, budget = datasets

    with pytest.raises(ValueError):

        calculate_budget_variances(
            actual,
            budget.iloc[0:0]
        )
