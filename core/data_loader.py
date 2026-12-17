
import pandas as pd
from pathlib import Path


def load_financial_data(uploaded_file, sheet_name=0):
    """
    Read financial data from CSV or Excel files.
    """

    extension = Path(uploaded_file.name).suffix.lower()

    uploaded_file.seek(0)

    if extension == ".csv":
        df = pd.read_csv(uploaded_file)

    elif extension == ".xlsx":
        df = pd.read_excel(
            uploaded_file,
            sheet_name=sheet_name
        )

    else:
        raise ValueError("Unsupported file format.")

    # Remove unnecessary spaces from column names
    df.columns = [
        str(column).strip()
        for column in df.columns
    ]

    return df


def inspect_data(df):
    """
    Generate a financial data quality summary.
    """

    return {
        "rows": len(df),
        "columns": len(df.columns),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": len(
            df.select_dtypes(include="number").columns
        )
    }
