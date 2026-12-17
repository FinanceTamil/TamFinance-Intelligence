
from io import BytesIO

import pandas as pd
import pytest

from openpyxl import Workbook, load_workbook

from core.export_security import (
    sanitise_export_text,
    protect_spreadsheet_value,
    protect_dataframe,
    secure_csv_export,
    write_safe_excel_cell,
    inspect_workbook_security
)


@pytest.mark.parametrize("payload", [
    "=1+1",
    "+1+1",
    "-1+1",
    "@SUM(A1:A5)",
    "  =1+1",
    "\t=1+1",
    "\r=1+1",
    "\ufeff=1+1",
    "\u200b=1+1"
])
def test_formula_protection(payload):
    assert protect_spreadsheet_value(payload).startswith("'")


@pytest.mark.parametrize("value", [
    525000, -45000, 0, 30.10, -12.50, None, True
])
def test_numeric_preservation(value):
    assert protect_spreadsheet_value(value) == value


def test_normal_text():
    assert protect_spreadsheet_value("Product Sales") == "Product Sales"


def test_illegal_characters():
    assert sanitise_export_text("Finance\x00Report") == "FinanceReport"


def test_dataframe_protection():
    original = pd.DataFrame({
        "Account": ["=1+1", "Staff Salaries"],
        "Amount": [525000, -45000]
    })

    protected = protect_dataframe(original)

    assert protected.iloc[0, 0] == "'=1+1"
    assert protected.iloc[1, 1] == -45000
    assert original.iloc[0, 0] == "=1+1"


def test_column_protection():
    df = pd.DataFrame({"=1+1": [100]})
    assert protect_dataframe(df).columns[0] == "'=1+1"


def test_index_protection():
    df = pd.DataFrame({"Amount": [100]}, index=["=1+1"])
    assert protect_dataframe(df).index[0] == "'=1+1"


def test_secure_csv():
    df = pd.DataFrame({
        "Account": ["=1+1"],
        "Amount": [-45000]
    })

    result = secure_csv_export(df)

    assert "'=1+1" in result
    assert "-45000" in result


def test_excel_literal_text():
    workbook = Workbook()
    sheet = workbook.active

    write_safe_excel_cell(sheet["A1"], "=1+1")
    write_safe_excel_cell(sheet["B1"], -45000)

    assert sheet["A1"].data_type == "s"
    assert sheet["A1"].value == "=1+1"
    assert sheet["B1"].value == -45000

    workbook.close()


def test_excel_roundtrip():
    workbook = Workbook()

    write_safe_excel_cell(workbook.active["A1"], "=1+1")

    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()

    buffer.seek(0)
    reopened = load_workbook(buffer)

    try:
        assert reopened.active["A1"].data_type == "s"
        assert reopened.active["A1"].value == "=1+1"
    finally:
        reopened.close()


def test_formula_detection():
    workbook = Workbook()
    workbook.active["A1"] = "=1+1"

    result = inspect_workbook_security(workbook)

    assert result["Safe"] is False
    assert result["Total Findings"] == 1

    workbook.close()


def test_safe_workbook():
    workbook = Workbook()

    write_safe_excel_cell(workbook.active["A1"], "=1+1")

    assert inspect_workbook_security(workbook)["Safe"] is True

    workbook.close()


def test_hyperlink_detection():
    workbook = Workbook()
    workbook.active["A1"] = "Example"
    workbook.active["A1"].hyperlink = "https://example.com"

    assert inspect_workbook_security(workbook)["Safe"] is False

    workbook.close()


def test_long_text():
    workbook = Workbook()

    write_safe_excel_cell(workbook.active["A1"], "A" * 40000)

    assert len(workbook.active["A1"].value) <= 32767
    assert workbook.active["A1"].value.endswith("[truncated]")

    workbook.close()
