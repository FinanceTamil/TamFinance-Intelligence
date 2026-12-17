
import streamlit as st
import pandas as pd
import hashlib
from components.report_dashboard import render_report_dashboard, clear_report_workspace
from components.cfo_dashboard import render_cfo_dashboard, clear_cfo_workspace
from components.risk_dashboard import render_risk_dashboard
from components.scenario_dashboard import render_scenario_dashboard
from components.forecast_dashboard import render_forecast_dashboard
from components.budget_dashboard import render_budget_dashboard
from core.budget_manager import clear_budget_data
from components.financial_statements import render_financial_statements
from components.executive_dashboard import render_executive_dashboard
from components.classification_ui import render_account_classification
import io

from core.data_loader import (
    load_financial_data,
    inspect_data
)

from core.data_mapper import (
    standardise_financial_data,
    validate_financial_data
)

from core.session_manager import (
    initialise_session,
    save_company_configuration,
    save_raw_data,
    save_validated_data,
    get_validated_data,
    get_dataset_status,
    clear_financial_data
)

from components.ui import (
    load_css,
    render_brand,
    render_header,
    render_section,
    render_footer
)
from core.export_security import secure_csv_export


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="TamFinance Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

load_css()

initialise_session()


# ==========================================
# SESSION DEFAULTS
# ==========================================

session_defaults = {
    "source_signature": None,
    "mapping_signature": None,
    "source_bytes": None,
    "source_filename": None,
    "source_sheet": None,
    "saved_column_mapping": {},
    "upload_version": 0
}

for key, value in session_defaults.items():

    if key not in st.session_state:

        st.session_state[key] = value


# ==========================================
# SESSION UTILITIES
# ==========================================

def invalidate_validation():

    st.session_state["standardised_data"] = None
    st.session_state["classified_data"] = None
    st.session_state["validation_results"] = None
    st.session_state["dataset_validated"] = False
    st.session_state["account_mapping"] = {}
    st.session_state["mapping_signature"] = None


def reset_workspace_data():
    clear_report_workspace()
    clear_cfo_workspace()
    st.session_state.pop('cfo_api_key', None)
    st.session_state.pop('scenario_sensitivity_result', None)
    st.session_state.pop('scenario_stress_result', None)
    st.session_state.pop('scenario_active_signature', None)
    st.session_state.pop('forecast_backtest_result', None)
    st.session_state.pop('forecast_backtest_signature', None)
    st.session_state.pop('forecast_backtest_settings', None)
    clear_budget_data()
    st.session_state['budget_source_bytes'] = None
    st.session_state['budget_source_filename'] = None

    clear_financial_data()

    st.session_state["source_signature"] = None
    st.session_state["mapping_signature"] = None
    st.session_state["source_bytes"] = None
    st.session_state["source_filename"] = None
    st.session_state["source_sheet"] = None
    st.session_state["saved_column_mapping"] = {}

    st.session_state.pop("upload_error_actual", None)
    st.session_state.pop("upload_error_budget", None)
    st.session_state["upload_version"] += 1


def remember_company():

    new_company = st.session_state["company_input"]
    new_industry = st.session_state["industry_input"]
    new_currency = st.session_state["currency_input"]

    previous_config = (
        st.session_state["company_name"],
        st.session_state["company_industry"],
        st.session_state["reporting_currency"]
    )

    new_config = (
        new_company,
        new_industry,
        new_currency
    )

    if previous_config != new_config:

        if (
            st.session_state.get("dataset_loaded")
            or st.session_state.get("source_bytes") is not None
        ):

            reset_workspace_data()

    save_company_configuration(
        new_company,
        new_industry,
        new_currency
    )


def remember_upload():

    uploader_key = (
        f'financial_upload_'
        f'{st.session_state["upload_version"]}'
    )

    uploaded = st.session_state.get(uploader_key)

    if uploaded is None:

        clear_financial_data()

        st.session_state["source_bytes"] = None
        st.session_state["source_filename"] = None
        st.session_state["source_signature"] = None
        st.session_state["source_sheet"] = None
        st.session_state["mapping_signature"] = None
        st.session_state["saved_column_mapping"] = {}

        return

    content = uploaded.getvalue()
    from core.data_loader import validate_upload
    try:
        validate_upload(uploaded.name, content)
    except ValueError as exc:
        st.session_state["upload_error_actual"] = str(exc)
        return
    st.session_state.pop("upload_error_actual", None)


    digest = hashlib.sha256(content).hexdigest()

    signature = (
        uploaded.name,
        digest
    )

    if signature != st.session_state["source_signature"]:

        clear_financial_data()

        st.session_state["source_bytes"] = content
        st.session_state["source_filename"] = uploaded.name
        st.session_state["source_signature"] = signature
        st.session_state["source_sheet"] = None
        st.session_state["mapping_signature"] = None
        st.session_state["saved_column_mapping"] = {}


def get_source_file():

    content = st.session_state.get("source_bytes")

    filename = st.session_state.get("source_filename")

    if content is None or filename is None:

        return None

    file = io.BytesIO(content)

    file.name = filename

    return file


def mapped_selectbox(
    label,
    options,
    field,
    default=None
):

    saved_mapping = st.session_state[
        "saved_column_mapping"
    ]

    previous_value = saved_mapping.get(
        field,
        default
    )

    selected_index = (
        options.index(previous_value)
        if previous_value in options
        else None
    )

    selected = st.selectbox(
        label,
        options,
        index=selected_index,
        key=(
            f'mapping_{field}_'
            f'{st.session_state["upload_version"]}_'
            f'{st.session_state["source_signature"]}_'
            f'{st.session_state["source_sheet"]}'
        )
    )

    saved_mapping[field] = selected

    return selected


# ==========================================
# SIDEBAR
# ==========================================

def launch_recruiter_demo():
    from core.demo_workspace import prepare_demo, install_demo
    try:
        prepared = prepare_demo()
        reset_workspace_data()
        install_demo(prepared)
        st.session_state["company_input"] = "NovaPay Technologies"
        st.session_state["industry_input"] = "General Corporate"
        st.session_state["currency_input"] = "EUR"
        st.session_state["workspace_navigation"] = "Executive Overview"
    except Exception as error:
        st.session_state["demo_error"] = str(error)


with st.sidebar:

    render_brand()

    from core.deployment_config import (
        get_deployment_mode,
        get_privacy_notice
    )

    st.caption(get_deployment_mode())
    st.info(get_privacy_notice())

    st.divider()

    st.button("Launch Interactive Demo", on_click=launch_recruiter_demo, use_container_width=True)

    st.subheader("Company Configuration")

    company = st.text_input(
        "Company Name",
        value=st.session_state["company_name"],
        placeholder="Enter company name",
        key="company_input",
        on_change=remember_company
    )

    industries = [
        "General Corporate",
        "Banking & Fintech",
        "SaaS",
        "Manufacturing",
        "Retail",
        "E-commerce",
        "Consulting",
        "Other"
    ]

    industry = st.selectbox(
        "Industry",
        industries,
        index=industries.index(
            st.session_state["company_industry"]
        ),
        key="industry_input",
        on_change=remember_company
    )

    currencies = [
        "EUR",
        "GBP",
        "USD",
        "CHF",
        "INR",
        "CAD",
        "AUD",
        "SGD",
        "JPY"
    ]

    currency = st.selectbox(
        "Reporting Currency",
        currencies,
        index=currencies.index(
            st.session_state["reporting_currency"]
        ),
        key="currency_input",
        on_change=remember_company
    )

    st.caption(
        "Changing company configuration clears "
        "the current financial dataset."
    )

    st.divider()

    st.caption("WORKSPACE")

    page = st.radio(
        "Navigation",
        [
            "Executive Overview",
            "Financial Data Centre",
            "Financial Statements",
            "Budget & Actuals",
            "Forecasting",
            "Scenario Lab",
            "Risk Intelligence",
            "AI CFO Assistant",
            "Report Centre"
        ],
        index=0,
        key="workspace_navigation",
        label_visibility="collapsed"
    )

    st.divider()

    st.caption("DATASET STATUS")

    status_placeholder = st.empty()

    if st.button(
        "Clear Financial Dataset",
        use_container_width=True
    ):

        reset_workspace_data()

        st.rerun()

    st.divider()

    st.caption("TAMFINANCE INTELLIGENCE")
    st.caption("Version 1.1 | AI Financial Intelligence")


# ==========================================
# EXECUTIVE OVERVIEW
# ==========================================

if st.session_state.get("demo_error"):
    st.error(st.session_state.pop("demo_error"))

if page == "Executive Overview":

    render_header(
        "ENTERPRISE FINANCIAL INTELLIGENCE",
        "Financial Command Centre",
        "Transform financial data into actionable "
        "insights, intelligent forecasts and "
        "strategic business decisions."
    )

    classified_data = st.session_state.get(
        "classified_data"
    )

    if classified_data is not None:

        render_executive_dashboard(
            df=classified_data,
            company=company,
            industry=industry,
            currency=currency
        )

    else:

        st.markdown("### From financial data to strategic decisions.")
        st.write("Explore an integrated FP&A, forecasting, risk and financial intelligence workspace using synthetic data.")
        st.button("Launch Interactive Demo", key="welcome_demo", on_click=launch_recruiter_demo, type="primary")
        st.caption("No uploads or API key required. Launching replaces the current workspace.")
        st.button("Analyse Your Own Financial Data", on_click=lambda: st.session_state.update(workspace_navigation="Financial Data Centre"), key="welcome_upload")

        render_section(
            "Company Workspace",
            "Configure your financial intelligence environment."
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Company",
            company if company else "Not configured"
        )

        c2.metric("Industry", industry)
        c3.metric("Currency", currency)

        financial_data = get_validated_data()

        if financial_data is not None:

            st.warning(
                "Financial data is validated but account "
                "classification is not yet confirmed."
            )

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Financial Records",
                len(financial_data)
            )

            c2.metric(
                "Unique Accounts",
                financial_data["account"].nunique()
            )

            c3.metric(
                "Reporting Months",
                financial_data["period"].nunique()
            )

            st.info(
                "Return to Financial Data Centre, "
                "approve all account classifications "
                "and confirm the classified dataset."
            )

        else:

            st.info(
                "Upload and validate your financial dataset "
                "in Financial Data Centre to begin."
            )

        render_section(
            "Financial Intelligence Modules",
            "Your integrated financial analytics workspace."
        )

        modules = [
            (
                "Financial Performance",
                "Revenue, profitability, operating costs "
                "and financial margins."
            ),
            (
                "Planning & Forecasting",
                "Budget monitoring, financial forecasts "
                "and scenario simulation."
            ),
            (
                "Risk & AI Intelligence",
                "Financial controls, anomalies "
                "and strategic decision support."
            )
        ]

        columns = st.columns(3)

        for column, module in zip(columns, modules):

            with column:

                with st.container(border=True):

                    st.subheader(module[0])
                    st.write(module[1])


elif page == "Financial Data Centre":

    render_header(
        "DATA INTELLIGENCE / WORKSPACE",
        "Financial Data Centre",
        "Import, inspect, standardise and validate "
        "your company's financial information."
    )

    if company:

        c1, c2, c3 = st.columns(3)

        c1.metric("Company", company)
        c2.metric("Industry", industry)
        c3.metric("Reporting Currency", currency)

    render_section(
        "01 — Import Financial Data",
        "Upload a structured Excel or CSV dataset."
    )

    if not company.strip():

        st.warning(
            "Enter a company name in the sidebar "
            "before uploading financial data."
        )

    else:

        from core.deployment_config import is_public_demo
        from pathlib import Path
        from io import BytesIO

        if is_public_demo():
            st.warning("Use only synthetic or authorised non-confidential data. Files are processed on the cloud server, not solely on your device. Do not upload personal or sensitive information.")
            allowed = st.checkbox("I confirm this file contains no confidential or personal information and I am authorised to upload it.", key="public_upload_consent_actual")
        else:
            allowed = True
        if allowed:
            st.file_uploader(
                "Financial Dataset",
                type=["csv", "xlsx"],
                key=(
                    f'financial_upload_'
                    f'{st.session_state["upload_version"]}'
                ),
                on_change=remember_upload,
                help="CSV or XLSX. Maximum 10 MB in public mode."
            )


    if st.session_state.get("upload_error_actual"):
        st.error(st.session_state["upload_error_actual"])

    source_file = get_source_file()

    if source_file is not None and company.strip():

        try:

            filename = source_file.name

            st.caption(
                f"Active session dataset: {filename}"
            )

            sheet_name = 0

            if filename.lower().endswith(".xlsx"):

                source_file.seek(0)

                with pd.ExcelFile(source_file) as workbook:

                    sheets = workbook.sheet_names

                previous_sheet = st.session_state[
                    "source_sheet"
                ]

                sheet_index = (
                    sheets.index(previous_sheet)
                    if previous_sheet in sheets
                    else 0
                )

                sheet_name = st.selectbox(
                    "Select Excel Worksheet",
                    sheets,
                    index=sheet_index
                )

            df = load_financial_data(
                source_file,
                sheet_name
            )

            if df.empty:

                invalidate_validation()

                raise ValueError(
                    "The uploaded dataset is empty."
                )

            previous_sheet = st.session_state[
                "source_sheet"
            ]

            if (
                st.session_state["raw_data"] is None
                or previous_sheet != sheet_name
            ):

                save_raw_data(df, filename)

                st.session_state["source_sheet"] = sheet_name

                st.session_state["saved_column_mapping"] = {}

                st.session_state["mapping_signature"] = None

            summary = inspect_data(df)

            st.success(
                "Financial dataset imported successfully."
            )

            # DATA QUALITY

            render_section(
                "02 — Data Quality Intelligence",
                "Inspect the completeness and structure "
                "of your financial records."
            )

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Total Records",
                f'{summary["rows"]:,}'
            )

            c2.metric(
                "Total Columns",
                summary["columns"]
            )

            c3.metric(
                "Missing Values",
                summary["missing_values"]
            )

            c4.metric(
                "Potential Duplicates",
                summary["duplicate_rows"]
            )

            if summary["duplicate_rows"] > 0:

                st.warning(
                    "Potential duplicate records detected. "
                    "Review them before financial analysis."
                )

            with st.expander(
                "Financial Data Preview",
                expanded=True
            ):

                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True
                )

            with st.expander("Dataset Structure"):

                column_summary = pd.DataFrame({

                    "Column Name": df.columns,

                    "Data Type": [
                        str(dtype)
                        for dtype in df.dtypes
                    ],

                    "Missing Values": [
                        int(value)
                        for value in df.isna().sum()
                    ]

                })

                st.dataframe(
                    column_summary,
                    use_container_width=True,
                    hide_index=True
                )

            # DYNAMIC MAPPING

            render_section(
                "03 — Financial Data Mapping",
                "Map your source columns to our "
                "universal financial data structure."
            )

            columns = list(df.columns)

            c1, c2 = st.columns(2)

            with c1:

                date_column = mapped_selectbox(
                    "Transaction Date Column",
                    columns,
                    "date",
                    "Transaction Date"
                )

                account_column = mapped_selectbox(
                    "Financial Account Column",
                    columns,
                    "account",
                    "Account Name"
                )

            with c2:

                amount_column = mapped_selectbox(
                    "Financial Amount Column",
                    columns,
                    "amount",
                    "Amount"
                )

                department_column = mapped_selectbox(
                    "Department Column (Optional)",
                    columns,
                    "department",
                    "Department"
                )

            date_formats = {

                "YYYY-MM-DD": "%Y-%m-%d",
                "DD/MM/YYYY": "%d/%m/%Y",
                "MM/DD/YYYY": "%m/%d/%Y",
                "DD-MM-YYYY": "%d-%m-%Y",
                "YYYY-MM": "%Y-%m",
                "MMM YYYY": "%b %Y"

            }

            selected_format = mapped_selectbox(
                "Source Date Format",
                list(date_formats.keys()),
                "date_format",
                "YYYY-MM-DD"
            )

            required_fields = [
                date_column,
                account_column,
                amount_column,
                selected_format
            ]

            mapping_signature = (
                st.session_state["source_signature"],
                sheet_name,
                date_column,
                account_column,
                amount_column,
                department_column,
                selected_format
            )

            if mapping_signature != st.session_state[
                "mapping_signature"
            ]:

                invalidate_validation()

            if any(
                field is None
                for field in required_fields
            ):

                st.info(
                    "Complete all required financial mappings."
                )

            else:

                selected_columns = [
                    date_column,
                    account_column,
                    amount_column
                ]

                if department_column is not None:

                    selected_columns.append(
                        department_column
                    )

                if len(set(selected_columns)) != len(
                    selected_columns
                ):

                    st.error(
                        "Each financial field must use "
                        "a distinct source column."
                    )

                else:

                    standardised = standardise_financial_data(
                        df=df,
                        date_column=date_column,
                        account_column=account_column,
                        amount_column=amount_column,
                        department_column=department_column,
                        date_format=date_formats[
                            selected_format
                        ]
                    )

                    validation = validate_financial_data(
                        standardised
                    )

                    # DATA VALIDATION

                    render_section(
                        "04 — Financial Data Validation",
                        "Verify the structural quality "
                        "of your financial dataset."
                    )

                    total = validation["total_records"]

                    valid = validation["valid_records"]

                    invalid = validation["invalid_records"]

                    rate = (
                        valid / total * 100
                        if total > 0 else 0
                    )

                    c1, c2, c3, c4 = st.columns(4)

                    c1.metric("Total Records", total)
                    c2.metric("Valid Records", valid)
                    c3.metric("Invalid Records", invalid)
                    c4.metric(
                        "Validation Rate",
                        f"{rate:.1f}%"
                    )

                    st.progress(rate / 100)

                    if invalid > 0:

                        invalidate_validation()

                        st.error(
                            "Validation failed. "
                            "Correct invalid records "
                            "before proceeding."
                        )

                        c1, c2, c3 = st.columns(3)

                        c1.metric(
                            "Invalid Dates",
                            validation["invalid_dates"]
                        )

                        c2.metric(
                            "Invalid Accounts",
                            validation["invalid_accounts"]
                        )

                        c3.metric(
                            "Invalid Amounts",
                            validation["invalid_amounts"]
                        )

                        st.dataframe(
                            validation["invalid_data"],
                            use_container_width=True
                        )

                    else:

                        if not st.session_state[
                            "dataset_validated"
                        ]:

                            save_validated_data(
                                standardised,
                                validation
                            )

                            st.session_state[
                                "mapping_signature"
                            ] = mapping_signature

                        st.success(
                            "All financial records passed "
                            "basic structural validation."
                        )

                        st.success(
                            "Dataset saved to your active "
                            "financial workspace."
                        )

                        render_section(
                            "05 — Standardised Financial Dataset",
                            "Your financial data is ready "
                            "for further analysis."
                        )

                        c1, c2, c3 = st.columns(3)

                        c1.metric(
                            "First Transaction",
                            standardised["date"].min().strftime(
                                "%d %b %Y"
                            )
                        )

                        c2.metric(
                            "Last Transaction",
                            standardised["date"].max().strftime(
                                "%d %b %Y"
                            )
                        )

                        c3.metric(
                            "Reporting Months",
                            standardised["period"].nunique()
                        )

                        st.dataframe(
                            standardised,
                            use_container_width=True,
                            hide_index=True
                        )

                        st.download_button(
                            "Download Standardised Dataset",
                            data=secure_csv_export(standardised, index=False),
                            file_name=(
                                "standardised_financial_data.csv"
                            ),
                            mime="text/csv"
                        )

                        render_account_classification(standardised)

        except Exception as error:

            invalidate_validation()

            st.error(
                f"Unable to process financial data: {error}"
            )

    else:

        st.info(
            "Configure your company and upload "
            "a financial dataset to begin."
        )

        render_section(
            "Supported Data Structure",
            "Column names can differ between companies."
        )

        example = pd.DataFrame({

            "Transaction Date": [
                "2026-01-31",
                "2026-01-31",
                "2026-01-31"
            ],

            "Account Name": [
                "Product Sales",
                "Staff Salaries",
                "Marketing Expenses"
            ],

            "Amount": [
                120000,
                -45000,
                -15000
            ],

            "Department": [
                "Sales",
                "HR",
                "Marketing"
            ]

        })

        st.dataframe(
            example,
            use_container_width=True,
            hide_index=True
        )

        st.caption("Illustrative financial data only.")

        st.download_button(
            "Download Example CSV",
            data=secure_csv_export(example, index=False),
            file_name="tamfinance_example.csv",
            mime="text/csv"
        )


# ==========================================
# FINANCIAL INTELLIGENCE MODULES
# ==========================================

elif page == "Financial Statements":

    render_header(
        "FINANCIAL REPORTING",
        "Financial Reporting Centre",
        "Generate, analyse and export professional "
        "financial statements from your approved "
        "financial dataset."
    )

    classified_data = st.session_state.get(
        "classified_data"
    )

    render_financial_statements(
        df=classified_data,
        company=company,
        industry=industry,
        currency=currency
    )


elif page == "Budget & Actuals":

    render_header(
        "PERFORMANCE MANAGEMENT / FP&A",
        "Budget Intelligence Centre",
        "Monitor financial performance against plan, "
        "investigate material variances and generate "
        "automated management insights."
    )

    render_budget_dashboard(
        df=st.session_state.get("classified_data"),
        company=company,
        industry=industry,
        currency=currency
    )


elif page == "Forecasting":

    render_header(
        "PREDICTIVE FINANCIAL INTELLIGENCE",
        "Forecasting Intelligence Centre",
        "Transform historical financial performance "
        "into transparent financial projections, "
        "driver-based forecasts and measurable "
        "historical model insights."
    )

    render_forecast_dashboard(
        df=st.session_state.get("classified_data"),
        company=company,
        industry=industry,
        currency=currency
    )


elif page == "Scenario Lab":

    render_header(
        "STRATEGIC FINANCIAL INTELLIGENCE",
        "Scenario Intelligence Lab",
        "Simulate alternative business outcomes, "
        "evaluate financial sensitivities, "
        "identify break-even thresholds and "
        "perform reverse stress testing."
    )

    render_scenario_dashboard(
        df=st.session_state.get("classified_data"),
        company=company,
        industry=industry,
        currency=currency
    )



elif page == "Risk Intelligence":

    render_header(
        "AUTOMATED FINANCIAL RISK MONITORING",
        "Risk Intelligence Centre",
        "Detect financial risks, investigate anomalies "
        "and prioritise management actions."
    )

    render_risk_dashboard(
        df=st.session_state.get("classified_data"),
        company=company,
        industry=industry,
        currency=currency
    )


elif page == "AI CFO Assistant":

    render_header(
        "AI-POWERED FINANCIAL DECISION SUPPORT",
        "AI CFO Intelligence Centre",
        "Transform financial data into actionable "
        "insights through grounded financial intelligence."
    )

    render_cfo_dashboard(
        df=st.session_state.get("classified_data"),
        company=company,
        industry=industry,
        currency=currency
    )


elif page == "Report Centre":

    render_header(
        "ENTERPRISE MANAGEMENT REPORTING",
        "Report Intelligence Centre",
        "Transform financial intelligence into "
        "decision-ready management reports."
    )

    render_report_dashboard(
        df=st.session_state.get("classified_data"),
        company=company,
        industry=industry,
        currency=currency
    )

else:

    module_details = {

        "Financial Statements": (
            "FINANCIAL REPORTING",
            "Financial Statements",
            "Generate structured financial statements "
            "from validated financial data."
        ),

        "Budget & Actuals": (
            "PERFORMANCE MANAGEMENT",
            "Budget & Actuals",
            "Monitor financial performance against "
            "budgets and identify variances."
        ),

        "Forecasting": (
            "PREDICTIVE FINANCIAL INTELLIGENCE",
            "Financial Forecasting",
            "Build rolling forecasts and driver-based "
            "financial projections."
        ),

        "Scenario Lab": (
            "STRATEGIC FINANCIAL PLANNING",
            "Scenario Intelligence Lab",
            "Evaluate alternative business assumptions "
            "and their financial implications."
        ),

        "Risk Intelligence": (
            "FINANCIAL RISK MANAGEMENT",
            "Risk Intelligence",
            "Identify financial vulnerabilities, "
            "anomalies and emerging risks."
        ),

        "AI CFO Assistant": (
            "ARTIFICIAL INTELLIGENCE",
            "AI CFO Assistant",
            "Convert financial information into "
            "contextual insights and decision support."
        ),

        "Report Centre": (
            "FINANCIAL REPORTING & AUTOMATION",
            "Report Centre",
            "Generate professional financial reports "
            "and automate management reporting."
        )

    }

    eyebrow, title, description = module_details[page]

    render_header(
        eyebrow,
        title,
        description
    )

    financial_data = get_validated_data()

    if financial_data is not None:

        st.success(
            f"Connected to {company}'s "
            f"validated financial dataset."
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Financial Records",
            len(financial_data)
        )

        c2.metric(
            "Reporting Months",
            financial_data["period"].nunique()
        )

        c3.metric(
            "Currency",
            currency
        )

    else:

        st.warning(
            "No validated financial dataset available. "
            "Visit Financial Data Centre first."
        )

    st.info(
        "This financial module is currently "
        "under development."
    )


# ==========================================
# LIVE SIDEBAR DATASET STATUS
# ==========================================

status = get_dataset_status()

with status_placeholder.container():

    if status["validated"]:

        st.success("Dataset validated")

        st.caption(
            f'File: {status["filename"]}'
        )

        st.caption(
            f'Records: {status["records"]:,}'
        )

    elif status["loaded"]:

        st.warning("Validation pending")

    else:

        st.info("No dataset connected")


# ==========================================
# FOOTER
# ==========================================

render_footer()
