
import hashlib
import json

import pandas as pd
import streamlit as st

from components.ui import render_section

from core.budget_manager import (
    get_confirmed_budget,
    generate_dataset_signature
)

from core.management_report import (
    REPORT_TYPES,
    REPORT_SECTIONS,
    DEFAULT_REPORT_TITLE,
    generate_management_report,
    get_report_section_summary,
    serialise_management_report,
    create_report_filename
)

from core.forecasting_engine import (
    FORECAST_METHODS,
    DEFAULT_ASSUMPTIONS,
    assess_forecast_readiness
)

from core.scenario_engine import (
    get_default_scenarios
)

from core.risk_engine import (
    get_default_risk_thresholds
)

from core.pdf_exporter import (
    export_management_pdf
)

from core.excel_exporter import (
    export_management_excel
)

from core.html_exporter import (
    export_management_html
)


# ==========================================
# REPORT PRESETS
# ==========================================

REPORT_PRESETS = {
    "Executive Management Report": [
        "Executive Summary",
        "Financial Performance",
        "Budget Performance",
        "Financial Forecast",
        "Risk Assessment",
        "Management Recommendations",
        "Data Availability & Limitations"
    ],

    "Comprehensive Financial Report": list(
        REPORT_SECTIONS
    ),

    "Board Performance Report": [
        "Executive Summary",
        "Financial Performance",
        "Financial Statements",
        "Budget Performance",
        "Financial Forecast",
        "Scenario Analysis",
        "Risk Assessment",
        "Financial Controls",
        "Management Recommendations",
        "Data Availability & Limitations"
    ]
}

MANDATORY_SECTION = (
    "Data Availability & Limitations"
)


# ==========================================
# SESSION MANAGEMENT
# ==========================================

def initialise_report_session():

    defaults = {
        "management_report": None,
        "management_report_signature": None,
        "management_report_exports": {},
        "management_report_error": None,
        "report_workspace_signature": None,
        "report_selected_sections": list(
            REPORT_SECTIONS
        ),
        "report_previous_type": None
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = value


def clear_generated_report():

    st.session_state[
        "management_report"
    ] = None

    st.session_state[
        "management_report_signature"
    ] = None

    st.session_state[
        "management_report_exports"
    ] = {}

    st.session_state[
        "management_report_error"
    ] = None


def clear_report_workspace():

    clear_generated_report()

    st.session_state[
        "report_workspace_signature"
    ] = None

    st.session_state[
        "report_previous_type"
    ] = None

    st.session_state[
        "report_selected_sections"
    ] = list(REPORT_SECTIONS)


# ==========================================
# DATASET SIGNATURE
# ==========================================

def generate_report_signature(
    df,
    budget_df,
    company,
    industry,
    currency,
    configuration
):

    payload = {
        "actual_signature":
            generate_dataset_signature(df),

        "budget_signature":
            generate_dataset_signature(budget_df)
            if budget_df is not None
            else None,

        "company": company,

        "industry": industry,

        "currency": currency,

        "configuration": configuration
    }

    serialised = json.dumps(
        payload,
        sort_keys=True,
        default=str
    )

    return hashlib.sha256(
        serialised.encode("utf-8")
    ).hexdigest()


# ==========================================
# FORMATTING UTILITIES
# ==========================================

def format_report_currency(
    value,
    currency
):

    if value is None:

        return "N/A"

    try:

        return f"{currency} {float(value):,.0f}"

    except (ValueError, TypeError):

        return str(value)


def format_report_percentage(value):

    if value is None:

        return "N/A"

    try:

        return f"{float(value):,.2f}%"

    except (ValueError, TypeError):

        return str(value)


# ==========================================
# DATA READINESS
# ==========================================

def render_report_readiness(
    df,
    budget_df,
    company,
    currency
):

    render_section(
        "01 | Reporting Readiness",
        "Verify the financial information "
        "available for management reporting."
    )

    columns = st.columns(4)

    columns[0].metric(
        "Company",
        company
    )

    columns[1].metric(
        "Financial Records",
        f"{len(df):,}"
    )

    columns[2].metric(
        "Reporting Months",
        df["period"].nunique()
    )

    columns[3].metric(
        "Currency",
        currency
    )

    if budget_df is not None:

        st.success(
            "Confirmed budget data is available "
            "and will be included in the report."
        )

    else:

        st.info(
            "No confirmed budget dataset is available. "
            "Budget performance will be identified "
            "as unavailable where selected."
        )

    st.caption(
        "Reports use the approved classified dataset. "
        "Dashboard-specific filters are not automatically "
        "applied to the report."
    )


# ==========================================
# REPORT TEMPLATE SELECTION
# ==========================================

def render_report_template():

    report_type = st.selectbox(
        "Report template",
        REPORT_TYPES,
        index=REPORT_TYPES.index(
            "Comprehensive Financial Report"
        ),
        key="report_template_input"
    )

    previous_type = st.session_state.get(
        "report_previous_type"
    )

    if previous_type != report_type:

        st.session_state[
            "report_selected_sections"
        ] = REPORT_PRESETS[
            report_type
        ].copy()

        st.session_state[
            "report_previous_type"
        ] = report_type

    title = st.text_input(
        "Report title",
        value=DEFAULT_REPORT_TITLE,
        max_chars=150,
        key="report_title_input"
    )

    frequency = st.selectbox(
        "Financial statement frequency",
        [
            "Monthly",
            "Quarterly",
            "Annual"
        ],
        key="report_frequency_input"
    )

    optional_sections = [
        section
        for section in REPORT_SECTIONS
        if section != MANDATORY_SECTION
    ]

    defaults = [
        section
        for section in st.session_state[
            "report_selected_sections"
        ]
        if section in optional_sections
    ]

    selected = st.multiselect(
        "Report sections",
        optional_sections,
        default=defaults,
        key=f"report_sections_{report_type}"
    )

    selected = list(selected)

    selected.append(
        MANDATORY_SECTION
    )

    selected = [
        section
        for section in REPORT_SECTIONS
        if section in selected
    ]

    st.session_state[
        "report_selected_sections"
    ] = selected

    st.caption(
        f"{len(selected)} sections selected. "
        "Data availability and limitations "
        "are always included."
    )

    return {
        "report_type": report_type,
        "title": title.strip(),
        "frequency": frequency,
        "selected_sections": selected
    }


# ==========================================
# FORECAST CONFIGURATION
# ==========================================

def render_forecast_configuration(df):

    readiness = assess_forecast_readiness(df)

    available_methods = []

    for method in FORECAST_METHODS:

        if readiness.get(
            f"{method} Available",
            False
        ):

            available_methods.append(method)

    if not available_methods:

        st.warning(
            "Forecasting is unavailable for "
            "the current dataset."
        )

        return {
            "forecast_method": "Historical Average",
            "forecast_horizon": 6,
            "forecast_assumptions": None
        }

    default_method = (
        "Driver-Based"
        if "Driver-Based" in available_methods
        else available_methods[0]
    )

    method = st.selectbox(
        "Forecast method",
        available_methods,
        index=available_methods.index(
            default_method
        ),
        key="report_forecast_method"
    )

    horizon = st.selectbox(
        "Forecast and scenario horizon",
        [3, 6, 12],
        index=1,
        format_func=lambda value: (
            f"{value} months"
        ),
        key="report_forecast_horizon"
    )

    assumptions = None

    if method == "Driver-Based":

        st.caption(
            "Revenue and operating expense growth "
            "assumptions are monthly rates."
        )

        first, second = st.columns(2)

        revenue_growth = first.number_input(
            "Monthly revenue growth (%)",
            min_value=-99.0,
            max_value=100.0,
            value=float(
                DEFAULT_ASSUMPTIONS[
                    "revenue_growth"
                ]
            ),
            step=0.5,
            key="report_revenue_growth"
        )

        gross_margin = second.number_input(
            "Gross margin (%)",
            min_value=0.0,
            max_value=100.0,
            value=float(
                DEFAULT_ASSUMPTIONS[
                    "gross_margin"
                ]
            ),
            step=0.5,
            key="report_gross_margin"
        )

        opex_growth = first.number_input(
            "Monthly OPEX growth (%)",
            min_value=-99.0,
            max_value=100.0,
            value=float(
                DEFAULT_ASSUMPTIONS[
                    "opex_growth"
                ]
            ),
            step=0.5,
            key="report_opex_growth"
        )

        tax_rate = second.number_input(
            "Tax rate (%)",
            min_value=0.0,
            max_value=100.0,
            value=float(
                DEFAULT_ASSUMPTIONS[
                    "tax_rate"
                ]
            ),
            step=0.5,
            key="report_tax_rate"
        )

        assumptions = {
            "revenue_growth": revenue_growth,
            "gross_margin": gross_margin,
            "opex_growth": opex_growth,
            "tax_rate": tax_rate
        }

    for warning in readiness.get(
        "Warnings",
        []
    ):

        st.caption(str(warning))

    return {
        "forecast_method": method,
        "forecast_horizon": horizon,
        "forecast_assumptions": assumptions
    }


# ==========================================
# SCENARIO CONFIGURATION
# ==========================================

def render_scenario_configuration():

    defaults = get_default_scenarios()

    scenarios = {}

    st.caption(
        "Configure the independent assumptions "
        "used for strategic scenario analysis."
    )

    tabs = st.tabs(
        list(defaults.keys())
    )

    for tab, (name, assumptions) in zip(
        tabs,
        defaults.items()
    ):

        with tab:

            first, second = st.columns(2)

            revenue_growth = first.number_input(
                "Monthly revenue growth (%)",
                min_value=-99.0,
                max_value=100.0,
                value=float(
                    assumptions["revenue_growth"]
                ),
                step=0.5,
                key=f"report_scenario_{name}_revenue"
            )

            gross_margin = second.number_input(
                "Gross margin (%)",
                min_value=0.0,
                max_value=100.0,
                value=float(
                    assumptions["gross_margin"]
                ),
                step=0.5,
                key=f"report_scenario_{name}_margin"
            )

            opex_growth = first.number_input(
                "Monthly OPEX growth (%)",
                min_value=-99.0,
                max_value=100.0,
                value=float(
                    assumptions["opex_growth"]
                ),
                step=0.5,
                key=f"report_scenario_{name}_opex"
            )

            tax_rate = second.number_input(
                "Tax rate (%)",
                min_value=0.0,
                max_value=100.0,
                value=float(
                    assumptions["tax_rate"]
                ),
                step=0.5,
                key=f"report_scenario_{name}_tax"
            )

            scenarios[name] = {
                "revenue_growth": revenue_growth,
                "gross_margin": gross_margin,
                "opex_growth": opex_growth,
                "tax_rate": tax_rate
            }

    return scenarios


# ==========================================
# COMPLETE REPORT CONFIGURATION
# ==========================================

def render_report_configuration(df):

    render_section(
        "02 | Report Configuration",
        "Select the reporting template, "
        "financial modules and analytical assumptions."
    )

    configuration = render_report_template()

    with st.expander(
        "Forecast assumptions",
        expanded=False
    ):

        forecast_configuration = (
            render_forecast_configuration(df)
        )

    configuration.update(
        forecast_configuration
    )

    with st.expander(
        "Strategic scenario assumptions",
        expanded=False
    ):

        scenarios = render_scenario_configuration()

    configuration["scenarios"] = scenarios

    configuration["risk_thresholds"] = (
        get_default_risk_thresholds()
    )

    st.caption(
        "Risk analysis uses the platform's default "
        "risk thresholds. Report forecast and scenario "
        "assumptions are configured independently "
        "of other dashboard modules."
    )

    return configuration


# ==========================================
# REPORT GENERATION
# ==========================================

def generate_report_for_workspace(
    df,
    budget_df,
    company,
    industry,
    currency,
    configuration,
    signature
):

    clear_generated_report()

    try:

        with st.spinner(
            "Generating management intelligence report..."
        ):

            report = generate_management_report(
                df=df,
                company=company,
                industry=industry,
                currency=currency,
                budget_df=budget_df,
                **configuration
            )

        st.session_state[
            "management_report"
        ] = report

        st.session_state[
            "management_report_signature"
        ] = signature

        st.success(
            "Management report generated successfully."
        )

    except Exception as error:

        st.session_state[
            "management_report_error"
        ] = str(error)

        st.error(
            f"Report generation failed: {error}"
        )


# ==========================================
# EXECUTIVE REPORT PREVIEW
# ==========================================

def render_executive_preview(report):

    metrics = report["Sections"].get(
        "Executive Summary",
        {}
    ).get(
        "Metrics",
        {}
    )

    if not metrics:

        return

    currency = report[
        "Company"
    ]["Reporting Currency"]

    columns = st.columns(3)

    for column, metric in zip(
        columns,
        [
            "Revenue",
            "EBITDA",
            "Net Profit"
        ]
    ):

        column.metric(
            metric,
            format_report_currency(
                metrics.get(metric),
                currency
            )
        )

    columns = st.columns(3)

    for column, metric in zip(
        columns,
        [
            "Gross Margin",
            "EBITDA Margin",
            "Net Profit Margin"
        ]
    ):

        column.metric(
            metric,
            format_report_percentage(
                metrics.get(metric)
            )
        )


# ==========================================
# SAFE PREVIEW DATAFRAME
# ==========================================

def prepare_preview_dataframe(table):

    columns = table.get(
        "Columns",
        []
    )

    rows = table.get(
        "Rows",
        []
    )

    df = pd.DataFrame(
        rows,
        columns=columns
    )

    for column in df.columns:

        if df[column].dtype == "object":

            df[column] = df[column].map(
                lambda value: json.dumps(
                    value,
                    ensure_ascii=False
                )
                if isinstance(
                    value,
                    (dict, list, tuple)
                )
                else value
            )

            non_null = df[column].dropna()

            types = {
                type(value)
                for value in non_null
            }

            if len(types) > 1:

                df[column] = df[column].map(
                    lambda value: (
                        str(value)
                        if value is not None
                        else None
                    )
                )

    return df


# ==========================================
# INDIVIDUAL SECTION PREVIEW
# ==========================================

def render_section_preview(
    report,
    section_name
):

    section = report["Sections"][
        section_name
    ]

    st.caption(
        f"Source: {section['Source']}"
    )

    if section["Available"]:

        st.success(
            "Financial information available"
        )

    else:

        st.warning(
            "Financial information unavailable"
        )

    for narrative in section.get(
        "Narrative",
        []
    ):

        st.text(str(narrative))

    metrics = section.get(
        "Metrics",
        {}
    )

    if metrics:

        st.markdown(
            "**Key financial indicators**"
        )

        metric_rows = []

        for label, value in metrics.items():

            if isinstance(
                value,
                (dict, list, tuple)
            ):

                value = json.dumps(
                    value,
                    ensure_ascii=False
                )

            elif value is None:

                value = "N/A"

            else:

                value = str(value)

            metric_rows.append({
                "Financial Indicator": label,
                "Value": value
            })

        st.dataframe(
            pd.DataFrame(metric_rows),
            hide_index=True,
            use_container_width=True
        )

    for name, table in section.get(
        "Tables",
        {}
    ).items():

        with st.expander(
            name,
            expanded=False
        ):

            dataframe = prepare_preview_dataframe(
                table
            )

            if dataframe.empty:

                st.info(
                    "No records available."
                )

            else:

                st.dataframe(
                    dataframe,
                    hide_index=True,
                    use_container_width=True
                )

    limitations = section.get(
        "Limitations",
        []
    )

    if limitations:

        st.markdown(
            "**Interpretation and limitations**"
        )

        for limitation in limitations:

            st.text(
                "- " + str(limitation)
            )


# ==========================================
# REPORT PREVIEW CENTRE
# ==========================================

def render_report_preview(report):

    render_section(
        "03 | Report Preview",
        "Review financial results and "
        "report coverage before downloading."
    )

    summary = report["Report Summary"]

    columns = st.columns(4)

    columns[0].metric(
        "Report Sections",
        summary["Total Sections"]
    )

    columns[1].metric(
        "Available",
        summary["Available Sections"]
    )

    columns[2].metric(
        "Unavailable",
        summary["Unavailable Sections"]
    )

    columns[3].metric(
        "Financial Records",
        summary["Financial Records"]
    )

    st.caption(
        f"Report ID: {report['Report ID']} | "
        f"Generated: {report['Generated At']}"
    )

    render_executive_preview(report)

    tabs = st.tabs([
        "Report Contents",
        "Section Preview",
        "Report Configuration"
    ])

    with tabs[0]:

        st.dataframe(
            get_report_section_summary(
                report
            ),
            hide_index=True,
            use_container_width=True
        )

    with tabs[1]:

        section_name = st.selectbox(
            "Select report section",
            list(
                report["Sections"].keys()
            ),
            key="report_preview_section"
        )

        render_section_preview(
            report,
            section_name
        )

    with tabs[2]:

        st.json(
            report["Report Configuration"]
        )

    st.caption(
        report["Disclaimer"]
    )


# ==========================================
# EXPORT GENERATION
# ==========================================

def generate_export(
    report,
    format_name,
    include_charts=True,
    include_contents=True,
    include_data_sheets=True
):

    if format_name == "PDF":

        return export_management_pdf(
            report,
            include_charts=include_charts,
            include_contents=include_contents
        )

    if format_name == "Excel":

        return export_management_excel(
            report,
            include_charts=include_charts,
            include_data_sheets=include_data_sheets
        )

    if format_name == "HTML":

        return export_management_html(
            report,
            include_charts=include_charts
        )

    if format_name == "JSON":

        return serialise_management_report(
            report
        ).encode("utf-8")

    raise ValueError(
        "Unsupported export format."
    )


# ==========================================
# EXPORT DOWNLOAD CARD
# ==========================================

def render_export_card(
    report,
    format_name,
    extension,
    mime_type,
    description,
    include_charts,
    include_contents,
    include_data_sheets
):

    st.markdown(
        f"#### {format_name}"
    )

    st.caption(description)

    cache_key = json.dumps({
        "report_id": report["Report ID"],
        "format": format_name,
        "charts": include_charts,
        "contents": include_contents,
        "data_sheets": include_data_sheets
    }, sort_keys=True)

    exports = st.session_state[
        "management_report_exports"
    ]

    if st.button(
        f"Prepare {format_name}",
        key=f"prepare_report_{extension}",
        use_container_width=True
    ):

        try:

            with st.spinner(
                f"Preparing {format_name} report..."
            ):

                result = generate_export(
                    report=report,
                    format_name=format_name,
                    include_charts=include_charts,
                    include_contents=include_contents,
                    include_data_sheets=include_data_sheets
                )

            # Keep only the most recent export
            # for each file format.

            for key in list(exports):

                if json.loads(key).get(
                    "format"
                ) == format_name:

                    del exports[key]

            exports[cache_key] = result

            st.session_state[
                "management_report_exports"
            ] = exports

        except Exception as error:

            st.error(
                f"{format_name} export failed: {error}"
            )

    if cache_key in exports:

        result = exports[cache_key]

        filename = create_report_filename(
            report["Company"]["Name"],
            extension
        )

        st.download_button(
            label=f"Download {format_name}",
            data=result,
            file_name=filename,
            mime=mime_type,
            key=f"download_report_{extension}",
            use_container_width=True
        )

        st.caption(
            f"{len(result) / 1024:,.1f} KB"
        )


# ==========================================
# REPORT DOWNLOAD CENTRE
# ==========================================

def render_report_downloads(report):

    render_section(
        "04 | Report Export Centre",
        "Prepare and download the generated "
        "management report in your preferred format."
    )

    with st.expander(
        "Export preferences",
        expanded=False
    ):

        include_charts = st.checkbox(
            "Include financial charts",
            value=True,
            key="report_export_charts"
        )

        include_contents = st.checkbox(
            "Include PDF contents page",
            value=True,
            key="report_export_contents"
        )

        include_data_sheets = st.checkbox(
            "Include standalone Excel data worksheets",
            value=True,
            key="report_export_data_sheets"
        )

    columns = st.columns(2)

    formats = [
        (
            "PDF",
            "pdf",
            "application/pdf",
            "Professional board and management report."
        ),

        (
            "Excel",
            "xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "Structured financial workbook with numerical data."
        ),

        (
            "HTML",
            "html",
            "text/html",
            "Standalone interactive browser report."
        ),

        (
            "JSON",
            "json",
            "application/json",
            "Machine-readable financial intelligence."
        )
    ]

    for index, (
        name,
        extension,
        mime,
        description
    ) in enumerate(formats):

        with columns[index % 2]:

            with st.container(border=True):

                render_export_card(
                    report=report,
                    format_name=name,
                    extension=extension,
                    mime_type=mime,
                    description=description,
                    include_charts=include_charts,
                    include_contents=include_contents,
                    include_data_sheets=include_data_sheets
                )

    st.warning(
        "Downloaded reports contain company financial "
        "information. Files are not encrypted or "
        "password-protected. Share them only with "
        "authorised recipients."
    )

    st.caption(
        "Reports are generated locally within the "
        "application process. No external AI API "
        "is required for report generation."
    )


# ==========================================
# MAIN REPORT CENTRE DASHBOARD
# ==========================================

def render_report_dashboard(
    df,
    company,
    industry,
    currency
):

    initialise_report_session()

    if df is None or df.empty:

        clear_report_workspace()

        st.info(
            "Upload, validate and classify a financial "
            "dataset in the Financial Data Centre "
            "before generating management reports."
        )

        return

    try:

        budget_df = get_confirmed_budget(
            actual_df=df
        )

        workspace_signature = (
            generate_report_signature(
                df=df,
                budget_df=budget_df,
                company=company,
                industry=industry,
                currency=currency,
                configuration={}
            )
        )

    except Exception as error:

        st.error(
            f"Unable to initialise reporting workspace: "
            f"{error}"
        )

        return

    if st.session_state.get(
        "report_workspace_signature"
    ) != workspace_signature:

        clear_generated_report()

        st.session_state[
            "report_workspace_signature"
        ] = workspace_signature

    render_report_readiness(
        df,
        budget_df,
        company,
        currency
    )

    configuration = render_report_configuration(
        df
    )

    signature = generate_report_signature(
        df=df,
        budget_df=budget_df,
        company=company,
        industry=industry,
        currency=currency,
        configuration=configuration
    )

    previous_signature = st.session_state.get(
        "management_report_signature"
    )

    if (
        previous_signature is not None
        and previous_signature != signature
    ):

        clear_generated_report()

        st.info(
            "Report configuration has changed. "
            "Generate a new report to reflect "
            "the updated settings."
        )

    valid_configuration = (
        bool(configuration["title"])
        and len(
            configuration["selected_sections"]
        ) > 1
    )

    if not valid_configuration:

        st.warning(
            "Enter a report title and select at least "
            "one analytical section."
        )

    first, second = st.columns([3, 1])

    if first.button(
        "Generate Management Report",
        type="primary",
        disabled=not valid_configuration,
        use_container_width=True,
        key="generate_management_report_button"
    ):

        generate_report_for_workspace(
            df=df,
            budget_df=budget_df,
            company=company,
            industry=industry,
            currency=currency,
            configuration=configuration,
            signature=signature
        )

    if second.button(
        "Clear Report",
        use_container_width=True,
        key="clear_management_report_button"
    ):

        clear_generated_report()

        st.rerun()

    report = st.session_state.get(
        "management_report"
    )

    if report is None:

        st.info(
            "Configure your report and select "
            "Generate Management Report to continue."
        )

        return

    if st.session_state.get(
        "management_report_signature"
    ) != signature:

        return

    render_report_preview(report)

    render_report_downloads(report)
