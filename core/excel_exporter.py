
import io
import json
import math
import re

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
    Border,
    Side
)
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import CellIsRule


# ==========================================
# BRAND CONFIGURATION
# ==========================================

PRIMARY = "0F766E"
DARK = "0F172A"
TEXT = "334155"
MUTED = "64748B"
LIGHT = "F1F5F9"
WHITE = "FFFFFF"
BORDER = "CBD5E1"

GREEN = "DCFCE7"
RED = "FEE2E2"
AMBER = "FEF3C7"

NUMBER_FORMAT = '#,##0.00;[Red](#,##0.00);"-"'
INTEGER_FORMAT = '#,##0;[Red](#,##0);"-"'
PERCENT_FORMAT = '0.00%;[Red](0.00%);"-"'

MAX_CELL_LENGTH = 32767

SECTION_SHEET_NAMES = {
    "Executive Summary": "Executive Summary",
    "Financial Performance": "Performance",
    "Financial Statements": "Financial Statements",
    "Revenue Intelligence": "Revenue Analysis",
    "Operating Cost Intelligence": "Cost Analysis",
    "Budget Performance": "Budget Performance",
    "Financial Forecast": "Forecast",
    "Scenario Analysis": "Scenarios",
    "Risk Assessment": "Risk Register",
    "Financial Controls": "Controls",
    "Management Recommendations": "Management Actions",
    "Data Availability & Limitations": "Limitations"
}


# ==========================================
# EXPORT SECURITY
# ==========================================

def sanitise_excel_value(value):

    if value is None:

        return None

    if isinstance(value, bool):

        return value

    if isinstance(value, (int, float)):

        if not math.isfinite(value):

            return None

        return value

    if isinstance(value, (dict, list, tuple)):

        value = json.dumps(
            value,
            ensure_ascii=False
        )

    text = str(value)

    text = re.sub(
        r"[\x00-\x08\x0B\x0C\x0E-\x1F]",
        "",
        text
    )

    # Prevent spreadsheet formula injection
    # from user-controlled text.

    if text.lstrip().startswith(
        ("=", "+", "-", "@")
    ):

        text = "'" + text

    if len(text) > MAX_CELL_LENGTH:

        text = (
            text[:MAX_CELL_LENGTH - 12]
            + " [truncated]"
        )

    return text


def safe_sheet_name(workbook, name):

    name = re.sub(
        r"[\[\]:*?/\\]",
        "_",
        str(name)
    ).strip("' ")

    name = name[:31] or "Financial Data"

    candidate = name

    counter = 2

    existing = {
        sheet.lower()
        for sheet in workbook.sheetnames
    }

    while candidate.lower() in existing:

        suffix = f"_{counter}"

        candidate = (
            name[:31 - len(suffix)]
            + suffix
        )

        counter += 1

    return candidate


# ==========================================
# CELL FORMATTING
# ==========================================

def is_percentage_label(label):

    label = str(label).lower().strip()

    if (
        "percentage point" in label
        or label.endswith(" pp")
    ):

        return False

    return any(
        term in label
        for term in [
            "%",
            "margin",
            "percentage change",
            "revenue growth",
            "opex_growth",
            "revenue_growth",
            "gross_margin",
            "tax_rate",
            "match rate",
            "budget utilisation",
            "classification rate"
        ]
    )


def is_count_label(label):

    label = str(label).lower()

    return any(
        term in label
        for term in [
            "records",
            "months",
            "accounts",
            "alerts",
            "controls",
            "actions",
            "sections",
            "observations",
            "count"
        ]
    )


def write_financial_cell(
    worksheet,
    row,
    column,
    value,
    label="",
    percentage=False
):

    safe_value = sanitise_excel_value(value)

    cell = worksheet.cell(
        row=row,
        column=column,
        value=safe_value
    )

    cell.font = Font(
        name="Calibri",
        size=11,
        color=TEXT
    )

    cell.alignment = Alignment(
        vertical="top",
        wrap_text=True
    )

    if (
        isinstance(safe_value, (int, float))
        and not isinstance(safe_value, bool)
    ):

        if percentage or is_percentage_label(label):

            # Engine percentages are expressed
            # as percentage points, e.g. 25.81.
            # Excel requires 0.2581 for 25.81%.

            cell.value = safe_value / 100

            cell.number_format = PERCENT_FORMAT

        elif is_count_label(label):

            cell.number_format = INTEGER_FORMAT

        else:

            cell.number_format = NUMBER_FORMAT

        cell.alignment = Alignment(
            horizontal="right",
            vertical="top"
        )

    elif isinstance(safe_value, str):

        status = safe_value.upper().strip()

        if status in [
            "PASS",
            "FAVOURABLE",
            "AVAILABLE",
            "LOW"
        ]:

            cell.fill = PatternFill(
                "solid",
                fgColor=GREEN
            )

        elif status in [
            "FAIL",
            "FAILED",
            "HIGH",
            "CRITICAL",
            "UNFAVOURABLE"
        ]:

            cell.fill = PatternFill(
                "solid",
                fgColor=RED
            )

        elif status in [
            "MEDIUM",
            "REVIEW",
            "REVIEW REQUIRED",
            "UNAVAILABLE"
        ]:

            cell.fill = PatternFill(
                "solid",
                fgColor=AMBER
            )

    return cell


# ==========================================
# WORKSHEET DESIGN
# ==========================================

def configure_worksheet(worksheet):

    worksheet.sheet_view.showGridLines = False

    worksheet.sheet_properties.pageSetUpPr.fitToPage = True

    worksheet.page_setup.orientation = "landscape"

    worksheet.page_setup.paperSize = (
        worksheet.PAPERSIZE_A4
    )

    worksheet.page_setup.fitToWidth = 1

    worksheet.page_setup.fitToHeight = 0

    worksheet.oddFooter.center.text = (
        "Confidential - Management Use Only"
    )

    worksheet.oddFooter.right.text = (
        "Page &P of &N"
    )

    worksheet.sheet_properties.tabColor = PRIMARY


def write_title(
    worksheet,
    row,
    title,
    columns=6
):

    worksheet.merge_cells(
        start_row=row,
        start_column=1,
        end_row=row,
        end_column=max(columns, 2)
    )

    cell = worksheet.cell(
        row=row,
        column=1,
        value=sanitise_excel_value(title)
    )

    cell.font = Font(
        name="Calibri",
        size=20,
        bold=True,
        color=WHITE
    )

    cell.fill = PatternFill(
        "solid",
        fgColor=DARK
    )

    cell.alignment = Alignment(
        vertical="center",
        wrap_text=True
    )

    worksheet.row_dimensions[row].height = 42

    return row + 2


def write_section_heading(
    worksheet,
    row,
    title,
    columns=6
):

    worksheet.merge_cells(
        start_row=row,
        start_column=1,
        end_row=row,
        end_column=max(columns, 2)
    )

    cell = worksheet.cell(
        row=row,
        column=1,
        value=sanitise_excel_value(title)
    )

    cell.font = Font(
        name="Calibri",
        size=13,
        bold=True,
        color=WHITE
    )

    cell.fill = PatternFill(
        "solid",
        fgColor=PRIMARY
    )

    cell.alignment = Alignment(
        vertical="center",
        wrap_text=True
    )

    worksheet.row_dimensions[row].height = 26

    return row + 1


def write_paragraph(
    worksheet,
    row,
    text,
    columns=6
):

    worksheet.merge_cells(
        start_row=row,
        start_column=1,
        end_row=row,
        end_column=max(columns, 2)
    )

    cell = worksheet.cell(
        row=row,
        column=1,
        value=sanitise_excel_value(text)
    )

    cell.font = Font(
        name="Calibri",
        size=11,
        color=TEXT
    )

    cell.alignment = Alignment(
        wrap_text=True,
        vertical="top"
    )

    estimated_lines = max(
        1,
        math.ceil(
            len(str(text)) / 100
        )
    )

    worksheet.row_dimensions[row].height = min(
        400,
        estimated_lines * 17 + 8
    )

    return row + 1


def style_table_header(cell):

    cell.font = Font(
        name="Calibri",
        size=11,
        bold=True,
        color=WHITE
    )

    cell.fill = PatternFill(
        "solid",
        fgColor=PRIMARY
    )

    cell.alignment = Alignment(
        vertical="center",
        wrap_text=True
    )


# ==========================================
# FINANCIAL TABLE WRITER
# ==========================================

def write_report_table(
    worksheet,
    start_row,
    table,
    table_name=""
):

    columns = table.get(
        "Columns",
        []
    )

    records = table.get(
        "Rows",
        []
    )

    if not columns or not records:

        worksheet.cell(
            row=start_row,
            column=1,
            value="No records available."
        )

        return start_row + 2, None

    for column_index, name in enumerate(
        columns,
        start=1
    ):

        cell = worksheet.cell(
            row=start_row,
            column=column_index,
            value=sanitise_excel_value(name)
        )

        style_table_header(cell)

    worksheet.row_dimensions[
        start_row
    ].height = 32

    for row_index, record in enumerate(
        records,
        start=start_row + 1
    ):

        longest_text = 0

        for column_index, column in enumerate(
            columns,
            start=1
        ):

            value = record.get(column)

            label = column

            if column == "Value":

                label = record.get(
                    "Financial Indicator",
                    column
                )

            percentage = table_name.endswith(
                "(%)"
            )

            # Risk alert values may use mixed
            # units, depending on each record.

            if column in [
                "Observed Value",
                "Reference Value",
                "Deviation"
            ]:

                unit = str(
                    record.get("Unit", "")
                ).strip().lower()

                percentage = unit in [
                    "%",
                    "percent",
                    "percentage"
                ]

            cell = write_financial_cell(
                worksheet=worksheet,
                row=row_index,
                column=column_index,
                value=value,
                label=label,
                percentage=percentage
            )

            if (
                row_index % 2 == 0
                and cell.fill.patternType is None
            ):

                cell.fill = PatternFill(
                    "solid",
                    fgColor=LIGHT
                )

            cell.border = Border(
                bottom=Side(
                    style="hair",
                    color=BORDER
                )
            )

            if isinstance(value, str):

                longest_text = max(
                    longest_text,
                    len(value)
                )

        worksheet.row_dimensions[
            row_index
        ].height = min(
            400,
            max(
                20,
                math.ceil(
                    longest_text / 35
                ) * 15
            )
        )

    end_row = start_row + len(records)

    table_location = {
        "Header Row": start_row,
        "First Data Row": start_row + 1,
        "Last Data Row": end_row,
        "Columns": columns
    }

    return end_row + 3, table_location


def write_metrics(
    worksheet,
    row,
    metrics
):

    table = {
        "Columns": [
            "Financial Indicator",
            "Value"
        ],
        "Rows": [
            {
                "Financial Indicator": key,
                "Value": value
            }
            for key, value in metrics.items()
        ]
    }

    row = write_section_heading(
        worksheet,
        row,
        "Key Financial Indicators"
    )

    row, _ = write_report_table(
        worksheet,
        row,
        table
    )

    return row


# ==========================================
# COLUMN WIDTH MANAGEMENT
# ==========================================

def adjust_column_widths(worksheet):

    for column in worksheet.columns:

        index = column[0].column

        if not isinstance(index, int):

            continue

        letter = get_column_letter(index)

        maximum = 0

        for cell in column:

            if cell.value is None:

                continue

            if cell.coordinate in worksheet.merged_cells:

                continue

            maximum = max(
                maximum,
                len(str(cell.value))
            )

        width = min(
            55,
            max(18, maximum + 3)
        )

        worksheet.column_dimensions[
            letter
        ].width = width


# ==========================================
# NATIVE EXCEL CHARTS
# ==========================================

def add_financial_chart(
    worksheet,
    location,
    category_column,
    metrics,
    title,
    currency,
    chart_type="bar",
    anchor="H4"
):

    if not location:

        return

    columns = location["Columns"]

    if category_column not in columns:

        return

    selected = [
        metric
        for metric in metrics
        if metric in columns
    ]

    if not selected:

        return

    if chart_type == "line":

        chart = LineChart()

    else:

        chart = BarChart()

        chart.type = "col"

        chart.grouping = "clustered"

        chart.overlap = 0

    chart.title = title

    chart.y_axis.title = currency

    chart.x_axis.title = category_column

    chart.style = 10

    chart.width = 25

    chart.height = 12

    header_row = location[
        "Header Row"
    ]

    last_row = location[
        "Last Data Row"
    ]

    category_index = (
        columns.index(category_column) + 1
    )

    categories = Reference(
        worksheet,
        min_col=category_index,
        min_row=header_row + 1,
        max_row=last_row
    )

    for metric in selected:

        metric_index = (
            columns.index(metric) + 1
        )

        data = Reference(
            worksheet,
            min_col=metric_index,
            min_row=header_row,
            max_row=last_row
        )

        chart.add_data(
            data,
            titles_from_data=True
        )

    chart.set_categories(categories)

    worksheet.add_chart(
        chart,
        anchor
    )


def add_section_charts(
    worksheet,
    section_name,
    locations,
    currency
):

    anchor = (
        f"{get_column_letter(worksheet.max_column + 2)}4"
    )

    if section_name == "Financial Performance":

        add_financial_chart(
            worksheet,
            locations.get(
                "Monthly Financial Performance"
            ),
            "Period",
            ["Revenue", "EBITDA", "Net Profit"],
            "Historical Financial Performance",
            currency,
            anchor=anchor
        )

    elif section_name == "Financial Forecast":

        add_financial_chart(
            worksheet,
            locations.get(
                "Monthly Financial Forecast"
            ),
            "Period",
            ["Revenue", "EBITDA", "Net Profit"],
            "Conditional Financial Forecast",
            currency,
            chart_type="line",
            anchor=anchor
        )

    elif section_name == "Scenario Analysis":

        add_financial_chart(
            worksheet,
            locations.get(
                "Scenario Comparison"
            ),
            "Scenario",
            ["Net Profit"],
            "Scenario Net Profit Comparison",
            currency,
            anchor=anchor
        )

    elif section_name == "Revenue Intelligence":

        add_financial_chart(
            worksheet,
            locations.get(
                "Revenue Account Composition"
            ),
            "Account",
            ["Revenue"],
            "Revenue Account Composition",
            currency,
            anchor=anchor
        )

    elif section_name == "Operating Cost Intelligence":

        add_financial_chart(
            worksheet,
            locations.get(
                "Operating Expense Composition"
            ),
            "Account",
            ["Cost"],
            "Operating Expense Composition",
            currency,
            anchor=anchor
        )


# ==========================================
# EXECUTIVE OVERVIEW
# ==========================================

def build_overview_sheet(
    workbook,
    report
):

    worksheet = workbook.active

    worksheet.title = "Overview"

    configure_worksheet(worksheet)

    row = write_title(
        worksheet,
        1,
        "TAMFINANCE | MANAGEMENT REPORT"
    )

    company = report["Company"]

    period = report["Reporting Period"]

    metadata = {
        "Report ID": report["Report ID"],
        "Report Title": report["Title"],
        "Company": company["Name"],
        "Industry": company["Industry"],
        "Reporting Currency": company["Reporting Currency"],
        "Report Type": report["Report Type"],
        "First Reporting Period": period["First Period"],
        "Latest Reporting Period": period["Latest Period"],
        "Generated At": report["Generated At"],
        "Confidentiality": report["Confidentiality"]
    }

    for label, value in metadata.items():

        write_financial_cell(
            worksheet,
            row,
            1,
            label
        ).font = Font(
            bold=True,
            color=DARK
        )

        write_financial_cell(
            worksheet,
            row,
            2,
            value
        )

        row += 1

    row += 2

    executive = report["Sections"].get(
        "Executive Summary",
        {}
    )

    metrics = executive.get(
        "Metrics",
        {}
    )

    if metrics:

        row = write_metrics(
            worksheet,
            row,
            metrics
        )

    row = write_section_heading(
        worksheet,
        row,
        "Report Contents"
    )

    for section_name, section in report[
        "Sections"
    ].items():

        write_financial_cell(
            worksheet,
            row,
            1,
            section_name
        )

        write_financial_cell(
            worksheet,
            row,
            2,
            (
                "Available"
                if section["Available"]
                else "Unavailable"
            )
        )

        row += 1

    row += 2

    row = write_paragraph(
        worksheet,
        row,
        report["Disclaimer"]
    )

    adjust_column_widths(worksheet)

    worksheet.column_dimensions["A"].width = 38

    worksheet.column_dimensions["B"].width = 55

    worksheet.freeze_panes = "B4"

    return worksheet


# ==========================================
# REPORT SECTION WORKSHEET
# ==========================================

def build_section_sheet(
    workbook,
    name,
    section,
    currency,
    include_charts=True
):

    sheet_name = safe_sheet_name(
        workbook,
        SECTION_SHEET_NAMES.get(
            name,
            name
        )
    )

    worksheet = workbook.create_sheet(
        sheet_name
    )

    configure_worksheet(worksheet)

    row = write_title(
        worksheet,
        1,
        name
    )

    row = write_paragraph(
        worksheet,
        row,
        f"Source: {section['Source']}"
    )

    row = write_paragraph(
        worksheet,
        row,
        f"Reporting currency: {currency}"
    )

    row += 1

    if not section["Available"]:

        row = write_paragraph(
            worksheet,
            row,
            "Financial information unavailable."
        )

    for narrative in section.get(
        "Narrative",
        []
    ):

        row = write_paragraph(
            worksheet,
            row,
            narrative
        )

    row += 1

    metrics = section.get(
        "Metrics",
        {}
    )

    if metrics:

        row = write_metrics(
            worksheet,
            row,
            metrics
        )

    locations = {}

    for table_name, table in section.get(
        "Tables",
        {}
    ).items():

        row = write_section_heading(
            worksheet,
            row,
            table_name,
            columns=max(
                6,
                len(
                    table.get("Columns", [])
                )
            )
        )

        row, location = write_report_table(
            worksheet,
            row,
            table,
            table_name=table_name
        )

        locations[table_name] = location

    limitations = section.get(
        "Limitations",
        []
    )

    if limitations:

        row = write_section_heading(
            worksheet,
            row,
            "Interpretation & Limitations"
        )

        for limitation in limitations:

            row = write_paragraph(
                worksheet,
                row,
                limitation
            )

    adjust_column_widths(worksheet)

    valid_locations = [
        location
        for location in locations.values()
        if location is not None
    ]

    if valid_locations:

        first_table = valid_locations[0]

        worksheet.freeze_panes = (
            f"B{first_table['First Data Row']}"
        )

    else:

        worksheet.freeze_panes = "B4"

    if include_charts:

        add_section_charts(
            worksheet,
            name,
            locations,
            currency
        )

    return worksheet


# ==========================================
# STANDALONE FINANCIAL DATA SHEETS
# ==========================================

def build_data_sheet(
    workbook,
    sheet_name,
    table_name,
    table
):

    if not table.get("Rows"):

        return None

    worksheet = workbook.create_sheet(
        safe_sheet_name(
            workbook,
            sheet_name
        )
    )

    configure_worksheet(worksheet)

    _, location = write_report_table(
        worksheet,
        1,
        table,
        table_name=table_name
    )

    if location:

        last_column = get_column_letter(
            len(location["Columns"])
        )

        worksheet.auto_filter.ref = (
            f"A1:{last_column}"
            f"{location['Last Data Row']}"
        )

        worksheet.freeze_panes = "B2"

    adjust_column_widths(worksheet)

    return worksheet


# ==========================================
# MAIN EXCEL EXPORTER
# ==========================================

def export_management_excel(
    report,
    include_charts=True,
    include_data_sheets=True
):

    if not isinstance(report, dict):

        raise ValueError(
            "A valid management report is required."
        )

    if not report.get("Sections"):

        raise ValueError(
            "The management report has no sections."
        )

    workbook = Workbook()

    workbook.properties.creator = (
        "TamFinance Intelligence"
    )

    workbook.properties.title = str(
        report["Title"]
    )

    workbook.properties.subject = (
        "Financial Management Report"
    )

    workbook.properties.description = (
        "Deterministic financial analysis "
        "and management decision support."
    )

    currency = report[
        "Company"
    ]["Reporting Currency"]

    build_overview_sheet(
        workbook,
        report
    )

    for name, section in report[
        "Sections"
    ].items():

        build_section_sheet(
            workbook=workbook,
            name=name,
            section=section,
            currency=currency,
            include_charts=include_charts
        )

    if include_data_sheets:

        for name, section in report[
            "Sections"
        ].items():

            for table_name, table in section.get(
                "Tables",
                {}
            ).items():

                build_data_sheet(
                    workbook,
                    f"Data - {table_name}",
                    table_name,
                    table
                )

    buffer = io.BytesIO()

    workbook.save(buffer)

    workbook.close()

    result = buffer.getvalue()

    buffer.close()

    if not result.startswith(b"PK"):

        raise RuntimeError(
            "Excel workbook generation failed."
        )

    return result
