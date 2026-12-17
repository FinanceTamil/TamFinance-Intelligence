
import html
import json
import math
import re

import plotly.graph_objects as go
import plotly.io as pio

from plotly.offline import get_plotlyjs


# ==========================================
# BRAND CONFIGURATION
# ==========================================

BRAND = {
    "background": "#080F1C",
    "surface": "#111E30",
    "border": "#243449",
    "primary": "#2DD4BF",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "blue": "#60A5FA",
    "purple": "#A78BFA",
    "red": "#F87171",
    "amber": "#F59E0B"
}


# ==========================================
# HTML STYLESHEET
# ==========================================

REPORT_CSS = """
:root {
    color-scheme: dark;
    --background: #080F1C;
    --surface: #111E30;
    --border: #243449;
    --accent: #2DD4BF;
    --text: #F1F5F9;
    --muted: #94A3B8;
}

* {
    box-sizing: border-box;
}

html {
    scroll-behavior: smooth;
}

body {
    margin: 0;
    background: var(--background);
    color: var(--text);
    font-family: Inter, Arial, sans-serif;
    font-size: 15px;
    line-height: 1.65;
}

.sidebar {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    width: 270px;
    padding: 26px 20px;
    background: #0D1726;
    border-right: 1px solid var(--border);
    overflow-y: auto;
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 32px;
}

.logo {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    flex-shrink: 0;
    border-radius: 12px;
    background: linear-gradient(
        135deg,
        #0F766E,
        #2DD4BF
    );
    color: white;
    font-size: 18px;
    font-weight: 800;
}

.brand-name {
    font-size: 15px;
    font-weight: 700;
}

.eyebrow {
    color: var(--accent);
    font-size: 11px;
    letter-spacing: 1.8px;
    font-weight: 700;
    text-transform: uppercase;
}

.muted {
    color: var(--muted);
}

.small {
    font-size: 12px;
}

.navigation {
    display: flex;
    flex-direction: column;
    gap: 5px;
}

.navigation a {
    padding: 10px 12px;
    border-radius: 7px;
    color: var(--muted);
    text-decoration: none;
    font-size: 13px;
}

.navigation a:hover,
.navigation a:focus-visible {
    color: var(--accent);
    background: var(--surface);
}

.main {
    margin-left: 270px;
    padding: 36px;
    max-width: 1800px;
}

.hero {
    padding: 35px;
    border: 1px solid var(--border);
    border-radius: 18px;
    background: linear-gradient(
        135deg,
        #10263A,
        #111E30
    );
    margin-bottom: 24px;
}

h1 {
    font-size: clamp(26px, 4vw, 42px);
    line-height: 1.2;
    margin: 12px 0;
}

h2 {
    font-size: 23px;
    margin-top: 0;
}

h3 {
    font-size: 16px;
    color: var(--accent);
}

.metadata {
    display: flex;
    flex-wrap: wrap;
    gap: 12px 24px;
    color: var(--muted);
    font-size: 13px;
}

.kpi-grid {
    display: grid;
    grid-template-columns:
        repeat(auto-fit, minmax(190px, 1fr));
    gap: 14px;
    margin: 24px 0;
}

.kpi-card {
    padding: 20px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
}

.kpi-label {
    color: var(--muted);
    font-size: 13px;
}

.kpi-value {
    font-size: clamp(20px, 2.5vw, 30px);
    font-weight: 700;
    color: var(--accent);
    overflow-wrap: anywhere;
}

.section {
    margin: 25px 0;
    padding: 26px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    scroll-margin-top: 20px;
}

.section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
}

.status {
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 700;
}

.available {
    color: #5EEAD4;
    background: #134E4A;
}

.unavailable {
    color: #FCD34D;
    background: #422006;
}

.table-container {
    overflow-x: auto;
    margin: 12px 0;
}

table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
}

th {
    text-align: left;
    background: #1B2C40;
    color: var(--text);
    padding: 12px;
    white-space: nowrap;
}

td {
    padding: 10px 12px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
    min-width: 100px;
    overflow-wrap: anywhere;
}

td.numeric {
    text-align: right;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
}

tr:hover td {
    background: #17273B;
}

details {
    margin: 14px 0;
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 12px;
}

summary {
    cursor: pointer;
    font-weight: 600;
    color: var(--accent);
}

.limitations {
    margin-top: 20px;
    border-left: 3px solid #F59E0B;
    padding: 12px 16px;
    background: #1C2431;
    color: var(--muted);
    font-size: 13px;
}

.chart-container {
    width: 100%;
    margin: 20px 0;
}

button {
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 16px;
    background: var(--surface);
    color: var(--text);
    font: inherit;
    cursor: pointer;
}

button:hover {
    border-color: var(--accent);
}

.toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 20px;
}

.footer {
    border-top: 1px solid var(--border);
    padding: 24px 0;
    margin-top: 30px;
    color: var(--muted);
    font-size: 12px;
}

@media (max-width: 900px) {
    .sidebar {
        position: relative;
        width: 100%;
        border-right: 0;
        border-bottom: 1px solid var(--border);
    }

    .navigation {
        flex-direction: row;
        flex-wrap: wrap;
    }

    .main {
        margin-left: 0;
        padding: 16px;
    }

    .hero,
    .section {
        padding: 20px;
    }
}

@media print {
    :root {
        color-scheme: light;
    }

    body,
    .section,
    .hero,
    .kpi-card,
    .limitations {
        background: white !important;
        color: #0F172A !important;
    }

    .sidebar,
    .toolbar,
    .modebar {
        display: none !important;
    }

    .main {
        margin: 0;
        padding: 0;
    }

    .section {
        border: 1px solid #CBD5E1;
    }

    .kpi-value,
    .eyebrow,
    h3,
    summary {
        color: #0F766E !important;
    }

    .muted,
    .metadata,
    .kpi-label,
    .footer {
        color: #475569 !important;
    }

    th {
        background: #E2E8F0 !important;
        color: #0F172A !important;
    }

    td {
        border-color: #CBD5E1;
    }

    .table-container {
        overflow: visible;
    }

    table {
        font-size: 9px;
    }

    .chart-container {
        break-inside: avoid;
    }
}
"""


# ==========================================
# SAFE HTML FORMATTING
# ==========================================

def escape_html(value):

    if value is None:

        return "N/A"

    return html.escape(
        str(value),
        quote=True
    )


def section_identifier(name):

    return re.sub(
        r"[^a-z0-9]+",
        "-",
        str(name).lower()
    ).strip("-")


def format_html_value(
    value,
    label="",
    percentage=False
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

        percentage_labels = [
            "%",
            "margin",
            "percentage change",
            "revenue growth",
            "revenue_growth",
            "opex_growth",
            "gross_margin",
            "tax_rate",
            "match rate",
            "budget utilisation"
        ]

        if percentage or any(
            term in label
            for term in percentage_labels
        ):

            return f"{value:,.2f}%"

        if isinstance(value, int):

            return f"{value:,}"

        return f"{value:,.2f}"

    return str(value)


# ==========================================
# HTML TABLE RENDERER
# ==========================================

def render_html_table(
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

        return (
            '<p class="muted">'
            'No records available.'
            '</p>'
        )

    parts = [
        '<div class="table-container">',
        '<table>',
        '<thead><tr>'
    ]

    for column in columns:

        parts.append(
            f"<th>{escape_html(column)}</th>"
        )

    parts.append(
        "</tr></thead><tbody>"
    )

    for record in records:

        parts.append("<tr>")

        for column in columns:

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

            if column in [
                "Observed Value",
                "Reference Value",
                "Deviation"
            ]:

                percentage = str(
                    record.get("Unit", "")
                ).lower().strip() in [
                    "%",
                    "percent",
                    "percentage"
                ]

            formatted = format_html_value(
                value,
                label,
                percentage
            )

            numeric = (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            )

            css_class = (
                ' class="numeric"'
                if numeric
                else ""
            )

            parts.append(
                f"<td{css_class}>"
                f"{escape_html(formatted)}"
                "</td>"
            )

        parts.append("</tr>")

    parts.append(
        "</tbody></table></div>"
    )

    return "".join(parts)


def render_metrics_table(metrics):

    return render_html_table({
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
    })


# ==========================================
# EXECUTIVE KPI CARDS
# ==========================================

def render_kpi_cards(
    report
):

    executive = report[
        "Sections"
    ].get(
        "Executive Summary",
        {}
    )

    metrics = executive.get(
        "Metrics",
        {}
    )

    currency = report[
        "Company"
    ]["Reporting Currency"]

    selected = [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "Net Profit",
        "EBITDA Margin",
        "Net Profit Margin"
    ]

    parts = [
        '<div class="kpi-grid">'
    ]

    for metric in selected:

        if metric not in metrics:

            continue

        value = format_html_value(
            metrics[metric],
            metric
        )

        if (
            "Margin" not in metric
            and metrics[metric] is not None
        ):

            value = f"{currency} {value}"

        parts.append(
            '<div class="kpi-card">'
            '<div class="kpi-label">'
            f'{escape_html(metric)}'
            '</div>'
            '<div class="kpi-value">'
            f'{escape_html(value)}'
            '</div></div>'
        )

    parts.append("</div>")

    return "".join(parts)


# ==========================================
# INTERACTIVE CHART DESIGN
# ==========================================

def style_financial_chart(
    figure,
    title,
    currency
):

    figure.update_layout(
        template="plotly_dark",
        title={
            "text": title,
            "font": {
                "size": 17,
                "color": BRAND["text"]
            }
        },
        paper_bgcolor=BRAND["surface"],
        plot_bgcolor=BRAND["surface"],
        font={
            "color": BRAND["text"]
        },
        margin={
            "l": 65,
            "r": 25,
            "t": 65,
            "b": 60
        },
        height=390,
        autosize=True,
        hovermode="x unified",
        legend={
            "orientation": "h",
            "y": -0.22
        },
        yaxis={
            "title": currency,
            "gridcolor": BRAND["border"],
            "tickformat": ",.0f"
        },
        xaxis={
            "gridcolor": BRAND["border"]
        }
    )

    return figure


def safe_chart_text(value):

    return html.escape(
        str(value),
        quote=True
    )


def get_table_records(
    section,
    table_name
):

    return section.get(
        "Tables",
        {}
    ).get(
        table_name,
        {}
    ).get(
        "Rows",
        []
    )


def chart_to_html(
    figure,
    chart_id
):

    # Escape script-sensitive characters
    # inside the Plotly JSON payload.

    payload = pio.to_json(
        figure,
        validate=True
    )

    payload = (
        payload
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )

    safe_id = section_identifier(
        chart_id
    )

    config = json.dumps({
        "responsive": True,
        "displaylogo": False,
        "scrollZoom": False,
        "toImageButtonOptions": {
            "format": "png",
            "filename": safe_id,
            "scale": 2
        }
    })

    return (
        '<div class="chart-container">'
        f'<div id="{safe_id}"></div>'
        f'<script type="application/json" '
        f'id="{safe_id}-data">'
        f'{payload}</script>'
        '<script>'
        '(function(){'
        f'const spec = JSON.parse(document.'
        f'getElementById("{safe_id}-data").textContent);'
        f'Plotly.newPlot("{safe_id}",'
        f'spec.data,spec.layout,{config});'
        '})();'
        '</script>'
        '</div>'
    )


# ==========================================
# PERFORMANCE CHART
# ==========================================

def build_performance_chart(
    section,
    currency
):

    records = get_table_records(
        section,
        "Monthly Financial Performance"
    )

    if not records:

        return None

    figure = go.Figure()

    periods = [
        safe_chart_text(
            row.get("Period", "")
        )
        for row in records
    ]

    for metric, color in [
        ("Revenue", BRAND["primary"]),
        ("EBITDA", BRAND["blue"]),
        ("Net Profit", BRAND["purple"])
    ]:

        figure.add_trace(
            go.Bar(
                x=periods,
                y=[
                    row.get(metric)
                    for row in records
                ],
                name=metric,
                marker_color=color
            )
        )

    figure.update_layout(
        barmode="group"
    )

    return style_financial_chart(
        figure,
        "Historical Financial Performance",
        currency
    )


# ==========================================
# MARGIN CHART
# ==========================================

def build_margin_chart(section):

    records = get_table_records(
        section,
        "Monthly Financial Performance"
    )

    if not records:

        return None

    figure = go.Figure()

    periods = [
        safe_chart_text(
            row.get("Period", "")
        )
        for row in records
    ]

    for metric, color in [
        ("Gross Margin", BRAND["primary"]),
        ("EBITDA Margin", BRAND["blue"]),
        ("Net Profit Margin", BRAND["purple"])
    ]:

        figure.add_trace(
            go.Scatter(
                x=periods,
                y=[
                    row.get(metric)
                    for row in records
                ],
                name=metric,
                mode="lines+markers",
                line={
                    "color": color,
                    "width": 3
                }
            )
        )

    style_financial_chart(
        figure,
        "Profitability Margin Trends",
        "%"
    )

    figure.update_yaxes(
        ticksuffix="%",
        tickformat=".1f"
    )

    return figure


# ==========================================
# FORECAST CHART
# ==========================================

def build_forecast_chart(
    section,
    currency
):

    records = get_table_records(
        section,
        "Monthly Financial Forecast"
    )

    if not records:

        return None

    figure = go.Figure()

    periods = [
        safe_chart_text(
            row.get("Period", "")
        )
        for row in records
    ]

    for metric, color in [
        ("Revenue", BRAND["primary"]),
        ("EBITDA", BRAND["blue"]),
        ("Net Profit", BRAND["purple"])
    ]:

        figure.add_trace(
            go.Scatter(
                x=periods,
                y=[
                    row.get(metric)
                    for row in records
                ],
                name=metric,
                mode="lines+markers",
                line={
                    "color": color,
                    "width": 3,
                    "dash": "dash"
                }
            )
        )

    return style_financial_chart(
        figure,
        "Conditional Financial Forecast",
        currency
    )


# ==========================================
# SCENARIO CHART
# ==========================================

def build_scenario_chart(
    section,
    currency
):

    records = get_table_records(
        section,
        "Scenario Comparison"
    )

    if not records:

        return None

    figure = go.Figure()

    scenarios = [
        safe_chart_text(
            row.get("Scenario", "")
        )
        for row in records
    ]

    for metric, color in [
        ("Revenue", BRAND["primary"]),
        ("EBITDA", BRAND["blue"]),
        ("Net Profit", BRAND["purple"])
    ]:

        figure.add_trace(
            go.Bar(
                x=scenarios,
                y=[
                    row.get(metric)
                    for row in records
                ],
                name=metric,
                marker_color=color
            )
        )

    figure.update_layout(
        barmode="group"
    )

    return style_financial_chart(
        figure,
        "Scenario Financial Comparison",
        currency
    )


# ==========================================
# ACCOUNT COMPOSITION CHART
# ==========================================

def build_account_chart(
    section,
    table_name,
    metric,
    title,
    currency
):

    records = get_table_records(
        section,
        table_name
    )

    if not records:

        return None

    records = sorted(
        records,
        key=lambda row: (
            row.get(metric) or 0
        )
    )

    figure = go.Figure(
        go.Bar(
            x=[
                row.get(metric)
                for row in records
            ],
            y=[
                safe_chart_text(
                    row.get("Account", "")
                )
                for row in records
            ],
            orientation="h",
            marker_color=BRAND["primary"]
        )
    )

    style_financial_chart(
        figure,
        title,
        ""
    )

    figure.update_layout(
        height=max(
            350,
            len(records) * 32 + 100
        ),
        margin={
            "l": 170,
            "r": 25,
            "t": 65,
            "b": 50
        },
        hovermode="closest",
        showlegend=False
    )

    figure.update_xaxes(
        title=currency,
        tickformat=",.0f"
    )

    figure.update_yaxes(
        title="",
        tickformat=None,
        automargin=True
    )

    return figure


# ==========================================
# RISK CHART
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

    figure = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            text=values,
            textposition="auto",
            marker_color=[
                "#B91C1C",
                BRAND["red"],
                BRAND["amber"],
                BRAND["primary"]
            ]
        )
    )

    style_financial_chart(
        figure,
        "Financial Risk Alerts by Severity",
        "Alert count"
    )

    figure.update_yaxes(
        rangemode="tozero",
        dtick=1
    )

    return figure


# ==========================================
# CHART ROUTING
# ==========================================

def render_section_charts(
    name,
    section,
    currency
):

    figures = []

    if name == "Financial Performance":

        figures.extend([
            (
                "historical-performance",
                build_performance_chart(
                    section,
                    currency
                )
            ),
            (
                "profitability-margins",
                build_margin_chart(section)
            )
        ])

    elif name == "Financial Forecast":

        figures.append((
            "financial-forecast",
            build_forecast_chart(
                section,
                currency
            )
        ))

    elif name == "Scenario Analysis":

        figures.append((
            "scenario-comparison",
            build_scenario_chart(
                section,
                currency
            )
        ))

    elif name == "Revenue Intelligence":

        figures.append((
            "revenue-composition",
            build_account_chart(
                section,
                "Revenue Account Composition",
                "Revenue",
                "Revenue Account Composition",
                currency
            )
        ))

    elif name == "Operating Cost Intelligence":

        figures.append((
            "cost-composition",
            build_account_chart(
                section,
                "Operating Expense Composition",
                "Cost",
                "Operating Expense Composition",
                currency
            )
        ))

    elif name == "Risk Assessment":

        figures.append((
            "risk-severity",
            build_risk_chart(section)
        ))

    return "".join(
        chart_to_html(
            figure,
            chart_id
        )
        for chart_id, figure in figures
        if figure is not None
    )


# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

def render_navigation(report):

    parts = [
        '<aside class="sidebar">',
        '<div class="brand">',
        '<div class="logo">TF</div>',
        '<div>',
        '<div class="brand-name">'
        'TamFinance Intelligence'
        '</div>',
        '<div class="muted small">'
        'Management Reporting'
        '</div></div></div>',
        '<div class="eyebrow">Report Navigation</div>',
        '<nav class="navigation">',
        '<a href="#overview">Report Overview</a>'
    ]

    for name in report["Sections"]:

        identifier = section_identifier(
            name
        )

        parts.append(
            f'<a href="#{identifier}">'
            f'{escape_html(name)}'
            '</a>'
        )

    parts.extend([
        '</nav>',
        '<p class="muted small">'
        'Confidential - Management Use Only'
        '</p>',
        '</aside>'
    ])

    return "".join(parts)


# ==========================================
# REPORT HEADER
# ==========================================

def render_report_header(report):

    company = report["Company"]

    period = report["Reporting Period"]

    metadata = [
        company["Industry"],
        company["Reporting Currency"],
        (
            f"{period['First Period']} "
            f"to {period['Latest Period']}"
        ),
        f"Report ID: {report['Report ID']}"
    ]

    metadata_html = "".join(
        f"<span>{escape_html(value)}</span>"
        for value in metadata
    )

    return (
        '<header class="hero" id="overview">'
        '<div class="eyebrow">'
        f'{escape_html(report["Report Type"])}'
        '</div>'
        f'<h1>{escape_html(company["Name"])}</h1>'
        f'<h2>{escape_html(report["Title"])}</h2>'
        '<div class="metadata">'
        f'{metadata_html}'
        '</div>'
        f'{render_kpi_cards(report)}'
        '</header>'
    )


# ==========================================
# REPORT SECTION RENDERER
# ==========================================

def render_report_section(
    index,
    name,
    section,
    currency,
    include_charts=True
):

    identifier = section_identifier(name)

    status = (
        "Available"
        if section["Available"]
        else "Unavailable"
    )

    status_class = status.lower()

    parts = [
        f'<section class="section" id="{identifier}">',
        '<div class="section-header">',
        f'<h2>{index:02d} | {escape_html(name)}</h2>',
        f'<span class="status {status_class}">'
        f'{status}</span>',
        '</div>',
        '<p class="muted small">'
        f'Source: {escape_html(section["Source"])}'
        '</p>'
    ]

    for narrative in section.get(
        "Narrative",
        []
    ):

        parts.append(
            f'<p>{escape_html(narrative)}</p>'
        )

    if section["Available"]:

        if include_charts:

            parts.append(
                render_section_charts(
                    name,
                    section,
                    currency
                )
            )

        metrics = section.get(
            "Metrics",
            {}
        )

        if metrics:

            parts.extend([
                '<details open>',
                '<summary>'
                'Key Financial Indicators'
                '</summary>',
                render_metrics_table(metrics),
                '</details>'
            ])

        for table_name, table in section.get(
            "Tables",
            {}
        ).items():

            row_count = len(
                table.get("Rows", [])
            )

            parts.extend([
                '<details>',
                '<summary>'
                f'{escape_html(table_name)}'
                f' ({row_count} records)'
                '</summary>',
                render_html_table(
                    table,
                    table_name
                ),
                '</details>'
            ])

    limitations = section.get(
        "Limitations",
        []
    )

    if limitations:

        parts.extend([
            '<div class="limitations">',
            '<strong>'
            'Interpretation &amp; Limitations'
            '</strong><ul>'
        ])

        for limitation in limitations:

            parts.append(
                f'<li>{escape_html(limitation)}</li>'
            )

        parts.append("</ul></div>")

    parts.append("</section>")

    return "".join(parts)


# ==========================================
# BROWSER INTERACTION
# ==========================================

REPORT_SCRIPT = """
function setAllDetails(openState) {
    document.querySelectorAll("details")
        .forEach(function(element) {
            element.open = openState;
        });
}

let previousDetailStates = [];

window.addEventListener("beforeprint", function() {
    previousDetailStates = Array.from(
        document.querySelectorAll("details")
    ).map(function(element) {
        return element.open;
    });

    setAllDetails(true);
});

window.addEventListener("afterprint", function() {
    document.querySelectorAll("details")
        .forEach(function(element, index) {
            element.open = previousDetailStates[index];
        });
});
"""


# ==========================================
# MAIN HTML EXPORTER
# ==========================================

def export_management_html(
    report,
    include_charts=True
):

    if not isinstance(report, dict):

        raise ValueError(
            "A valid management report is required."
        )

    if not report.get("Sections"):

        raise ValueError(
            "The management report has no sections."
        )

    company = report["Company"]

    currency = company["Reporting Currency"]

    page_title = escape_html(
        f'{company["Name"]} | TamFinance Intelligence'
    )

    parts = [
        '<!DOCTYPE html>',
        '<html lang="en">',
        '<head>',
        '<meta charset="UTF-8">',
        '<meta name="viewport" '
        'content="width=device-width, initial-scale=1">',
        '<meta name="referrer" content="no-referrer">',
        '<meta name="robots" content="noindex,nofollow">',
        '<meta http-equiv="Content-Security-Policy" '
        'content="default-src \'none\'; '
        'script-src \'unsafe-inline\' \'unsafe-eval\' blob:; '
        'style-src \'unsafe-inline\'; '
        'img-src data: blob:; '
        'font-src data:; '
        'connect-src \'none\'; '
        'object-src \'none\'; '
        'base-uri \'none\'; '
        'form-action \'none\'; '
        'worker-src blob:;">',
        f'<title>{page_title}</title>',
        f'<style>{REPORT_CSS}</style>'
    ]

    # Embed the complete Plotly library.
    # No external CDN or internet required.

    if include_charts:

        plotly_library = get_plotlyjs()

        plotly_library = re.sub(
            r"</script",
            lambda match: "<\\/script",
            plotly_library,
            flags=re.IGNORECASE
        )

        parts.extend([
            '<script>',
            plotly_library,
            '</script>'
        ])

    parts.extend([
        '</head><body>',
        render_navigation(report),
        '<main class="main">',
        '<div class="toolbar">',
        '<button onclick="window.print()">'
        'Print Report</button>',
        '<button onclick="setAllDetails(true)">'
        'Expand All Tables</button>',
        '<button onclick="setAllDetails(false)">'
        'Collapse All Tables</button>',
        '</div>',
        render_report_header(report)
    ])

    for index, (name, section) in enumerate(
        report["Sections"].items(),
        start=1
    ):

        parts.append(
            render_report_section(
                index=index,
                name=name,
                section=section,
                currency=currency,
                include_charts=include_charts
            )
        )

    parts.extend([
        '<footer class="footer">',
        '<strong>TamFinance Intelligence</strong>',
        '<p>'
        f'{escape_html(report["Confidentiality"])}'
        '</p>',
        '<p>'
        f'{escape_html(report["Disclaimer"])}'
        '</p>',
        '<p>Generated: '
        f'{escape_html(report["Generated At"])}'
        '</p>',
        '</footer>',
        '</main>',
        f'<script>{REPORT_SCRIPT}</script>',
        '</body></html>'
    ])

    result = "".join(parts)

    return result.encode("utf-8")
