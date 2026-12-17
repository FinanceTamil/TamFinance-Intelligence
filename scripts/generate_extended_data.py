
from pathlib import Path

import numpy as np
import pandas as pd


# ==========================================
# DATA GENERATION CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parent.parent

OUTPUT = (
    ROOT
    / "data"
    / "sample_extended_financial_data.csv"
)

RANDOM_SEED = 42

START_PERIOD = "2024-01"

HISTORICAL_MONTHS = 24


# ==========================================
# SYNTHETIC FINANCIAL DATA GENERATOR
# ==========================================

def generate_extended_financial_data():

    rng = np.random.default_rng(
        RANDOM_SEED
    )

    periods = pd.period_range(
        start=START_PERIOD,
        periods=HISTORICAL_MONTHS,
        freq="M"
    )

    records = []

    seasonal_factors = {
        1: 0.94,
        2: 0.96,
        3: 1.02,
        4: 1.00,
        5: 1.03,
        6: 1.06,
        7: 0.97,
        8: 0.92,
        9: 1.05,
        10: 1.08,
        11: 1.12,
        12: 1.18
    }

    for index, period in enumerate(periods):

        date = period.end_time.strftime(
            "%Y-%m-%d"
        )

        month = period.month

        seasonal_factor = (
            seasonal_factors[month]
        )

        # ==================================
        # REVENUE DRIVERS
        # ==================================

        product_sales = (
            90000
            * (1.025 ** index)
            * seasonal_factor
            * rng.uniform(0.95, 1.05)
        )

        service_revenue = (
            25000
            * (1.03 ** index)
            * rng.uniform(0.97, 1.03)
        )

        product_sales = round(
            product_sales,
            2
        )

        service_revenue = round(
            service_revenue,
            2
        )

        total_revenue = (
            product_sales
            + service_revenue
        )

        # ==================================
        # DIRECT COSTS
        # ==================================

        direct_cost_ratio = rng.uniform(
            0.21,
            0.26
        )

        direct_costs = -round(
            total_revenue
            * direct_cost_ratio,
            2
        )

        # ==================================
        # OPERATING EXPENSES
        # ==================================

        salaries = -round(
            35000
            * (1.012 ** index)
            * rng.uniform(0.98, 1.02),
            2
        )

        marketing_multiplier = (
            1.25
            if month in [3, 9, 11, 12]
            else 1.0
        )

        marketing = -round(
            10000
            * (1.015 ** index)
            * marketing_multiplier
            * rng.uniform(0.85, 1.15),
            2
        )

        technology = -round(
            8500
            * (1.018 ** index)
            * rng.uniform(0.95, 1.05),
            2
        )

        # Simulated exceptional technology cost.

        if str(period) == "2025-07":

            technology -= 12000

        rent = (
            -4500
            if period.year == 2024
            else -4750
        )

        # ==================================
        # NON-CASH AND FINANCING EXPENSES
        # ==================================

        depreciation = (
            -2500
            if period.year == 2024
            else -3000
        )

        interest = -round(
            1800 + index * 15,
            2
        )

        # ==================================
        # TAX CALCULATION
        # ==================================

        earnings_before_tax = sum([
            total_revenue,
            direct_costs,
            salaries,
            marketing,
            technology,
            rent,
            depreciation,
            interest
        ])

        tax = -round(
            max(earnings_before_tax, 0)
            * 0.25,
            2
        )

        # ==================================
        # MONTHLY FINANCIAL RECORDS
        # ==================================

        monthly_accounts = [

            (
                "Product Sales",
                product_sales,
                "Sales"
            ),

            (
                "Service Revenue",
                service_revenue,
                "Sales"
            ),

            (
                "Direct Costs",
                direct_costs,
                "Operations"
            ),

            (
                "Staff Salaries",
                salaries,
                "HR"
            ),

            (
                "Marketing Expenses",
                marketing,
                "Marketing"
            ),

            (
                "Technology Costs",
                technology,
                "IT"
            ),

            (
                "Office Rent",
                rent,
                "Administration"
            ),

            (
                "Depreciation",
                depreciation,
                "Finance"
            ),

            (
                "Interest Expense",
                interest,
                "Finance"
            ),

            (
                "Tax Expense",
                tax,
                "Finance"
            )
        ]

        for account, amount, department in (
            monthly_accounts
        ):

            records.append({

                "Transaction Date": date,

                "Account Name": account,

                "Amount": round(amount, 2),

                "Department": department
            })

    return pd.DataFrame(records)


# ==========================================
# DATASET VALIDATION
# ==========================================

def validate_generated_dataset(df):

    expected_records = (
        HISTORICAL_MONTHS * 10
    )

    if len(df) != expected_records:

        raise ValueError(
            "Unexpected record count."
        )

    if df.isna().any().any():

        raise ValueError(
            "Generated dataset contains "
            "missing values."
        )

    if df.duplicated().any():

        raise ValueError(
            "Generated dataset contains "
            "duplicate records."
        )

    if not np.isfinite(
        df["Amount"].to_numpy()
    ).all():

        raise ValueError(
            "Generated dataset contains "
            "invalid financial amounts."
        )

    months = pd.to_datetime(
        df["Transaction Date"]
    ).dt.to_period("M")

    if months.nunique() != HISTORICAL_MONTHS:

        raise ValueError(
            "Unexpected historical coverage."
        )

    if df["Account Name"].nunique() != 10:

        raise ValueError(
            "Unexpected financial account count."
        )

    if df["Department"].nunique() != 7:

        raise ValueError(
            "Unexpected department count."
        )

    return True


# ==========================================
# SAVE SYNTHETIC DATASET
# ==========================================

def main():

    df = generate_extended_financial_data()

    validate_generated_dataset(df)

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT,
        index=False,
        float_format="%.2f"
    )

    revenue = df.loc[
        df["Account Name"].isin([
            "Product Sales",
            "Service Revenue"
        ]),
        "Amount"
    ].sum()

    print("=" * 50)

    print(
        "TAMFINANCE EXTENDED DATASET GENERATED"
    )

    print("=" * 50)

    print(f"File: {OUTPUT.name}")

    print(f"Records: {len(df)}")

    print(f"Columns: {len(df.columns)}")

    print(
        "Historical months: "
        f"{HISTORICAL_MONTHS}"
    )

    print(
        "First transaction: "
        f"{df['Transaction Date'].min()}"
    )

    print(
        "Last transaction: "
        f"{df['Transaction Date'].max()}"
    )

    print(
        "Financial accounts: "
        f"{df['Account Name'].nunique()}"
    )

    print(
        "Departments: "
        f"{df['Department'].nunique()}"
    )

    print(
        f"Total revenue: EUR {revenue:,.2f}"
    )

    print(
        "Total net profit: EUR "
        f"{df['Amount'].sum():,.2f}"
    )

    print(
        "Missing values: "
        f"{df.isna().sum().sum()}"
    )

    print(
        "Duplicate records: "
        f"{df.duplicated().sum()}"
    )

    print(
        "Data validation: PASSED"
    )

    print("=" * 50)


if __name__ == "__main__":

    main()
