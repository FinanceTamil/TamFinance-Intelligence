
from pathlib import Path

import pandas as pd
import numpy as np
import pytest

from core.data_mapper import (
    standardise_financial_data,
    validate_financial_data
)

from core.account_classifier import (
    generate_account_mapping,
    apply_account_mapping
)

from core.financial_engine import (
    calculate_income_statement,
    calculate_monthly_performance,
    calculate_executive_summary,
    generate_financial_controls
)


# ==========================================
# PREPARE TEST FINANCIAL DATA
# ==========================================

@pytest.fixture
def financial_data():

    project_root = (
        Path(__file__).resolve().parent.parent
    )

    file_path = (
        project_root
        / "data"
        / "sample_financial_data.csv"
    )

    raw_data = pd.read_csv(file_path)

    standardised = standardise_financial_data(
        df=raw_data,
        date_column="Transaction Date",
        account_column="Account Name",
        amount_column="Amount",
        department_column="Department",
        date_format="%Y-%m-%d"
    )

    validation = validate_financial_data(
        standardised
    )

    assert validation["invalid_records"] == 0

    mapping = generate_account_mapping(
        standardised
    )

    mapping.loc[
        mapping["Account"] == "Tax Expense",
        "Final Category"
    ] = "Income Tax"

    mapping["Approved"] = True

    return apply_account_mapping(
        standardised,
        mapping
    )


# ==========================================
# TEST 01 — DATA INTEGRITY
# ==========================================

def test_data_integrity(financial_data):

    assert len(financial_data) == 30

    assert financial_data["account"].nunique() == 10

    assert financial_data["category"].nunique() == 6

    assert financial_data["period"].nunique() == 3


# ==========================================
# TEST 02 — REVENUE
# ==========================================

def test_revenue(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["Revenue"] == pytest.approx(
        525000
    )


# ==========================================
# TEST 03 — GROSS PROFIT
# ==========================================

def test_gross_profit(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["Cost of Goods Sold"] == (
        pytest.approx(-120000)
    )

    assert results["Gross Profit"] == (
        pytest.approx(405000)
    )


# ==========================================
# TEST 04 — OPERATING EXPENSES
# ==========================================

def test_operating_expenses(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["Operating Expenses"] == (
        pytest.approx(-247000)
    )


# ==========================================
# TEST 05 — EBITDA
# ==========================================

def test_ebitda(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["EBITDA"] == pytest.approx(
        158000
    )


# ==========================================
# TEST 06 — EBIT
# ==========================================

def test_ebit(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results[
        "Depreciation & Amortisation"
    ] == pytest.approx(-9000)

    assert results["EBIT"] == pytest.approx(
        149000
    )


# ==========================================
# TEST 07 — PROFIT BEFORE TAX
# ==========================================

def test_ebt(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["Finance Costs"] == (
        pytest.approx(-6000)
    )

    assert results["EBT"] == pytest.approx(
        143000
    )


# ==========================================
# TEST 08 — NET PROFIT
# ==========================================

def test_net_profit(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["Income Tax"] == (
        pytest.approx(-36000)
    )

    assert results["Net Profit"] == (
        pytest.approx(107000)
    )


# ==========================================
# TEST 09 — FINANCIAL MARGINS
# ==========================================

def test_financial_margins(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results["Gross Margin"] == (
        pytest.approx(405000 / 525000 * 100)
    )

    assert results["EBITDA Margin"] == (
        pytest.approx(158000 / 525000 * 100)
    )

    assert results["Operating Margin"] == (
        pytest.approx(149000 / 525000 * 100)
    )

    assert results["Net Profit Margin"] == (
        pytest.approx(107000 / 525000 * 100)
    )


# ==========================================
# TEST 10 — MONTHLY REVENUE
# ==========================================

def test_monthly_revenue(financial_data):

    monthly = calculate_monthly_performance(
        financial_data
    )

    assert monthly["Period"].tolist() == [
        "2026-01",
        "2026-02",
        "2026-03"
    ]

    assert monthly["Revenue"].tolist() == [
        155000,
        175000,
        195000
    ]


# ==========================================
# TEST 11 — MONTHLY NET PROFIT
# ==========================================

def test_monthly_profit(financial_data):

    monthly = calculate_monthly_performance(
        financial_data
    )

    assert monthly["EBITDA"].tolist() == [
        43000,
        52000,
        63000
    ]

    assert monthly["Net Profit"].tolist() == [
        28000,
        35000,
        44000
    ]


# ==========================================
# TEST 12 — REVENUE GROWTH
# ==========================================

def test_revenue_growth(financial_data):

    monthly = calculate_monthly_performance(
        financial_data
    )

    assert pd.isna(
        monthly.iloc[0]["Revenue Growth"]
    )

    assert monthly.iloc[1][
        "Revenue Growth"
    ] == pytest.approx(
        (175000 - 155000) / 155000 * 100
    )

    assert monthly.iloc[2][
        "Revenue Growth"
    ] == pytest.approx(
        (195000 - 175000) / 175000 * 100
    )

    summary = calculate_executive_summary(
        financial_data
    )

    assert summary[
        "First-to-Last Revenue Growth"
    ] == pytest.approx(
        (195000 - 155000) / 155000 * 100
    )


# ==========================================
# TEST 13 — FINANCIAL RECONCILIATION
# ==========================================

def test_reconciliation(financial_data):

    results = calculate_income_statement(
        financial_data
    )

    assert results[
        "Reconciliation Difference"
    ] == pytest.approx(0)

    assert results["Source Total"] == (
        pytest.approx(107000)
    )


# ==========================================
# TEST 14 — FINANCIAL CONTROLS
# ==========================================

def test_financial_controls(financial_data):

    controls = generate_financial_controls(
        financial_data
    )

    assert len(controls) == 5

    assert controls["Status"].eq("PASS").all()


# ==========================================
# TEST 15 — EMPTY DATASET
# ==========================================

def test_empty_dataset(financial_data):

    empty_data = financial_data.iloc[0:0]

    with pytest.raises(ValueError):

        calculate_income_statement(
            empty_data
        )


# ==========================================
# TEST 16 — UNCLASSIFIED ACCOUNTS
# ==========================================

def test_unclassified_accounts(financial_data):

    invalid_data = financial_data.copy()

    invalid_data.loc[
        invalid_data.index[0],
        "category"
    ] = "Unclassified"

    with pytest.raises(ValueError):

        calculate_income_statement(
            invalid_data
        )


# ==========================================
# TEST 17 — ZERO REVENUE
# ==========================================

def test_zero_revenue(financial_data):

    zero_revenue = financial_data.copy()

    zero_revenue.loc[
        zero_revenue["category"] == "Revenue",
        "amount"
    ] = 0

    results = calculate_income_statement(
        zero_revenue
    )

    assert results["Revenue"] == 0

    assert np.isnan(results["Gross Margin"])

    assert np.isnan(results["EBITDA Margin"])

    assert np.isnan(results["Net Profit Margin"])


# ==========================================
# TEST 18 — INCORRECT EXPENSE SIGNS
# ==========================================

def test_expense_sign_control(financial_data):

    invalid_data = financial_data.copy()

    mask = (
        invalid_data["category"]
        == "Operating Expenses"
    )

    invalid_data.loc[
        mask,
        "amount"
    ] = invalid_data.loc[
        mask,
        "amount"
    ].abs()

    controls = generate_financial_controls(
        invalid_data
    )

    expense_control = controls.loc[
        controls["Control"]
        == "Expense Sign Convention",
        "Status"
    ].iloc[0]

    assert expense_control == "REVIEW"


# ==========================================
# TEST 19 — MISSING REPORTING MONTH
# ==========================================

def test_missing_reporting_month(financial_data):

    incomplete_data = financial_data[
        financial_data["period"] != "2026-02"
    ].copy()

    monthly = calculate_monthly_performance(
        incomplete_data
    )

    assert len(monthly) == 2

    assert pd.isna(
        monthly.iloc[1]["Revenue Growth"]
    )


# ==========================================
# TEST 20 — INVALID FINANCIAL AMOUNTS
# ==========================================

def test_invalid_amounts(financial_data):

    invalid_data = financial_data.copy()

    invalid_data["amount"] = (
        invalid_data["amount"].astype(float)
    )

    invalid_data.loc[
        invalid_data.index[0],
        "amount"
    ] = np.inf

    with pytest.raises(ValueError):

        calculate_income_statement(
            invalid_data
        )
