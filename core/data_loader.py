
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

    from core.deployment_config import is_public_demo
    if is_public_demo() and (len(df) > 100000 or len(df.columns) > 100):
        raise ValueError("Public datasets are limited to 100,000 rows and 100 columns.")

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


def validate_upload(filename, content):
    import io
    import zipfile
    from core.deployment_config import is_public_demo
    if not is_public_demo():
        return
    if not content or len(content) > 10 * 1024 * 1024:
        raise ValueError("Public uploads must be nonempty and no larger than 10 MB.")
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise ValueError("Only CSV and XLSX files are supported.")
    if suffix == ".xlsx":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(e.file_size for e in entries) > 50 * 1024 * 1024:
                    raise ValueError("Excel workbook exceeds public processing limits.")
                if "xl/workbook.xml" not in archive.namelist() or any(e.flag_bits & 1 for e in entries):
                    raise ValueError("Invalid or encrypted Excel workbook.")
        except zipfile.BadZipFile as exc:
            raise ValueError("Invalid Excel workbook.") from exc
