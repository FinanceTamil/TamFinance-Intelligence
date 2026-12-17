
import io
import json
import math
import textwrap

from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")

from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.ticker import StrMethodFormatter

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import (
    ParagraphStyle,
    getSampleStyleSheet
)

from reportlab.lib.units import mm

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    LongTable,
    TableStyle,
    PageBreak,
    Image,
    KeepTogether
)


# ==========================================
# BRAND CONFIGURATION
# ==========================================

BRAND = {
    "primary": "#0F766E",
    "dark": "#0F172A",
    "text": "#334155",
    "muted": "#64748B",
    "light": "#F1F5F9",
    "border": "#CBD5E1",
    "white": "#FFFFFF",
    "red": "#B91C1C",
    "amber": "#B45309",
    "blue": "#2563EB"
}

PAGE_SIZE = landscape(A4)

PAGE_WIDTH, PAGE_HEIGHT = PAGE_SIZE

LEFT_MARGIN = 17 * mm
RIGHT_MARGIN = 17 * mm
TOP_MARGIN = 22 * mm
BOTTOM_MARGIN = 19 * mm

CONTENT_WIDTH = (
    PAGE_WIDTH
    - LEFT_MARGIN
    - RIGHT_MARGIN
)

MAX_COLUMNS_PER_TABLE = 7

MAX_CELL_CHARACTERS = 1500


# ==========================================
# TEXT AND VALUE FORMATTING
# ==========================================

def safe_text(value):

    if value is None:

        return "N/A"

    text = str(value)

    text = "".join(
        character
        for character in text
        if character in "\n\t"
        or ord(character) >= 32
    )

    return text


def safe_markup(value):

    return escape(
        safe_text(value)
    ).replace(
        "\n",
        "<br/>"
    )


def format_report_value(
    value,
    label="",
    currency="EUR"
):

    if value is None:

        return "N/A"

    if isinstance(value, bool):

        return "Yes" if value else "No"

    if isinstance(value, (dict, list, tuple)):

        return json.dumps(
            value,
            ensure_ascii=False
        )

    if isinstance(value, (int, float)):

        if not math.isfinite(value):

            return "N/A"

        label = str(label).lower()

        if (
            "percentage point" in label
            or label.endswith(" pp")
        ):

            return f"{value:,.2f} pp"

        if (
            "%" in label
            or "margin" in label
            or "growth" in label
            or "tax_rate" in label
            or "percentage" in label
            or "match rate" in label
        ):

            return f"{value:,.2f}%"

        if isinstance(value, int):

            return f"{value:,}"

        return f"{value:,.2f}"

    return safe_text(value)


def format_currency_value(
    value,
    currency
):

    if value is None:

        return "N/A"

    try:

        value = float(value)

        if not math.isfinite(value):

            return "N/A"

        return (
            f"{currency} "
            f"{value:,.2f}"
        )

    except (ValueError, TypeError):

        return safe_text(value)


# ==========================================
# PDF STYLES
# ==========================================

def create_pdf_styles():

    styles = getSampleStyleSheet()

    definitions = {
        "TFBrand": {
            "fontName": "Helvetica-Bold",
            "fontSize": 12,
            "leading": 16,
            "textColor": colors.HexColor(
                BRAND["primary"]
            )
        },

        "TFTitle": {
            "fontName": "Helvetica-Bold",
            "fontSize": 28,
            "leading": 34,
            "spaceAfter": 15,
            "textColor": colors.HexColor(
                BRAND["dark"]
            )
        },

        "TFSubtitle": {
            "fontName": "Helvetica",
            "fontSize": 16,
            "leading": 22,
            "spaceAfter": 10,
            "textColor": colors.HexColor(
                BRAND["muted"]
            )
        },

        "TFHeading": {
            "fontName": "Helvetica-Bold",
            "fontSize": 20,
            "leading": 25,
            "spaceAfter": 12,
            "textColor": colors.HexColor(
                BRAND["dark"]
            ),
            "keepWithNext": True
        },

        "TFSubheading": {
            "fontName": "Helvetica-Bold",
            "fontSize": 12,
            "leading": 16,
            "spaceBefore": 12,
            "spaceAfter": 7,
            "textColor": colors.HexColor(
                BRAND["primary"]
            ),
            "keepWithNext": True
        },

        "TFBody": {
            "fontName": "Helvetica",
            "fontSize": 10,
            "leading": 15,
            "spaceAfter": 8,
            "textColor": colors.HexColor(
                BRAND["text"]
            )
        },

        "TFSmall": {
            "fontName": "Helvetica",
            "fontSize": 8,
            "leading": 11,
            "spaceAfter": 5,
            "textColor": colors.HexColor(
                BRAND["muted"]
            )
        },

        "TFTableHeader": {
            "fontName": "Helvetica-Bold",
            "fontSize": 8,
            "leading": 11,
            "textColor": colors.white,
            "splitLongWords": True
        },

        "TFTableCell": {
            "fontName": "Helvetica",
            "fontSize": 8,
            "leading": 11,
            "textColor": colors.HexColor(
                BRAND["text"]
            ),
            "splitLongWords": True
        },

        "TFTableNumber": {
            "fontName": "Helvetica",
            "fontSize": 8,
            "leading": 11,
            "alignment": TA_RIGHT,
            "textColor": colors.HexColor(
                BRAND["text"]
            )
        },

        "TFMetricLabel": {
            "fontName": "Helvetica",
            "fontSize": 9,
            "leading": 12,
            "textColor": colors.HexColor(
                BRAND["muted"]
            )
        },

        "TFMetricValue": {
            "fontName": "Helvetica-Bold",
            "fontSize": 18,
            "leading": 23,
            "textColor": colors.HexColor(
                BRAND["primary"]
            )
        }
    }

    for name, settings in definitions.items():

        styles.add(
            ParagraphStyle(
                name=name,
                **settings
            )
        )

    return styles


# ==========================================
# PAGE HEADER AND FOOTER
# ==========================================

def draw_page_frame(
    canvas,
    document,
    report
):

    canvas.saveState()

    company = safe_text(
        report["Company"]["Name"]
    )[:65]

    canvas.setStrokeColor(
        colors.HexColor(
            BRAND["primary"]
        )
    )

    canvas.setLineWidth(1.2)

    canvas.line(
        LEFT_MARGIN,
        PAGE_HEIGHT - 15 * mm,
        PAGE_WIDTH - RIGHT_MARGIN,
        PAGE_HEIGHT - 15 * mm
    )

    canvas.setFont(
        "Helvetica-Bold",
        10
    )

    canvas.setFillColor(
        colors.HexColor(
            BRAND["primary"]
        )
    )

    canvas.drawString(
        LEFT_MARGIN,
        PAGE_HEIGHT - 11 * mm,
        "TF | TAMFINANCE INTELLIGENCE"
    )

    canvas.setFont(
        "Helvetica",
        8
    )

    canvas.setFillColor(
        colors.HexColor(
            BRAND["muted"]
        )
    )

    canvas.drawRightString(
        PAGE_WIDTH - RIGHT_MARGIN,
        PAGE_HEIGHT - 11 * mm,
        company
    )

    canvas.setStrokeColor(
        colors.HexColor(
            BRAND["border"]
        )
    )

    canvas.setLineWidth(0.5)

    canvas.line(
        LEFT_MARGIN,
        13 * mm,
        PAGE_WIDTH - RIGHT_MARGIN,
        13 * mm
    )

    canvas.drawString(
        LEFT_MARGIN,
        9 * mm,
        "Confidential - Management Use Only"
    )

    canvas.drawCentredString(
        PAGE_WIDTH / 2,
        9 * mm,
        safe_text(
            report["Report ID"]
        )
    )

    canvas.drawRightString(
        PAGE_WIDTH - RIGHT_MARGIN,
        9 * mm,
        f"Page {document.page}"
    )

    canvas.restoreState()


# ==========================================
# KPI CARDS
# ==========================================

def build_kpi_cards(
    metrics,
    currency,
    styles
):

    selected = [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "Net Profit",
        "EBITDA Margin",
        "Net Profit Margin"
    ]

    cards = []

    for label in selected:

        if label not in metrics:

            continue

        value = metrics[label]

        if "Margin" in label:

            formatted = format_report_value(
                value,
                label,
                currency
            )

        else:

            formatted = format_currency_value(
                value,
                currency
            )

        cards.append([
            Paragraph(
                safe_markup(label),
                styles["TFMetricLabel"]
            ),

            Spacer(1, 5),

            Paragraph(
                safe_markup(formatted),
                styles["TFMetricValue"]
            )
        ])

    if not cards:

        return None

    rows = []

    for start in range(
        0,
        len(cards),
        3
    ):

        row = cards[start:start + 3]

        while len(row) < 3:

            row.append("")

        rows.append(row)

    table = Table(
        rows,
        colWidths=[
            CONTENT_WIDTH / 3
        ] * 3,
        hAlign="LEFT"
    )

    table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, -1),
                colors.HexColor(
                    BRAND["light"]
                )
            ),

            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.5,
                colors.HexColor(
                    BRAND["border"]
                )
            ),

            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.white
            ),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("LEFTPADDING", (0, 0), (-1, -1), 12),

            ("RIGHTPADDING", (0, 0), (-1, -1), 12),

            ("TOPPADDING", (0, 0), (-1, -1), 12),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 12)
        ])
    )

    return table


# ==========================================
# FINANCIAL TABLE COLUMN GROUPING
# ==========================================

def split_table_columns(columns):

    columns = list(columns)

    if len(columns) <= MAX_COLUMNS_PER_TABLE:

        return [columns]

    first = columns[0]

    remaining = columns[1:]

    chunk_size = MAX_COLUMNS_PER_TABLE - 1

    groups = []

    for start in range(
        0,
        len(remaining),
        chunk_size
    ):

        groups.append(
            [first]
            + remaining[
                start:start + chunk_size
            ]
        )

    return groups


def get_column_widths(columns):

    weights = []

    for index, column in enumerate(columns):

        name = str(column).lower()

        if any(
            term in name
            for term in [
                "explanation",
                "recommend",
                "evidence",
                "details",
                "action"
            ]
        ):

            weights.append(2.5)

        elif index == 0:

            weights.append(1.6)

        else:

            weights.append(1.0)

    total = sum(weights)

    return [
        CONTENT_WIDTH * weight / total
        for weight in weights
    ]


# ==========================================
# FINANCIAL TABLE BUILDER
# ==========================================

def build_pdf_table(
    table_data,
    columns,
    styles,
    currency,
    table_name=""
):

    rows = table_data.get(
        "Rows",
        []
    )

    if not columns or not rows:

        return Paragraph(
            "No records available.",
            styles["TFSmall"]
        )

    header = [
        Paragraph(
            safe_markup(column),
            styles["TFTableHeader"]
        )
        for column in columns
    ]

    formatted_rows = [header]

    for record in rows:

        formatted = []

        for column in columns:

            value = record.get(column)

            label = column

            if column == "Value":

                label = record.get(
                    "Financial Indicator",
                    column
                )

            if (
                table_name.endswith("(%)")
                and isinstance(
                    value,
                    (int, float)
                )
                and not isinstance(value, bool)
            ):

                label = "%"

            text = format_report_value(
                value,
                label,
                currency
            )

            if len(text) > MAX_CELL_CHARACTERS:

                text = (
                    text[:MAX_CELL_CHARACTERS]
                    + " [truncated]"
                )

            numeric = (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            )

            style = (
                styles["TFTableNumber"]
                if numeric
                else styles["TFTableCell"]
            )

            formatted.append(
                Paragraph(
                    safe_markup(text),
                    style
                )
            )

        formatted_rows.append(formatted)

    table = LongTable(
        formatted_rows,
        colWidths=get_column_widths(columns),
        repeatRows=1,
        splitByRow=1,
        splitInRow=1,
        hAlign="LEFT"
    )

    table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor(
                    BRAND["primary"]
                )
            ),

            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [
                    colors.white,
                    colors.HexColor(
                        BRAND["light"]
                    )
                ]
            ),

            (
                "LINEBELOW",
                (0, 0),
                (-1, 0),
                0.8,
                colors.HexColor(
                    BRAND["primary"]
                )
            ),

            (
                "GRID",
                (0, 1),
                (-1, -1),
                0.25,
                colors.HexColor(
                    BRAND["border"]
                )
            ),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("LEFTPADDING", (0, 0), (-1, -1), 6),

            ("RIGHTPADDING", (0, 0), (-1, -1), 6),

            ("TOPPADDING", (0, 0), (-1, -1), 6),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
        ])
    )

    return table


# ==========================================
# STATIC CHART UTILITIES
# ==========================================

def create_chart_figure():

    figure = Figure(
        figsize=(10, 3.2),
        dpi=150,
        facecolor="white"
    )

    FigureCanvasAgg(figure)

    axis = figure.add_subplot(111)

    axis.set_facecolor("white")

    axis.grid(
        axis="y",
        alpha=0.25
    )

    axis.set_axisbelow(True)

    axis.spines["top"].set_visible(False)

    axis.spines["right"].set_visible(False)

    axis.spines["left"].set_color(
        BRAND["border"]
    )

    axis.spines["bottom"].set_color(
        BRAND["border"]
    )

    axis.tick_params(
        colors=BRAND["muted"],
        labelsize=8
    )

    axis.yaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    return figure, axis


def figure_to_pdf_image(figure):

    buffer = io.BytesIO()

    figure.tight_layout()

    figure.savefig(
        buffer,
        format="png",
        dpi=150,
        bbox_inches="tight",
        facecolor="white"
    )

    buffer.seek(0)

    image = Image(buffer)

    width = min(
        CONTENT_WIDTH,
        650
    )

    height = (
        image.imageHeight
        / image.imageWidth
        * width
    )

    if height > 205:

        width *= 205 / height

        height = 205

    image.drawWidth = width

    image.drawHeight = height

    figure.clear()

    return image


# ==========================================
# HISTORICAL PERFORMANCE CHART
# ==========================================

def build_performance_chart(
    section,
    currency
):

    records = section.get(
        "Tables",
        {}
    ).get(
        "Monthly Financial Performance",
        {}
    ).get(
        "Rows",
        []
    )

    if not records:

        return None

    required = [
        "Period",
        "Revenue",
        "EBITDA",
        "Net Profit"
    ]

    if not all(
        all(
            row.get(key) is not None
            for key in required
        )
        for row in records
    ):

        return None

    figure, axis = create_chart_figure()

    periods = [
        str(row["Period"])
        for row in records
    ]

    x = list(range(len(periods)))

    axis.bar(
        [i - 0.25 for i in x],
        [
            row["Revenue"]
            for row in records
        ],
        width=0.25,
        color=BRAND["primary"],
        label="Revenue"
    )

    axis.bar(
        x,
        [
            row["EBITDA"]
            for row in records
        ],
        width=0.25,
        color=BRAND["blue"],
        label="EBITDA"
    )

    axis.bar(
        [i + 0.25 for i in x],
        [
            row["Net Profit"]
            for row in records
        ],
        width=0.25,
        color="#94A3B8",
        label="Net Profit"
    )

    axis.set_xticks(x)

    axis.set_xticklabels(
        periods,
        rotation=45 if len(periods) > 8 else 0,
        ha="right" if len(periods) > 8 else "center"
    )

    axis.set_ylabel(currency)

    axis.set_title(
        "Historical Financial Performance",
        color=BRAND["dark"],
        fontweight="bold"
    )

    axis.legend(
        frameon=False,
        fontsize=8,
        ncol=3
    )

    return figure_to_pdf_image(
        figure
    )


# ==========================================
# FORECAST CHART
# ==========================================

def build_forecast_chart(
    section,
    currency
):

    records = section.get(
        "Tables",
        {}
    ).get(
        "Monthly Financial Forecast",
        {}
    ).get(
        "Rows",
        []
    )

    if not records:

        return None

    required = [
        "Period",
        "Revenue",
        "EBITDA",
        "Net Profit"
    ]

    if not all(
        all(
            row.get(key) is not None
            for key in required
        )
        for row in records
    ):

        return None

    figure, axis = create_chart_figure()

    periods = [
        str(row["Period"])
        for row in records
    ]

    for metric, color in [
        ("Revenue", BRAND["primary"]),
        ("EBITDA", BRAND["blue"]),
        ("Net Profit", "#64748B")
    ]:

        axis.plot(
            periods,
            [
                row[metric]
                for row in records
            ],
            color=color,
            linewidth=2,
            marker="o",
            markersize=4,
            linestyle="--",
            label=metric
        )

    axis.set_ylabel(currency)

    axis.set_title(
        "Conditional Financial Forecast",
        color=BRAND["dark"],
        fontweight="bold"
    )

    axis.tick_params(
        axis="x",
        rotation=45 if len(periods) > 8 else 0
    )

    axis.legend(
        frameon=False,
        fontsize=8,
        ncol=3
    )

    return figure_to_pdf_image(
        figure
    )


# ==========================================
# SCENARIO COMPARISON CHART
# ==========================================

def build_scenario_chart(
    section,
    currency
):

    records = section.get(
        "Tables",
        {}
    ).get(
        "Scenario Comparison",
        {}
    ).get(
        "Rows",
        []
    )

    if not records:

        return None

    if not all(
        row.get("Scenario") is not None
        and row.get("Net Profit") is not None
        for row in records
    ):

        return None

    figure, axis = create_chart_figure()

    scenarios = [
        str(row["Scenario"])
        for row in records
    ]

    values = [
        row["Net Profit"]
        for row in records
    ]

    palette = {
        "Base Case": BRAND["blue"],
        "Bull Case": BRAND["primary"],
        "Bear Case": BRAND["red"]
    }

    axis.bar(
        scenarios,
        values,
        color=[
            palette.get(
                scenario,
                BRAND["muted"]
            )
            for scenario in scenarios
        ],
        width=0.5
    )

    axis.axhline(
        0,
        color=BRAND["muted"],
        linewidth=0.7
    )

    axis.set_ylabel(currency)

    axis.set_title(
        "Scenario Comparison - Net Profit",
        color=BRAND["dark"],
        fontweight="bold"
    )

    return figure_to_pdf_image(
        figure
    )


# ==========================================
# RISK DISTRIBUTION CHART
# ==========================================

def build_risk_chart(section):

    metrics = section.get(
        "Metrics",
        {}
    )

    labels = [
        "Critical",
        "High",
        "Medium",
        "Low"
    ]

    values = [
        metrics.get(
            f"{label} Alerts",
            0
        ) or 0
        for label in labels
    ]

    figure, axis = create_chart_figure()

    axis.bar(
        labels,
        values,
        color=[
            "#7F1D1D",
            BRAND["red"],
            BRAND["amber"],
            BRAND["primary"]
        ],
        width=0.5
    )

    axis.set_ylabel("Alert count")

    axis.set_title(
        "Financial Risk Alerts by Severity",
        color=BRAND["dark"],
        fontweight="bold"
    )

    axis.set_ylim(
        0,
        max(values + [1]) * 1.25
    )

    for index, value in enumerate(values):

        axis.text(
            index,
            value,
            str(value),
            ha="center",
            va="bottom",
            fontsize=9
        )

    return figure_to_pdf_image(
        figure
    )


# ==========================================
# COVER PAGE
# ==========================================

def build_cover_page(
    report,
    styles
):

    story = []

    company = report["Company"]

    period = report["Reporting Period"]

    currency = company[
        "Reporting Currency"
    ]

    story.append(
        Spacer(1, 12 * mm)
    )

    story.append(
        Paragraph(
            "TAMFINANCE | FINANCIAL INTELLIGENCE",
            styles["TFBrand"]
        )
    )

    story.append(
        Spacer(1, 8 * mm)
    )

    story.append(
        Paragraph(
            safe_markup(
                report["Title"]
            ),
            styles["TFTitle"]
        )
    )

    story.append(
        Paragraph(
            safe_markup(
                company["Name"]
            ),
            styles["TFSubtitle"]
        )
    )

    metadata = [
        f"Report type: {report['Report Type']}",

        f"Industry: {company['Industry']}",

        (
            f"Reporting period: "
            f"{period['First Period']} to "
            f"{period['Latest Period']}"
        ),

        f"Reporting currency: {currency}",

        (
            "Generated: "
            + report["Generated At"][:19]
            + " UTC"
        )
    ]

    for line in metadata:

        story.append(
            Paragraph(
                safe_markup(line),
                styles["TFBody"]
            )
        )

    executive = report[
        "Sections"
    ].get(
        "Executive Summary",
        {}
    )

    cards = build_kpi_cards(
        executive.get(
            "Metrics",
            {}
        ),
        currency,
        styles
    )

    if cards is not None:

        story.append(
            Spacer(1, 5 * mm)
        )

        story.append(cards)

    story.append(
        Spacer(1, 5 * mm)
    )

    story.append(
        Paragraph(
            safe_markup(
                report["Disclaimer"]
            ),
            styles["TFSmall"]
        )
    )

    return story


# ==========================================
# REPORT CONTENTS
# ==========================================

def build_contents_page(
    report,
    styles
):

    story = [
        Paragraph(
            "Report Contents",
            styles["TFHeading"]
        ),

        Paragraph(
            "Financial intelligence sections "
            "included in this report.",
            styles["TFBody"]
        )
    ]

    for index, (name, section) in enumerate(
        report["Sections"].items(),
        start=1
    ):

        status = (
            "Available"
            if section["Available"]
            else "Unavailable"
        )

        story.append(
            Paragraph(
                safe_markup(
                    f"{index:02d}. {name} - {status}"
                ),
                styles["TFBody"]
            )
        )

    return story


# ==========================================
# SECTION CHART ROUTING
# ==========================================

def build_section_chart(
    name,
    section,
    currency
):

    if name == "Financial Performance":

        return build_performance_chart(
            section,
            currency
        )

    if name == "Financial Forecast":

        return build_forecast_chart(
            section,
            currency
        )

    if name == "Scenario Analysis":

        return build_scenario_chart(
            section,
            currency
        )

    if name == "Risk Assessment":

        return build_risk_chart(
            section
        )

    return None


# ==========================================
# REPORT SECTION RENDERER
# ==========================================

def build_report_section(
    index,
    name,
    section,
    currency,
    styles,
    include_charts=True
):

    story = []

    story.append(
        Paragraph(
            safe_markup(
                f"{index:02d} | {name}"
            ),
            styles["TFHeading"]
        )
    )

    story.append(
        Paragraph(
            safe_markup(
                f"Source: {section['Source']}"
            ),
            styles["TFSmall"]
        )
    )

    if not section["Available"]:

        story.append(
            Paragraph(
                "Financial information unavailable.",
                styles["TFSubheading"]
            )
        )

    for paragraph in section.get(
        "Narrative",
        []
    ):

        story.append(
            Paragraph(
                safe_markup(paragraph),
                styles["TFBody"]
            )
        )

    if section["Available"]:

        if include_charts:

            chart = build_section_chart(
                name,
                section,
                currency
            )

            if chart is not None:

                story.append(
                    Spacer(1, 5)
                )

                story.append(chart)

                story.append(
                    Spacer(1, 8)
                )

        metrics = section.get(
            "Metrics",
            {}
        )

        if metrics:

            metric_table = {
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

            story.append(
                Paragraph(
                    "Key Financial Indicators",
                    styles["TFSubheading"]
                )
            )

            story.append(
                build_pdf_table(
                    metric_table,
                    metric_table["Columns"],
                    styles,
                    currency
                )
            )

        for table_name, table_data in section.get(
            "Tables",
            {}
        ).items():

            groups = split_table_columns(
                table_data.get(
                    "Columns",
                    []
                )
            )

            for part, columns in enumerate(
                groups,
                start=1
            ):

                heading = table_name

                if len(groups) > 1:

                    heading += (
                        f" - Part {part} "
                        f"of {len(groups)}"
                    )

                story.append(
                    Paragraph(
                        safe_markup(heading),
                        styles["TFSubheading"]
                    )
                )

                story.append(
                    build_pdf_table(
                        table_data,
                        columns,
                        styles,
                        currency,
                        table_name=table_name
                    )
                )

                story.append(
                    Spacer(1, 8)
                )

    limitations = section.get(
        "Limitations",
        []
    )

    if limitations:

        story.append(
            Paragraph(
                "Interpretation & Limitations",
                styles["TFSubheading"]
            )
        )

        for limitation in limitations:

            story.append(
                Paragraph(
                    "- " + safe_markup(limitation),
                    styles["TFSmall"]
                )
            )

    return story


# ==========================================
# MAIN PDF EXPORTER
# ==========================================

def export_management_pdf(
    report,
    include_charts=True,
    include_contents=True
):

    if not isinstance(report, dict):

        raise ValueError(
            "A valid management report is required."
        )

    required = [
        "Report ID",
        "Title",
        "Company",
        "Sections",
        "Reporting Period",
        "Disclaimer"
    ]

    missing = [
        key
        for key in required
        if key not in report
    ]

    if missing:

        raise ValueError(
            "Missing report fields: "
            + ", ".join(missing)
        )

    if not report["Sections"]:

        raise ValueError(
            "The management report has no sections."
        )

    buffer = io.BytesIO()

    styles = create_pdf_styles()

    currency = report[
        "Company"
    ]["Reporting Currency"]

    document = SimpleDocTemplate(
        buffer,
        pagesize=PAGE_SIZE,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=safe_text(
            report["Title"]
        ),
        author="TamFinance Intelligence",
        subject="Financial Management Report",
        pageCompression=1
    )

    story = build_cover_page(
        report,
        styles
    )

    if include_contents:

        story.append(
            PageBreak()
        )

        story.extend(
            build_contents_page(
                report,
                styles
            )
        )

    for index, (name, section) in enumerate(
        report["Sections"].items(),
        start=1
    ):

        story.append(
            PageBreak()
        )

        story.extend(
            build_report_section(
                index=index,
                name=name,
                section=section,
                currency=currency,
                styles=styles,
                include_charts=include_charts
            )
        )

    def page_callback(canvas, doc):

        draw_page_frame(
            canvas,
            doc,
            report
        )

    document.build(
        story,
        onFirstPage=page_callback,
        onLaterPages=page_callback
    )

    pdf_bytes = buffer.getvalue()

    buffer.close()

    if not pdf_bytes.startswith(b"%PDF"):

        raise RuntimeError(
            "PDF generation failed."
        )

    return pdf_bytes
