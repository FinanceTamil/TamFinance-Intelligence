
import hashlib
import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.data_loader import (
    load_financial_data,
    inspect_data
)

from core.data_mapper import (
    standardise_financial_data,
    validate_financial_data
)

from core.financial_engine import PNL_CATEGORIES

from core.budget_manager import (
    initialise_budget_session,
    synchronise_budget_workspace,
    clear_budget_data,
    save_budget_raw_data,
    save_standardised_budget,
    generate_budget_account_mapping,
    generate_budget_department_mapping,
    apply_budget_mappings,
    preview_budget_reconciliation,
    confirm_budget_dataset,
    get_confirmed_budget,
    invalidate_budget_confirmation
)

from core.budget_engine import (
    reconcile_budget_accounts,
    calculate_budget_variances,
    calculate_budget_summary,
    calculate_monthly_budget_performance,
    calculate_department_variances,
    calculate_profit_variance_bridge,
    detect_material_variances,
    generate_budget_controls
)

from components.ui import render_section

from components.executive_dashboard import (
    format_currency,
    format_percentage
)
from core.export_security import secure_csv_export


# ==========================================
# DESIGN SYSTEM
# ==========================================

TEAL = "#2DD4BF"
BLUE = "#60A5FA"
RED = "#F87171"
MUTED = "#64748B"
SURFACE = "#111E30"
TEXT = "#F1F5F9"


def style_budget_chart(fig, height=380):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(
            color=TEXT,
            size=12
        ),
        height=height,
        margin=dict(
            l=25,
            r=25,
            t=45,
            b=35
        ),
        legend=dict(
            orientation="h",
            y=1.12,
            x=0
        ),
        hovermode="closest"
    )

    fig.update_xaxes(
        gridcolor="#243449"
    )

    fig.update_yaxes(
        gridcolor="#243449"
    )

    return fig


# ==========================================
# BUDGET FILE UPLOAD
# ==========================================

def remember_budget_upload():

    version = st.session_state[
        "budget_upload_version"
    ]

    key = f"budget_upload_{version}"

    uploaded = st.session_state.get(key)

    if uploaded is None:

        clear_budget_data()

        st.session_state[
            "budget_source_bytes"
        ] = None

        st.session_state[
            "budget_source_filename"
        ] = None

        return

    content = uploaded.getvalue()
    from core.data_loader import validate_upload
    try:
        validate_upload(uploaded.name, content)
    except ValueError as exc:
        st.session_state["upload_error_budget"] = str(exc)
        return
    st.session_state.pop("upload_error_budget", None)


    digest = hashlib.sha256(
        content
    ).hexdigest()

    st.session_state[
        "budget_source_bytes"
    ] = content

    st.session_state[
        "budget_source_filename"
    ] = uploaded.name

    st.session_state[
        "budget_file_digest"
    ] = digest

    invalidate_budget_confirmation()


# ==========================================
# DYNAMIC COLUMN MAPPING
# ==========================================


def persistent_budget_widget(widget, *args, key, **kwargs):

    version = st.session_state.get(
        "budget_upload_version", 0
    )

    storage_key = f"budget_saved_{version}_{key}"
    widget_key = f"budget_widget_{version}_{key}"

    if (
        widget_key not in st.session_state
        and storage_key in st.session_state
    ):
        st.session_state[widget_key] = (
            st.session_state[storage_key]
        )

    value = widget(
        *args,
        key=widget_key,
        **kwargs
    )

    st.session_state[storage_key] = value

    return value


def budget_column_selector(
    label,
    columns,
    default,
    key,
    optional=False
):

    options = list(columns)

    if optional:

        options = [None] + options

    index = (
        options.index(default)
        if default in options
        else None
    )

    return persistent_budget_widget(st.selectbox,
        label,
        options=options,
        index=index,
        key=key,
        format_func=lambda value: (
            "Not provided"
            if value is None
            else str(value)
        )
    )


# ==========================================
# ACCOUNT AND DEPARTMENT MAPPING
# ==========================================

def render_mapping_controls(
    mapping,
    source_column,
    target_column,
    target_options,
    key
):

    edited = mapping.copy()

    for index, row in mapping.iterrows():

        source = row[source_column]

        suggested = row[target_column]

        options = [None] + list(
            target_options
        )

        default_index = (
            options.index(suggested)
            if suggested in options
            else 0
        )

        c1, c2 = st.columns([1, 1])

        with c1:

            st.write(source)

        with c2:

            target = persistent_budget_widget(st.selectbox,
                f"Map {source}",
                options=options,
                index=default_index,
                key=f"{key}_{index}",
                label_visibility="collapsed",
                format_func=lambda value: (
                    "Select matching label"
                    if value is None
                    else str(value)
                )
            )

        edited.at[
            index,
            target_column
        ] = target

    edited["Approved"] = False

    return edited


# ==========================================
# BUDGET DATA CENTRE
# ==========================================

def render_budget_data_centre(
    actual_df,
    currency
):

    render_section(
        "01 — Import Budget Data",
        "Upload the financial plan for the "
        "approved actual reporting dataset."
    )

    version = st.session_state[
        "budget_upload_version"
    ]

    from core.deployment_config import is_public_demo
    from pathlib import Path
    from io import BytesIO

    if is_public_demo():
        st.warning("Use only synthetic or authorised non-confidential data. Files are processed on the cloud server, not solely on your device. Do not upload personal or sensitive information.")
        allowed = st.checkbox("I confirm this file contains no confidential or personal information and I am authorised to upload it.", key="public_upload_consent_budget")
    else:
        allowed = True
    if allowed:
        st.file_uploader(
            "Budget Dataset",
            type=["csv", "xlsx"],
            key=f"budget_upload_{version}",
            on_change=remember_budget_upload
        )


    if st.button(
        "Clear Budget Dataset",
        key="clear_budget_workspace"
    ):

        clear_budget_data()

        st.session_state[
            "budget_source_bytes"
        ] = None

        st.session_state[
            "budget_source_filename"
        ] = None

        st.rerun()

    if st.session_state.get("upload_error_budget"):
        st.error(st.session_state["upload_error_budget"])

    content = st.session_state.get(
        "budget_source_bytes"
    )

    filename = st.session_state.get(
        "budget_source_filename"
    )

    if content is None or filename is None:

        st.info(
            "Upload a budget file to begin "
            "budget-to-actual analysis."
        )

        return

    source = io.BytesIO(content)

    source.name = filename

    digest = hashlib.sha256(
        content
    ).hexdigest()

    sheet = 0

    try:

        if filename.lower().endswith(".xlsx"):

            with pd.ExcelFile(source) as workbook:

                sheets = workbook.sheet_names

            sheet = persistent_budget_widget(st.selectbox,
                "Budget Worksheet",
                sheets,
                key=f"budget_sheet_{digest}"
            )

        raw = load_financial_data(
            source,
            sheet_name=sheet
        )

        signature = (
            filename,
            digest,
            sheet
        )

        save_budget_raw_data(
            raw,
            filename,
            signature
        )

    except Exception as error:

        invalidate_budget_confirmation()

        st.error(
            f"Unable to load budget: {error}"
        )

        return

    quality = inspect_data(raw)

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Budget Records",
        quality["rows"]
    )

    c2.metric(
        "Columns",
        quality["columns"]
    )

    c3.metric(
        "Missing Values",
        quality["missing_values"]
    )

    c4.metric(
        "Potential Duplicates",
        quality["duplicate_rows"]
    )

    if quality["duplicate_rows"] > 0:

        st.warning(
            "Potential duplicate budget records "
            "detected. Verify the source file."
        )

    with st.expander("Budget Data Preview"):

        st.dataframe(
            raw,
            hide_index=True,
            use_container_width=True
        )

    # ======================================
    # COLUMN MAPPING
    # ======================================

    render_section(
        "02 — Budget Column Mapping",
        "Map the source budget fields to the "
        "universal financial data structure."
    )

    columns = list(raw.columns)

    widget_signature = hashlib.sha256(
        str(signature).encode("utf-8")
    ).hexdigest()[:16]

    c1, c2 = st.columns(2)

    with c1:

        date_column = budget_column_selector(
            "Budget Date Column",
            columns,
            "Transaction Date",
            f"bd_date_{widget_signature}"
        )

        account_column = budget_column_selector(
            "Budget Account Column",
            columns,
            "Account Name",
            f"bd_account_{widget_signature}"
        )

    with c2:

        amount_column = budget_column_selector(
            "Budget Amount Column",
            columns,
            "Amount",
            f"bd_amount_{widget_signature}"
        )

        department_column = (
            budget_column_selector(
                "Budget Department Column",
                columns,
                "Department",
                f"bd_department_{widget_signature}",
                optional=True
            )
        )

    date_formats = {
        "YYYY-MM-DD": "%Y-%m-%d",
        "DD/MM/YYYY": "%d/%m/%Y",
        "MM/DD/YYYY": "%m/%d/%Y",
        "DD-MM-YYYY": "%d-%m-%Y",
        "YYYY-MM": "%Y-%m",
        "MMM YYYY": "%b %Y"
    }

    date_format = persistent_budget_widget(st.selectbox,
        "Budget Date Format",
        list(date_formats.keys()),
        key=f"bd_format_{widget_signature}"
    )

    required = [
        date_column,
        account_column,
        amount_column
    ]

    if any(value is None for value in required):

        invalidate_budget_confirmation()

        st.info(
            "Complete all required budget mappings."
        )

        return

    try:

        standardised = standardise_financial_data(
            df=raw,
            date_column=date_column,
            account_column=account_column,
            amount_column=amount_column,
            department_column=department_column,
            date_format=date_formats[date_format]
        )

        validation = validate_financial_data(
            standardised
        )

        if validation["invalid_records"] > 0:

            invalidate_budget_confirmation()

            st.error(
                f'{validation["invalid_records"]} '
                "invalid budget records detected."
            )

            st.dataframe(
                validation["invalid_data"],
                use_container_width=True
            )

            return

        save_standardised_budget(
            standardised
        )

    except Exception as error:

        invalidate_budget_confirmation()

        st.error(str(error))

        return

    st.success(
        "Budget data passed structural validation."
    )

    # ======================================
    # ACCOUNT ALIGNMENT
    # ======================================

    render_section(
        "03 — Budget Account Alignment",
        "Match budget accounts to approved "
        "actual financial accounts."
    )

    actual_pnl = actual_df[
        actual_df["category"].isin(
            PNL_CATEGORIES
        )
    ]

    account_mapping = (
        generate_budget_account_mapping(
            standardised,
            actual_df
        )
    )

    mapping_digest = hashlib.sha256(
        (
            standardised.to_csv(index=False)
            + str(
                st.session_state[
                    "budget_actual_signature"
                ]
            )
        ).encode("utf-8")
    ).hexdigest()[:16]

    with st.expander(
        "Review Budget Account Mapping",
        expanded=True
    ):

        account_mapping = render_mapping_controls(
            mapping=account_mapping,
            source_column="Budget Account",
            target_column="Actual Account",
            target_options=sorted(
                actual_pnl["account"].unique()
            ),
            key=f"bd_accounts_{mapping_digest}"
        )

    # ======================================
    # DEPARTMENT ALIGNMENT
    # ======================================

    render_section(
        "04 — Department Alignment",
        "Ensure consistent departmental reporting."
    )

    department_mapping = (
        generate_budget_department_mapping(
            standardised,
            actual_df
        )
    )

    with st.expander(
        "Review Department Mapping"
    ):

        department_mapping = (
            render_mapping_controls(
                mapping=department_mapping,
                source_column="Budget Department",
                target_column="Actual Department",
                target_options=sorted(
                    actual_pnl["department"].unique()
                ),
                key=f"bd_departments_{mapping_digest}"
            )
        )

    mapping_complete = (
        account_mapping[
            "Actual Account"
        ].notna().all()
        and department_mapping[
            "Actual Department"
        ].notna().all()
    )

    if not mapping_complete:

        invalidate_budget_confirmation()

        st.warning(
            "Resolve all account and department "
            "mappings before reconciliation."
        )

        return

    approval_digest = hashlib.sha256(
        (
            mapping_digest
            + account_mapping.to_csv(index=False)
            + department_mapping.to_csv(index=False)
        ).encode("utf-8")
    ).hexdigest()[:20]

    approved = persistent_budget_widget(st.checkbox,
        "I have reviewed all account and department "
        "mappings and confirm that the budget uses "
        f"{currency} and the same accounting sign "
        "convention as the actual dataset.",
        key=f"bd_approval_{approval_digest}"
    )

    if not approved:

        invalidate_budget_confirmation()

        return

    account_mapping["Approved"] = True

    department_mapping["Approved"] = True

    # ======================================
    # BUDGET RECONCILIATION
    # ======================================

    render_section(
        "05 — Budget Reconciliation",
        "Verify matching accounts, departments "
        "and reporting months."
    )

    try:

        classified = apply_budget_mappings(
            budget_df=standardised,
            actual_df=actual_df,
            account_mapping=account_mapping,
            department_mapping=department_mapping
        )

        comparison, reconciliation = (
            preview_budget_reconciliation(
                actual_df,
                classified
            )
        )

    except Exception as error:

        invalidate_budget_confirmation()

        st.error(str(error))

        return

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Matched Records",
        reconciliation["Matched Records"]
    )

    c2.metric(
        "Match Rate",
        format_percentage(
            reconciliation["Match Rate"]
        )
    )

    c3.metric(
        "Missing Budgets",
        reconciliation["Missing Budget Records"]
    )

    c4.metric(
        "Missing Actuals",
        reconciliation["Missing Actual Records"]
    )

    st.progress(
        reconciliation["Match Rate"] / 100
    )

    with st.expander(
        "View Budget Reconciliation Details"
    ):

        st.dataframe(
            comparison,
            hide_index=True,
            use_container_width=True
        )

    if not reconciliation["Ready for Analysis"]:

        invalidate_budget_confirmation()

        st.error(
            "Budget reconciliation is incomplete."
        )

        unmatched = comparison[
            comparison["Match Status"]
            != "Matched"
        ]

        st.dataframe(
            unmatched,
            hide_index=True,
            use_container_width=True
        )

        return

    # Invalidate confirmation when mappings
    # or the underlying budget have changed.

    confirmed = get_confirmed_budget(
        actual_df
    )

    if (
        confirmed is not None
        and not confirmed.equals(classified)
    ):

        invalidate_budget_confirmation()

    st.success(
        "All budget comparison records matched."
    )

    if st.button(
        "Confirm Budget Dataset",
        type="primary",
        use_container_width=True,
        key="confirm_budget_dataset"
    ):

        try:

            confirm_budget_dataset(
                actual_df=actual_df,
                budget_df=standardised,
                account_mapping=account_mapping,
                department_mapping=department_mapping
            )

            st.success(
                "Budget confirmed successfully."
            )

        except Exception as error:

            st.error(str(error))


# ==========================================
# PERFORMANCE CHART
# ==========================================

def create_budget_performance_chart(
    comparison,
    currency
):

    metrics = [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "Net Profit"
    ]

    selected = comparison[
        comparison["Financial Item"].isin(
            metrics
        )
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            name="Actual",
            x=selected["Financial Item"],
            y=selected["Actual"],
            marker_color=TEAL,
            hovertemplate=(
                "%{x}<br>"
                "%{y:,.2f} "
                + currency
                + "<extra>Actual</extra>"
            )
        )
    )

    fig.add_trace(
        go.Bar(
            name="Budget",
            x=selected["Financial Item"],
            y=selected["Budget"],
            marker_color=MUTED,
            hovertemplate=(
                "%{x}<br>"
                "%{y:,.2f} "
                + currency
                + "<extra>Budget</extra>"
            )
        )
    )

    fig.update_layout(
        barmode="group",
        yaxis_title=currency
    )

    return style_budget_chart(fig)


# ==========================================
# MONTHLY PERFORMANCE CHART
# ==========================================

def create_monthly_budget_chart(
    monthly,
    metric,
    currency
):

    selected = monthly[
        monthly["Financial Item"] == metric
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=selected["Period"],
            y=selected["Actual"],
            name="Actual",
            mode="lines+markers",
            line=dict(
                color=TEAL,
                width=3
            )
        )
    )

    fig.add_trace(
        go.Scatter(
            x=selected["Period"],
            y=selected["Budget"],
            name="Budget",
            mode="lines+markers",
            line=dict(
                color=BLUE,
                width=2,
                dash="dash"
            )
        )
    )

    fig.update_layout(
        yaxis_title=currency
    )

    return style_budget_chart(fig)


# ==========================================
# PROFIT VARIANCE WATERFALL
# ==========================================

def create_profit_bridge_chart(
    bridge,
    currency
):

    selected = bridge[
        bridge["Type"].ne("relative")
        | bridge["Amount"].abs().gt(0.01)
    ]

    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=selected["Type"],
            x=selected["Financial Driver"],
            y=selected["Amount"],
            increasing=dict(
                marker=dict(color=TEAL)
            ),
            decreasing=dict(
                marker=dict(color=RED)
            ),
            totals=dict(
                marker=dict(color=BLUE)
            ),
            connector=dict(
                line=dict(color=MUTED)
            ),
            text=[
                format_currency(value, currency)
                for value in selected["Amount"]
            ],
            textposition="outside"
        )
    )

    fig.update_layout(
        showlegend=False,
        yaxis_title=currency
    )

    return style_budget_chart(
        fig,
        height=440
    )


# ==========================================
# AUTOMATED MANAGEMENT COMMENTARY
# ==========================================

def generate_management_commentary(
    summary,
    account_comparison,
    currency
):

    commentary = []

    for metric in [
        "Revenue",
        "EBITDA",
        "Net Profit"
    ]:

        result = summary[metric]

        variance = result["Variance"]

        if abs(variance) <= 0.01:

            commentary.append(
                f"{metric} is in line with budget "
                f"at {format_currency(result['Actual'], currency)}."
            )

        else:

            direction = (
                "above"
                if variance > 0
                else "below"
            )

            commentary.append(
                f"{metric} is "
                f"{format_currency(abs(variance), currency)} "
                f"{direction} budget."
            )

    accounts = (
        account_comparison.groupby("account")
        [["Actual", "Budget"]]
        .sum()
        .reset_index()
    )

    accounts["Variance"] = (
        accounts["Actual"]
        - accounts["Budget"]
    )

    adverse = accounts[
        accounts["Variance"] < -0.01
    ].sort_values("Variance")

    favourable = accounts[
        accounts["Variance"] > 0.01
    ].sort_values(
        "Variance",
        ascending=False
    )

    if not adverse.empty:

        row = adverse.iloc[0]

        commentary.append(
            f"The largest adverse account variance "
            f"is {row['account']}, contributing "
            f"{format_currency(abs(row['Variance']), currency)} "
            "of negative profit impact."
        )

    if not favourable.empty:

        row = favourable.iloc[0]

        commentary.append(
            f"The largest favourable account variance "
            f"is {row['account']}, contributing "
            f"{format_currency(row['Variance'], currency)} "
            "of positive profit impact."
        )

    return commentary


# ==========================================
# VARIANCE TABLE STYLING
# ==========================================

def style_variance_table(table):

    def variance_colour(value):

        if value == "Favourable":

            return (
                "color: #5EEAD4;"
                "font-weight: bold;"
            )

        if value == "Unfavourable":

            return (
                "color: #F87171;"
                "font-weight: bold;"
            )

        return ""

    styled = table.style.format(
        {
            "Actual": "{:,.2f}",
            "Budget": "{:,.2f}",
            "Variance": "{:+,.2f}",
            "Variance %": "{:+,.2f}%",
            "Budget Utilisation %": "{:,.2f}%"
        },
        na_rep="N/A"
    )

    if "Impact" in table.columns:

        styled = styled.map(
            variance_colour,
            subset=["Impact"]
        )

    return styled


# ==========================================
# INTERACTIVE FP&A DASHBOARD
# ==========================================

def render_budget_analysis(
    actual_df,
    budget_df,
    currency
):

    render_section(
        "06 — Budget Performance Intelligence",
        "Analyse financial performance against plan."
    )

    periods = sorted(
        actual_df.loc[
            actual_df["category"].isin(
                PNL_CATEGORIES
            ),
            "period"
        ].unique()
    )

    departments = sorted(
        actual_df.loc[
            actual_df["category"].isin(
                PNL_CATEGORIES
            ),
            "department"
        ].unique()
    )

    c1, c2 = st.columns(2)

    with c1:

        selected_periods = st.multiselect(
            "Budget Reporting Months",
            options=periods,
            default=periods,
            key="budget_analysis_periods"
        )

    with c2:

        selected_departments = st.multiselect(
            "Budget Reporting Departments",
            options=departments,
            default=departments,
            key="budget_analysis_departments"
        )

    actual = actual_df[
        actual_df["period"].isin(
            selected_periods
        )
        & actual_df["department"].isin(
            selected_departments
        )
    ].copy()

    budget = budget_df[
        budget_df["period"].isin(
            selected_periods
        )
        & budget_df["department"].isin(
            selected_departments
        )
    ].copy()

    if actual.empty or budget.empty:

        st.warning(
            "Select a valid reporting scope."
        )

        return

    if set(selected_departments) != set(departments):

        st.warning(
            "Department results may exclude "
            "shared corporate costs."
        )

    try:

        comparison = calculate_budget_variances(
            actual,
            budget
        )

        summary = calculate_budget_summary(
            actual,
            budget
        )

        monthly = (
            calculate_monthly_budget_performance(
                actual,
                budget
            )
        )

        accounts = reconcile_budget_accounts(
            actual,
            budget
        )

        department_results = (
            calculate_department_variances(
                actual,
                budget
            )
        )

        bridge = calculate_profit_variance_bridge(
            actual,
            budget
        )

        controls = generate_budget_controls(
            actual,
            budget
        )

    except Exception as error:

        st.error(
            f"Budget analysis failed: {error}"
        )

        return

    # ======================================
    # EXECUTIVE KPIs
    # ======================================

    columns = st.columns(4)

    for column, metric in zip(
        columns,
        [
            "Revenue",
            "Gross Profit",
            "EBITDA",
            "Net Profit"
        ]
    ):

        result = summary[metric]

        with column:

            st.metric(
                metric,
                format_currency(
                    result["Actual"],
                    currency
                ),
                delta=format_currency(
                    result["Variance"],
                    currency
                )
            )

            st.caption(
                "Budget: "
                + format_currency(
                    result["Budget"],
                    currency
                )
            )

    # ======================================
    # PERFORMANCE CHARTS
    # ======================================

    render_section(
        "07 — Financial Performance vs Plan",
        "Visualise actual and budgeted performance."
    )

    c1, c2 = st.columns(2)

    with c1:

        st.subheader(
            "Budget vs Actual"
        )

        st.plotly_chart(
            create_budget_performance_chart(
                comparison,
                currency
            ),
            use_container_width=True
        )

    with c2:

        metric = st.selectbox(
            "Monthly Performance Metric",
            [
                "Revenue",
                "Gross Profit",
                "EBITDA",
                "EBIT",
                "Net Profit"
            ],
            key="budget_monthly_metric"
        )

        st.plotly_chart(
            create_monthly_budget_chart(
                monthly,
                metric,
                currency
            ),
            use_container_width=True
        )

    # ======================================
    # PROFIT VARIANCE BRIDGE
    # ======================================

    render_section(
        "08 — Net Profit Variance Bridge",
        "Identify the financial drivers behind "
        "the difference between plan and actual."
    )

    st.plotly_chart(
        create_profit_bridge_chart(
            bridge,
            currency
        ),
        use_container_width=True
    )

    # ======================================
    # DETAILED VARIANCE ANALYSIS
    # ======================================

    render_section(
        "09 — Detailed Variance Analysis",
        "Investigate financial, departmental "
        "and account-level variances."
    )

    tabs = st.tabs([
        "Financial Variances",
        "Department Variances",
        "Account Variances",
        "Material Exceptions"
    ])

    with tabs[0]:

        st.dataframe(
            style_variance_table(
                comparison
            ),
            hide_index=True,
            use_container_width=True
        )

    with tabs[1]:

        st.dataframe(
            style_variance_table(
                department_results
            ),
            hide_index=True,
            use_container_width=True
        )

    with tabs[2]:

        st.dataframe(
            style_variance_table(
                accounts
            ),
            hide_index=True,
            use_container_width=True
        )

    with tabs[3]:

        c1, c2 = st.columns(2)

        with c1:

            amount_threshold = st.number_input(
                f"Materiality Threshold ({currency})",
                min_value=0.0,
                value=1000.0,
                step=100.0,
                key="budget_amount_threshold"
            )

        with c2:

            percentage_threshold = st.number_input(
                "Materiality Threshold (%)",
                min_value=0.0,
                value=5.0,
                step=1.0,
                key="budget_percentage_threshold"
            )

        material = detect_material_variances(
            accounts,
            amount_threshold=amount_threshold,
            percentage_threshold=percentage_threshold
        )

        st.metric(
            "Material Exceptions",
            len(material)
        )

        if material.empty:

            st.success(
                "No material variances detected."
            )

        else:

            st.dataframe(
                style_variance_table(
                    material
                ),
                hide_index=True,
                use_container_width=True
            )

        st.caption(
            "An exception is flagged when either "
            "materiality threshold is exceeded, "
            "or when actual activity occurs "
            "against an explicit zero budget."
        )

    # ======================================
    # MANAGEMENT COMMENTARY
    # ======================================

    render_section(
        "10 — Management Commentary",
        "Automatically generated financial insights."
    )

    commentary = generate_management_commentary(
        summary,
        accounts,
        currency
    )

    with st.container(border=True):

        for insight in commentary:

            st.write(
                f"- {insight}"
            )

        st.caption(
            "Rule-based financial commentary. "
            "Underlying business causes require "
            "management investigation."
        )

    # ======================================
    # FINANCIAL CONTROLS
    # ======================================

    render_section(
        "11 — Budget Control Centre",
        "Review reconciliation and data exceptions."
    )

    st.dataframe(
        controls,
        hide_index=True,
        use_container_width=True
    )

    # ======================================
    # REPORTING EXPORT
    # ======================================

    render_section(
        "12 — Budget Reporting Export",
        "Download financial variance analysis."
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        st.download_button(
            "Financial Variances",
            data=secure_csv_export(comparison, index=False),
            file_name="financial_variances.csv",
            mime="text/csv",
            use_container_width=True,
            key="budget_financial_export"
        )

    with c2:

        st.download_button(
            "Department Variances",
            data=secure_csv_export(department_results, index=False),
            file_name="department_variances.csv",
            mime="text/csv",
            use_container_width=True,
            key="budget_department_export"
        )

    with c3:

        st.download_button(
            "Account Variances",
            data=secure_csv_export(accounts, index=False),
            file_name="account_variances.csv",
            mime="text/csv",
            use_container_width=True,
            key="budget_account_export"
        )

    st.download_button(
        "Download Management Commentary",
        data="\n".join(commentary),
        file_name="budget_management_commentary.txt",
        mime="text/plain",
        use_container_width=True,
        key="budget_commentary_export"
    )


# ==========================================
# MAIN BUDGET INTELLIGENCE INTERFACE
# ==========================================

def render_budget_dashboard(
    df,
    company,
    industry,
    currency
):

    initialise_budget_session()

    if df is None or df.empty:

        synchronise_budget_workspace(None)

        st.session_state[
            "budget_source_bytes"
        ] = None

        st.session_state[
            "budget_source_filename"
        ] = None

        st.warning(
            "Complete actual financial data "
            "classification before uploading a budget."
        )

        return

    unchanged = synchronise_budget_workspace(df)

    if not unchanged:

        st.session_state[
            "budget_source_bytes"
        ] = None

        st.session_state[
            "budget_source_filename"
        ] = None

    render_section(
        "Budget Intelligence Workspace",
        f"{company} | {industry} | {currency}"
    )

    budget = get_confirmed_budget(df)

    if budget is not None:
        if st.button("Replace or edit budget", key="edit_confirmed_budget"):
            invalidate_budget_confirmation()
            st.rerun()
    else:
        with st.expander("Budget Data Management", expanded=True):
            render_budget_data_centre(df, currency)
        budget = get_confirmed_budget(df)

    if budget is None:

        st.info(
            "Confirm a fully reconciled budget "
            "to activate performance analysis."
        )

        return

    st.success(
        "Approved budget connected to "
        "the financial intelligence workspace."
    )

    render_budget_analysis(
        actual_df=df,
        budget_df=budget,
        currency=currency
    )
