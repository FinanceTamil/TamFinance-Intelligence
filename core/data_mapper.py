
import pandas as pd
import numpy as np


def standardise_financial_data(
    df,
    date_column,
    account_column,
    amount_column,
    department_column=None,
    date_format="%Y-%m-%d"
):
    """
    Convert company-specific financial data
    into a universal financial structure.
    """

    selected_columns = [
        date_column,
        account_column,
        amount_column
    ]

    if department_column is not None:
        selected_columns.append(department_column)

    if len(set(selected_columns)) != len(selected_columns):
        raise ValueError(
            "Each financial field must use a distinct column."
        )

    standardised = pd.DataFrame()

    # Convert dates
    standardised["date"] = pd.to_datetime(
        df[date_column],
        format=date_format,
        errors="coerce"
    )

    # Standardise account names
    standardised["account"] = (
        df[account_column]
        .astype("string")
        .str.strip()
    )

    # Convert amounts into numbers
    standardised["amount"] = pd.to_numeric(
        df[amount_column],
        errors="coerce"
    )

    # Optional department information
    if department_column is not None:

        standardised["department"] = (
            df[department_column]
            .astype("string")
            .str.strip()
            .fillna("Unassigned")
            .replace("", "Unassigned")
        )

    else:

        standardised["department"] = "Unassigned"

    # Extract reporting period
    standardised["year"] = (
        standardised["date"].dt.year
    )

    standardised["month"] = (
        standardised["date"].dt.month
    )

    standardised["period"] = (
        standardised["date"]
        .dt.to_period("M")
        .astype("string")
    )

    return standardised


def validate_financial_data(df):
    """
    Identify invalid financial records.
    """

    invalid_dates = df["date"].isna()

    invalid_accounts = (
        df["account"].isna()
        | df["account"].eq("").fillna(False)
    )

    invalid_amounts = (
        df["amount"].isna()
        | ~np.isfinite(df["amount"])
    )

    invalid_rows = (
        invalid_dates
        | invalid_accounts
        | invalid_amounts
    )

    return {
        "total_records": len(df),
        "valid_records": int((~invalid_rows).sum()),
        "invalid_records": int(invalid_rows.sum()),
        "invalid_dates": int(invalid_dates.sum()),
        "invalid_accounts": int(invalid_accounts.sum()),
        "invalid_amounts": int(invalid_amounts.sum()),
        "invalid_data": df.loc[invalid_rows].copy()
    }
