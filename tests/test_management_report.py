
import json
from io import BytesIO
from pathlib import Path
from copy import deepcopy

import pandas as pd
import pytest

from openpyxl import load_workbook

from core.data_mapper import standardise_financial_data

from core.account_classifier import (
    generate_account_mapping,
    apply_account_mapping
)

from core.management_report import (
    REPORT_TYPES,
    REPORT_SECTIONS,
    generate_management_report,
    validate_report_configuration,
    serialise_management_report,
    get_report_section_summary,
    create_report_filename
)

from core.pdf_exporter import (
    export_management_pdf
)

from core.excel_exporter import (
    export_management_excel,
    sanitise_excel_value
)

from core.html_exporter import (
    export_management_html,
    escape_html
)


# ==========================================
# TEST FIXTURES
# ==========================================

ROOT = Path(__file__).resolve().parents[1]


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
def actual_data():

    return load_classified_dataset(
        "sample_financial_data.csv"
    )


@pytest.fixture(scope="module")
def budget_data():

    return load_classified_dataset(
        "sample_budget_data.csv"
    )


@pytest.fixture(scope="module")
def report(actual_data):

    return generate_management_report(
        df=actual_data,
        company="NovaPay Technologies",
        industry="General Corporate",
        currency="EUR"
    )


@pytest.fixture(scope="module")
def budget_report(actual_data, budget_data):

    return generate_management_report(
        df=actual_data,
        budget_df=budget_data,
        company="NovaPay Technologies",
        industry="General Corporate",
        currency="EUR"
    )


@pytest.fixture(scope="module")
def excel_bytes(report):

    return export_management_excel(report)


@pytest.fixture(scope="module")
def html_bytes(report):

    return export_management_html(report)


@pytest.fixture(scope="module")
def pdf_bytes(report):

    return export_management_pdf(report)


# ==========================================
# REPORT CONFIGURATION TESTS
# ==========================================

def test_report_types():

    assert len(REPORT_TYPES) == 3


def test_report_sections():

    assert len(REPORT_SECTIONS) == 12


@pytest.mark.parametrize(
    "report_type,expected_sections",
    [
        ("Executive Management Report", 7),
        ("Comprehensive Financial Report", 12),
        ("Board Performance Report", 10)
    ]
)
def test_report_presets(
    report_type,
    expected_sections
):

    configuration = validate_report_configuration(
        report_type=report_type,
        title="Financial Report"
    )

    assert len(
        configuration["Selected Sections"]
    ) == expected_sections


def test_invalid_report_type():

    with pytest.raises(ValueError):

        validate_report_configuration(
            report_type="Invalid Report",
            title="Financial Report"
        )


def test_empty_report_title():

    with pytest.raises(ValueError):

        validate_report_configuration(
            report_type=REPORT_TYPES[0],
            title=""
        )


def test_invalid_report_section():

    with pytest.raises(ValueError):

        validate_report_configuration(
            report_type=REPORT_TYPES[0],
            title="Financial Report",
            selected_sections=["Invalid Section"]
        )


def test_empty_section_selection():

    with pytest.raises(ValueError):

        validate_report_configuration(
            report_type=REPORT_TYPES[0],
            title="Financial Report",
            selected_sections=[]
        )


def test_mandatory_limitations():

    configuration = validate_report_configuration(
        report_type=REPORT_TYPES[0],
        title="Financial Report",
        selected_sections=["Executive Summary"]
    )

    assert (
        "Data Availability & Limitations"
        in configuration["Selected Sections"]
    )


def test_duplicate_sections_removed():

    configuration = validate_report_configuration(
        report_type=REPORT_TYPES[0],
        title="Financial Report",
        selected_sections=[
            "Executive Summary",
            "Executive Summary"
        ]
    )

    assert configuration[
        "Selected Sections"
    ].count("Executive Summary") == 1


# ==========================================
# FINANCIAL ACCURACY TESTS
# ==========================================

@pytest.mark.parametrize(
    "metric,expected",
    [
        ("Revenue", 525000),
        ("Gross Profit", 405000),
        ("EBITDA", 158000),
        ("EBIT", 149000),
        ("Net Profit", 107000),
        ("Gross Margin", 405000 / 525000 * 100),
        ("EBITDA Margin", 158000 / 525000 * 100),
        ("Net Profit Margin", 107000 / 525000 * 100)
    ]
)
def test_executive_financial_metrics(
    report,
    metric,
    expected
):

    metrics = report[
        "Sections"
    ]["Executive Summary"]["Metrics"]

    assert metrics[metric] == pytest.approx(
        expected,
        abs=0.01
    )


def test_report_company(report):

    assert (
        report["Company"]["Name"]
        == "NovaPay Technologies"
    )


def test_reporting_currency(report):

    assert (
        report["Company"]["Reporting Currency"]
        == "EUR"
    )


def test_reporting_period(report):

    period = report["Reporting Period"]

    assert period["First Period"] == "2026-01"

    assert period["Latest Period"] == "2026-03"

    assert period["Reporting Months"] == 3


def test_report_summary(report):

    summary = report["Report Summary"]

    assert summary["Total Sections"] == 12

    assert summary["Available Sections"] == 11

    assert summary["Unavailable Sections"] == 1

    assert summary["Financial Records"] == 30


def test_no_external_ai(report):

    assert (
        report["Report Summary"]["External AI Used"]
        is False
    )


def test_monthly_revenue(report):

    rows = report["Sections"][
        "Financial Performance"
    ]["Tables"][
        "Monthly Financial Performance"
    ]["Rows"]

    revenue = [
        row["Revenue"]
        for row in rows
    ]

    assert revenue == [
        155000,
        175000,
        195000
    ]


def test_monthly_net_profit(report):

    rows = report["Sections"][
        "Financial Performance"
    ]["Tables"][
        "Monthly Financial Performance"
    ]["Rows"]

    assert [
        row["Net Profit"]
        for row in rows
    ] == [
        28000,
        35000,
        44000
    ]


def test_monthly_reconciliation(report):

    rows = report["Sections"][
        "Financial Performance"
    ]["Tables"][
        "Monthly Financial Performance"
    ]["Rows"]

    executive = report["Sections"][
        "Executive Summary"
    ]["Metrics"]

    for metric in [
        "Revenue",
        "EBITDA",
        "Net Profit"
    ]:

        assert sum(
            row[metric]
            for row in rows
        ) == pytest.approx(
            executive[metric]
        )


# ==========================================
# BUDGET TESTS
# ==========================================

def test_missing_budget(report):

    section = report["Sections"][
        "Budget Performance"
    ]

    assert section["Available"] is False

    assert section["Narrative"]


def test_confirmed_budget(budget_report):

    section = budget_report["Sections"][
        "Budget Performance"
    ]

    assert section["Available"] is True

    assert section["Metrics"]

    assert section["Tables"]


def test_all_sections_available(budget_report):

    summary = budget_report["Report Summary"]

    assert summary["Available Sections"] == 12

    assert summary["Unavailable Sections"] == 0


# ==========================================
# FORECAST AND SCENARIO TESTS
# ==========================================

def test_default_forecast(report):

    section = report["Sections"][
        "Financial Forecast"
    ]

    assert section["Available"] is True

    rows = section["Tables"][
        "Monthly Financial Forecast"
    ]["Rows"]

    assert len(rows) == 6

    assert rows[0]["Period"] == "2026-04"

    assert rows[0]["Revenue"] == pytest.approx(
        204750
    )


def test_custom_forecast(actual_data):

    custom_report = generate_management_report(
        df=actual_data,
        company="NovaPay Technologies",
        industry="General Corporate",
        currency="EUR",
        forecast_horizon=3,
        forecast_method="Driver-Based",
        forecast_assumptions={
            "revenue_growth": 10,
            "gross_margin": 77,
            "opex_growth": 2,
            "tax_rate": 25
        }
    )

    rows = custom_report["Sections"][
        "Financial Forecast"
    ]["Tables"][
        "Monthly Financial Forecast"
    ]["Rows"]

    assert len(rows) == 3

    assert rows[0]["Revenue"] == pytest.approx(
        214500
    )


def test_scenario_availability(report):

    section = report["Sections"][
        "Scenario Analysis"
    ]

    assert section["Available"] is True

    rows = section["Tables"][
        "Scenario Comparison"
    ]["Rows"]

    assert {
        row["Scenario"]
        for row in rows
    } == {
        "Base Case",
        "Bull Case",
        "Bear Case"
    }


def test_risk_summary(report):

    metrics = report["Sections"][
        "Risk Assessment"
    ]["Metrics"]

    assert metrics["Total Alerts"] == 3

    assert metrics["Medium Alerts"] == 3

    assert metrics["High Alerts"] == 0


def test_management_actions(report):

    section = report["Sections"][
        "Management Recommendations"
    ]

    rows = section["Tables"][
        "Management Action Register"
    ]["Rows"]

    assert len(rows) > 0

    assert all(
        row["Supporting Evidence"]
        for row in rows
    )

    assert all(
        row["Recommended Action"]
        for row in rows
    )


# ==========================================
# SERIALISATION TESTS
# ==========================================

def test_json_serialisation(report):

    result = serialise_management_report(
        report
    )

    decoded = json.loads(result)

    assert decoded["Report ID"] == report[
        "Report ID"
    ]

    assert decoded["Sections"] == report[
        "Sections"
    ]


def test_section_summary(report):

    summary = get_report_section_summary(
        report
    )

    assert len(summary) == 12

    assert (
        summary["Status"] == "Available"
    ).sum() == 11


@pytest.mark.parametrize(
    "extension",
    ["pdf", "xlsx", "html", "json"]
)
def test_report_filename(extension):

    filename = create_report_filename(
        "NovaPay Technologies",
        extension
    )

    assert filename.endswith(
        "." + extension
    )

    assert "NovaPay_Technologies" in filename


def test_invalid_filename_extension():

    with pytest.raises(ValueError):

        create_report_filename(
            "NovaPay Technologies",
            "exe"
        )


# ==========================================
# PDF EXPORT TESTS
# ==========================================

def test_pdf_signature(pdf_bytes):

    assert pdf_bytes.startswith(b"%PDF")


def test_pdf_end_marker(pdf_bytes):

    assert pdf_bytes.rstrip().endswith(
        b"%%EOF"
    )


def test_pdf_size(pdf_bytes):

    assert len(pdf_bytes) > 10000


def test_pdf_without_charts(report):

    result = export_management_pdf(
        report,
        include_charts=False,
        include_contents=False
    )

    assert result.startswith(b"%PDF")


# ==========================================
# EXCEL EXPORT TESTS
# ==========================================

def test_excel_signature(excel_bytes):

    assert excel_bytes.startswith(b"PK")


def test_excel_workbook(excel_bytes):

    workbook = load_workbook(
        BytesIO(excel_bytes)
    )

    try:

        assert "Overview" in workbook.sheetnames

        assert (
            "Financial Statements"
            in workbook.sheetnames
        )

        assert "Forecast" in workbook.sheetnames

        assert "Scenarios" in workbook.sheetnames

        assert (
            "Management Actions"
            in workbook.sheetnames
        )

    finally:

        workbook.close()


def test_excel_financial_values(excel_bytes):

    workbook = load_workbook(
        BytesIO(excel_bytes)
    )

    try:

        sheet = workbook["Overview"]

        metrics = {
            row[0].value: row[1].value
            for row in sheet.iter_rows(
                min_col=1,
                max_col=2
            )
            if row[0].value is not None
        }

        assert metrics["Revenue"] == 525000

        assert metrics["EBITDA"] == 158000

        assert metrics["Net Profit"] == 107000

        assert metrics[
            "EBITDA Margin"
        ] == pytest.approx(
            158000 / 525000
        )

    finally:

        workbook.close()


def test_excel_native_charts(excel_bytes):

    workbook = load_workbook(
        BytesIO(excel_bytes)
    )

    try:

        assert len(
            workbook["Performance"]._charts
        ) >= 1

        assert len(
            workbook["Forecast"]._charts
        ) >= 1

    finally:

        workbook.close()


def test_excel_data_filters(excel_bytes):

    workbook = load_workbook(
        BytesIO(excel_bytes)
    )

    try:

        data_sheets = [
            sheet
            for sheet in workbook
            if sheet.title.startswith("Data - ")
        ]

        assert data_sheets

        assert all(
            sheet.auto_filter.ref
            for sheet in data_sheets
        )

        assert all(
            sheet.freeze_panes == "B2"
            for sheet in data_sheets
        )

    finally:

        workbook.close()


def test_excel_without_optional_features(report):

    result = export_management_excel(
        report,
        include_charts=False,
        include_data_sheets=False
    )

    workbook = load_workbook(
        BytesIO(result)
    )

    try:

        assert len(workbook.sheetnames) == 13

        assert not any(
            sheet._charts
            for sheet in workbook
        )

    finally:

        workbook.close()


# ==========================================
# EXCEL SECURITY TESTS
# ==========================================

@pytest.mark.parametrize(
    "payload",
    [
        "=1+1",
        "+1+1",
        "-1+1",
        "@SUM(A1:A5)",
        "  =1+1",
        "\t=1+1"
    ]
)
def test_excel_formula_injection(payload):

    result = sanitise_excel_value(
        payload
    )

    assert result.startswith("'")


def test_negative_numbers_preserved():

    assert sanitise_excel_value(
        -15000
    ) == -15000


def test_excel_illegal_characters():

    assert sanitise_excel_value(
        "Finance\x00Report"
    ) == "FinanceReport"


def test_excel_malicious_company(report):

    modified = deepcopy(report)

    modified["Company"]["Name"] = "=1+1"

    result = export_management_excel(
        modified,
        include_charts=False,
        include_data_sheets=False
    )

    workbook = load_workbook(
        BytesIO(result)
    )

    try:

        for sheet in workbook:

            for row in sheet.iter_rows():

                for cell in row:

                    assert cell.data_type != "f"

    finally:

        workbook.close()


# ==========================================
# HTML EXPORT TESTS
# ==========================================

def test_html_signature(html_bytes):

    assert html_bytes.startswith(
        b"<!DOCTYPE html>"
    )


def test_html_company(html_bytes):

    assert b"NovaPay Technologies" in html_bytes


@pytest.mark.parametrize(
    "value",
    [
        b"525,000",
        b"158,000",
        b"107,000"
    ]
)
def test_html_financial_values(
    html_bytes,
    value
):

    assert value in html_bytes


def test_html_charts(html_bytes):

    assert b"Plotly.newPlot" in html_bytes

    assert (
        b'id="historical-performance"'
        in html_bytes
    )

    assert (
        b'id="financial-forecast"'
        in html_bytes
    )


def test_html_navigation(html_bytes):

    assert (
        b'href="#executive-summary"'
        in html_bytes
    )

    assert (
        b'href="#financial-statements"'
        in html_bytes
    )


def test_html_security_policy(html_bytes):

    assert (
        b"Content-Security-Policy"
        in html_bytes
    )

    assert (
        b"connect-src 'none'"
        in html_bytes
    )


def test_html_without_charts(report):

    result = export_management_html(
        report,
        include_charts=False
    )

    assert b"Plotly.newPlot" not in result

    assert b"NovaPay Technologies" in result


def test_html_escape():

    payload = "<script>alert(1)</script>"

    result = escape_html(payload)

    assert "<script>" not in result

    assert "&lt;script&gt;" in result


def test_html_malicious_company(report):

    modified = deepcopy(report)

    modified["Company"]["Name"] = (
        "<script>alert('unsafe')</script>"
    )

    result = export_management_html(
        modified,
        include_charts=False
    ).decode("utf-8")

    assert (
        "<script>alert('unsafe')</script>"
        not in result
    )

    assert "&lt;script&gt;" in result


def test_html_malicious_chart_label(report):

    modified = deepcopy(report)

    rows = modified["Sections"][
        "Revenue Intelligence"
    ]["Tables"][
        "Revenue Account Composition"
    ]["Rows"]

    rows[0]["Account"] = (
        "</script><script>alert(123)</script>"
    )

    result = export_management_html(
        modified,
        include_charts=True
    ).decode("utf-8")

    assert (
        "</script><script>alert(123)</script>"
        not in result
    )


# ==========================================
# CROSS-FORMAT AND INPUT VALIDATION
# ==========================================

def test_exporters_do_not_modify_report(report):

    original = deepcopy(report)

    export_management_pdf(
        report,
        include_charts=False
    )

    export_management_excel(
        report,
        include_charts=False
    )

    export_management_html(
        report,
        include_charts=False
    )

    assert report == original


@pytest.mark.parametrize(
    "exporter",
    [
        export_management_pdf,
        export_management_excel,
        export_management_html
    ]
)
def test_invalid_export_input(exporter):

    with pytest.raises(ValueError):

        exporter(None)


def test_empty_financial_dataset():

    with pytest.raises(ValueError):

        generate_management_report(
            df=pd.DataFrame(),
            company="Test Company",
            industry="General Corporate",
            currency="EUR"
        )


def test_invalid_reporting_frequency(actual_data):

    with pytest.raises(ValueError):

        generate_management_report(
            df=actual_data,
            company="Test Company",
            industry="General Corporate",
            currency="EUR",
            frequency="Weekly"
        )
