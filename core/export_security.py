
import re
import math

import pandas as pd

from openpyxl.cell.cell import MergedCell


DANGEROUS_PREFIXES = (
    "=",
    "+",
    "-",
    "@"
)

ILLEGAL_XML_CHARACTERS = re.compile(
    r"[\x00-\x08\x0B\x0C\x0E-\x1F\uD800-\uDFFF\uFFFE\uFFFF]"
)


# ==========================================
# SAFE TEXT HANDLING
# ==========================================

def sanitise_export_text(value):

    if not isinstance(value, str):
        return value

    return ILLEGAL_XML_CHARACTERS.sub(
        "",
        value
    )


def protect_spreadsheet_value(value):

    if not isinstance(value, str):
        return value

    text = sanitise_export_text(value)

    normalised = text.lstrip(
        " \t\r\n\ufeff\u200b"
    )

    if normalised.startswith(
        DANGEROUS_PREFIXES
    ):

        return "'" + text

    return text


# ==========================================
# DATAFRAME PROTECTION
# ==========================================

def protect_dataframe(
    dataframe,
    protect_index=True
):

    if not isinstance(dataframe, pd.DataFrame):

        raise TypeError(
            "A pandas DataFrame is required."
        )

    result = dataframe.copy(deep=True)

    for position in range(
        len(result.columns)
    ):

        series = result.iloc[:, position]

        protected = series.map(
            protect_spreadsheet_value
        )

        result.isetitem(
            position,
            protected
        )

    result.columns = [
        protect_spreadsheet_value(column)
        for column in result.columns
    ]

    if protect_index:

        if isinstance(
            result.index,
            pd.MultiIndex
        ):

            result.index = pd.MultiIndex.from_tuples(
                [
                    tuple(
                        protect_spreadsheet_value(value)
                        for value in item
                    )
                    for item in result.index
                ],
                names=[
                    protect_spreadsheet_value(name)
                    for name in result.index.names
                ]
            )

        else:

            result.index = pd.Index(
                [
                    protect_spreadsheet_value(value)
                    for value in result.index
                ],
                name=protect_spreadsheet_value(
                    result.index.name
                )
            )

    return result


# ==========================================
# SECURE CSV EXPORT
# ==========================================

def secure_csv_export(
    dataframe,
    index=False,
    **kwargs
):

    protected = protect_dataframe(
        dataframe,
        protect_index=index
    )

    return protected.to_csv(
        index=index,
        **kwargs
    )


# ==========================================
# SECURE EXCEL CELL
# ==========================================

def write_safe_excel_cell(
    cell,
    value
):

    if isinstance(cell, MergedCell):
        return cell

    if isinstance(value, str):

        value = sanitise_export_text(value)

        if len(value) > 32767:

            value = (
                value[:32755]
                + " [truncated]"
            )

        cell.value = value

        # Explicitly store text, not formulas.
        cell.data_type = "s"

    elif (
        isinstance(value, float)
        and not math.isfinite(value)
    ):

        cell.value = None

    else:

        cell.value = value

    return cell


# ==========================================
# WORKBOOK SECURITY VALIDATION
# ==========================================

def inspect_workbook_security(workbook):

    findings = []

    for worksheet in workbook.worksheets:

        for row in worksheet.iter_rows():

            for cell in row:

                if isinstance(cell, MergedCell):
                    continue

                if cell.data_type == "f":

                    findings.append({
                        "Worksheet": worksheet.title,
                        "Cell": cell.coordinate,
                        "Issue": "Formula detected"
                    })

                if cell.hyperlink is not None:

                    findings.append({
                        "Worksheet": worksheet.title,
                        "Cell": cell.coordinate,
                        "Issue": "Hyperlink detected"
                    })

    return {
        "Safe": len(findings) == 0,
        "Findings": findings,
        "Total Findings": len(findings)
    }
