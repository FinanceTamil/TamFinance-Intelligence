from core.export_security import secure_csv_export

import hashlib

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.ui import render_section

from components.executive_dashboard import (
    format_currency,
    style_chart
)

from core.risk_engine import (
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
    get_default_risk_thresholds,
    validate_risk_thresholds,
    calculate_modified_zscore,
    generate_risk_alerts,
    calculate_risk_summary,
    generate_risk_distribution,
    generate_monthly_risk_trend,
    generate_anomaly_coverage,
    generate_risk_controls
)


# ==========================================
# VISUAL CONFIGURATION
# ==========================================

SEVERITY_COLORS = {
    "LOW": "#60A5FA",
    "MEDIUM": "#F59E0B",
    "HIGH": "#F87171",
    "CRITICAL": "#DC2626"
}

SEVERITY_ORDER = [
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "LOW"
]


# ==========================================
# DATASET IDENTIFICATION
# ==========================================

def risk_dataset_signature(df):

    hashed = pd.util.hash_pandas_object(
        df,
        index=True
    ).values.tobytes()

    return hashlib.sha256(
        hashed
    ).hexdigest()[:16]


# ==========================================
# CONFIGURABLE MONITORING POLICIES
# ==========================================

def render_risk_settings(signature):

    defaults = get_default_risk_thresholds()

    custom = st.checkbox(
        "Configure custom risk thresholds",
        key=f"risk_custom_{signature}"
    )

    if not custom:

        return defaults

    with st.expander(
        "Risk Monitoring Configuration",
        expanded=True
    ):

        st.caption(
            "These thresholds are configurable "
            "management monitoring policies, "
            "not universal accounting standards."
        )

        c1, c2 = st.columns(2)

        revenue_medium = c1.number_input(
            "Revenue decline — Medium (%)",
            min_value=0.1,
            max_value=100.0,
            value=10.0,
            step=1.0,
            key=f"risk_rev_med_{signature}"
        )

        revenue_high = c2.number_input(
            "Revenue decline — High (%)",
            min_value=0.1,
            max_value=100.0,
            value=20.0,
            step=1.0,
            key=f"risk_rev_high_{signature}"
        )

        c3, c4 = st.columns(2)

        margin_medium = c3.number_input(
            "Margin compression — Medium (pp)",
            min_value=0.1,
            value=5.0,
            step=1.0,
            key=f"risk_margin_med_{signature}"
        )

        margin_high = c4.number_input(
            "Margin compression — High (pp)",
            min_value=0.1,
            value=10.0,
            step=1.0,
            key=f"risk_margin_high_{signature}"
        )

        c5, c6 = st.columns(2)

        opex_medium = c5.number_input(
            "OPEX growth — Medium (%)",
            min_value=0.1,
            value=15.0,
            step=1.0,
            key=f"risk_opex_med_{signature}"
        )

        opex_high = c6.number_input(
            "OPEX growth — High (%)",
            min_value=0.1,
            value=30.0,
            step=1.0,
            key=f"risk_opex_high_{signature}"
        )

        c7, c8 = st.columns(2)

        concentration_medium = c7.number_input(
            "Revenue concentration — Medium (%)",
            min_value=1.0,
            max_value=100.0,
            value=60.0,
            step=1.0,
            key=f"risk_conc_med_{signature}"
        )

        concentration_high = c8.number_input(
            "Revenue concentration — High (%)",
            min_value=1.0,
            max_value=100.0,
            value=80.0,
            step=1.0,
            key=f"risk_conc_high_{signature}"
        )

        c9, c10 = st.columns(2)

        anomaly_score = c9.number_input(
            "Anomaly Z-score threshold",
            min_value=0.1,
            value=3.5,
            step=0.5,
            key=f"risk_zscore_{signature}"
        )

        anomaly_high = c10.number_input(
            "High anomaly Z-score threshold",
            min_value=0.1,
            value=5.0,
            step=0.5,
            key=f"risk_zscore_high_{signature}"
        )

        c11, c12, c13 = st.columns(3)

        history = c11.number_input(
            "Minimum historical months",
            min_value=3,
            max_value=36,
            value=6,
            step=1,
            key=f"risk_history_{signature}"
        )

        lookback = c12.number_input(
            "Historical lookback months",
            min_value=3,
            max_value=60,
            value=12,
            step=1,
            key=f"risk_lookback_{signature}"
        )

        materiality = c13.number_input(
            "Minimum monetary deviation",
            min_value=0.01,
            value=1000.0,
            step=100.0,
            key=f"risk_materiality_{signature}"
        )

    return validate_risk_thresholds({
        "revenue_decline_medium": revenue_medium,
        "revenue_decline_high": revenue_high,
        "margin_decline_medium": margin_medium,
        "margin_decline_high": margin_high,
        "opex_growth_medium": opex_medium,
        "opex_growth_high": opex_high,
        "concentration_medium": concentration_medium,
        "concentration_high": concentration_high,
        "anomaly_zscore": anomaly_score,
        "anomaly_high_zscore": anomaly_high,
        "anomaly_min_history": history,
        "anomaly_lookback": lookback,
        "anomaly_min_amount": materiality
    })


# ==========================================
# RISK DISTRIBUTION CHART
# ==========================================

def create_risk_distribution_chart(alerts):

    distribution = generate_risk_distribution(
        alerts
    )

    fig = go.Figure()

    for severity in reversed(SEVERITY_ORDER):

        fig.add_trace(
            go.Bar(
                x=distribution["Risk Category"],
                y=distribution[severity],
                name=severity.title(),
                marker_color=SEVERITY_COLORS[
                    severity
                ]
            )
        )

    fig.update_layout(
        barmode="stack",
        xaxis_title=None,
        yaxis_title="Number of alerts"
    )

    fig.update_yaxes(
        rangemode="tozero",
        dtick=1
    )

    return style_chart(
        fig,
        height=370
    )


# ==========================================
# MONTHLY RISK TREND
# ==========================================

def create_risk_trend_chart(
    df,
    alerts
):

    trend = generate_monthly_risk_trend(
        df,
        alerts
    )

    fig = go.Figure()

    for severity in reversed(SEVERITY_ORDER):

        fig.add_trace(
            go.Bar(
                x=trend["Period"],
                y=trend[severity],
                name=severity.title(),
                marker_color=SEVERITY_COLORS[
                    severity
                ]
            )
        )

    fig.update_layout(
        barmode="stack",
        xaxis_title=None,
        yaxis_title="Number of alerts"
    )

    fig.update_xaxes(
        type="category"
    )

    fig.update_yaxes(
        rangemode="tozero",
        dtick=1
    )

    return style_chart(
        fig,
        height=370
    )


# ==========================================
# REVENUE CONCENTRATION CHART
# ==========================================

def create_concentration_chart(
    df,
    thresholds
):

    revenue = df.loc[
        df["category"].eq("Revenue")
    ]

    grouped = (
        revenue.groupby(
            ["period", "account"],
            as_index=False
        )["amount"]
        .sum()
    )

    records = []

    for period, group in grouped.groupby(
        "period"
    ):

        total = group["amount"].sum()

        if total <= 0 or group["amount"].lt(0).any():
            continue

        group = group.copy()

        group["Revenue Share"] = (
            group["amount"] / total * 100
        )

        records.append(group)

    if not records:

        return None

    shares = pd.concat(
        records,
        ignore_index=True
    )

    fig = go.Figure()

    for account, group in shares.groupby(
        "account"
    ):

        group = group.sort_values(
            "period"
        )

        fig.add_trace(
            go.Scatter(
                x=group["period"],
                y=group["Revenue Share"],
                name=str(account),
                mode="lines+markers",
                connectgaps=False,
                hovertemplate=(
                    "%{y:.2f}%"
                    "<extra>%{fullData.name}</extra>"
                )
            )
        )

    fig.add_hline(
        y=thresholds["concentration_medium"],
        line_dash="dash",
        line_color="#F59E0B",
        annotation_text="Medium threshold"
    )

    fig.add_hline(
        y=thresholds["concentration_high"],
        line_dash="dash",
        line_color="#F87171",
        annotation_text="High threshold"
    )

    fig.update_layout(
        yaxis_title="Share of revenue (%)",
        xaxis_title=None
    )

    fig.update_yaxes(
        range=[0, 105]
    )

    fig.update_xaxes(
        type="category"
    )

    return style_chart(
        fig,
        height=380
    )


# ==========================================
# EXECUTIVE RISK OVERVIEW
# ==========================================

def render_risk_overview(
    df,
    alerts,
    thresholds
):

    summary = calculate_risk_summary(
        alerts
    )

    render_section(
        "Risk Monitoring Summary",
        "Automated financial monitoring "
        "across the selected reporting dataset."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Alerts",
        summary["Total Alerts"]
    )

    c2.metric(
        "High Severity",
        summary["High Alerts"]
    )

    c3.metric(
        "Medium Severity",
        summary["Medium Alerts"]
    )

    c4.metric(
        "Affected Periods",
        summary["Affected Periods"]
    )

    status = summary["Monitoring Status"]

    if (
        summary["High Alerts"] > 0
        or summary["Critical Alerts"] > 0
    ):

        st.error(
            f"Monitoring status: {status}"
        )

    elif summary["Total Alerts"] > 0:

        st.warning(
            f"Monitoring status: {status}"
        )

    else:

        st.success(
            "No alerts detected under the "
            "configured monitoring rules."
        )

    st.caption(
        "Alert counts are not probabilities of "
        "financial distress. An absence of alerts "
        "does not establish financial safety."
    )

    left, right = st.columns(2)

    with left:

        render_section(
            "Risk Distribution"
        )

        if alerts.empty:

            st.info(
                "No risk alerts to display."
            )

        else:

            st.plotly_chart(
                create_risk_distribution_chart(
                    alerts
                ),
                use_container_width=True
            )

    with right:

        render_section(
            "Monthly Risk Trend"
        )

        st.plotly_chart(
            create_risk_trend_chart(
                df,
                alerts
            ),
            use_container_width=True
        )

    render_section(
        "Revenue Concentration Intelligence"
    )

    chart = create_concentration_chart(
        df,
        thresholds
    )

    if chart is None:

        st.info(
            "No suitable revenue data "
            "for concentration analysis."
        )

    else:

        st.plotly_chart(
            chart,
            use_container_width=True
        )

    st.caption(
        "Account concentration measures "
        "the distribution of classified revenue. "
        "It does not measure customer-level "
        "concentration."
    )


# ==========================================
# ALERT REGISTER
# ==========================================

def render_alert_register(
    alerts,
    signature
):

    render_section(
        "Financial Risk Alert Register",
        "Investigate individual alerts "
        "using severity, category and period filters."
    )

    if alerts.empty:

        st.info(
            "No alerts match the monitoring rules."
        )

        return

    c1, c2, c3 = st.columns(3)

    severities = [
        severity
        for severity in SEVERITY_ORDER
        if severity in alerts["Severity"].unique()
    ]

    categories = sorted(
        alerts["Risk Category"].unique()
    )

    periods = sorted(
        alerts["Period"].unique(),
        reverse=True
    )

    selected_severities = c1.multiselect(
        "Severity",
        severities,
        default=severities,
        key=f"risk_filter_severity_{signature}"
    )

    selected_categories = c2.multiselect(
        "Risk category",
        categories,
        default=categories,
        key=f"risk_filter_category_{signature}"
    )

    selected_periods = c3.multiselect(
        "Reporting period",
        periods,
        default=periods,
        key=f"risk_filter_period_{signature}"
    )

    filtered = alerts.loc[
        alerts["Severity"].isin(
            selected_severities
        )
        & alerts["Risk Category"].isin(
            selected_categories
        )
        & alerts["Period"].isin(
            selected_periods
        )
    ].copy()

    st.caption(
        f"Displaying {len(filtered)} "
        f"of {len(alerts)} alerts."
    )

    if filtered.empty:

        st.info(
            "No alerts match the selected filters."
        )

        return

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Observed Value":
                st.column_config.NumberColumn(
                    format="%.2f"
                ),
            "Reference Value":
                st.column_config.NumberColumn(
                    format="%.2f"
                ),
            "Deviation":
                st.column_config.NumberColumn(
                    format="%.2f"
                )
        }
    )

    render_section(
        "Individual Alert Investigation"
    )

    selected_index = st.selectbox(
        "Select an alert",
        options=filtered.index.tolist(),
        format_func=lambda index: (
            f"{filtered.loc[index, 'Severity']} | "
            f"{filtered.loc[index, 'Period']} | "
            f"{filtered.loc[index, 'Risk Indicator']} | "
            f"{filtered.loc[index, 'Account']}"
        ),
        key=f"risk_selected_alert_{signature}"
    )

    selected = filtered.loc[
        selected_index
    ]

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Observed Value",
        f"{selected['Observed Value']:,.2f}"
    )

    c2.metric(
        "Reference Value",
        f"{selected['Reference Value']:,.2f}"
    )

    c3.metric(
        "Deviation",
        f"{selected['Deviation']:,.2f}"
    )

    st.caption(
        f"Deviation unit: {selected['Unit']}. "
        "Observed and reference values retain "
        "the units of the underlying indicator."
    )

    st.write(
        "**Explanation**"
    )

    st.write(
        selected["Explanation"]
    )

    st.write(
        "**Recommended Management Action**"
    )

    st.info(
        selected["Recommended Action"]
    )

    st.download_button(
        "Download Filtered Alert Register",
        data=secure_csv_export(filtered, index=False).encode("utf-8"),
        file_name="TamFinance_Filtered_Risk_Alerts.csv",
        mime="text/csv",
        key=f"risk_filtered_download_{signature}"
    )


# ==========================================
# HISTORICAL ACCOUNT MONITORING
# ==========================================

def prepare_account_monitoring_history(
    df,
    account,
    category,
    thresholds
):

    selected = df.loc[
        df["account"].eq(account)
        & df["category"].eq(category)
    ].copy()

    monthly = (
        selected.groupby(
            "period",
            as_index=False
        )["amount"]
        .sum()
    )

    monthly["Period"] = pd.PeriodIndex(
        monthly["period"],
        freq="M"
    )

    monthly = monthly.sort_values(
        "Period"
    ).reset_index(drop=True)

    if category in EXPENSE_CATEGORIES:

        monthly["Observed Amount"] = (
            -monthly["amount"]
        )

    else:

        monthly["Observed Amount"] = (
            monthly["amount"]
        )

    results = []

    for index, current in monthly.iterrows():

        period = current["Period"]

        historical = monthly.iloc[:index]

        historical = historical.loc[
            historical["Period"].ge(
                period - thresholds[
                    "anomaly_lookback"
                ]
            )
        ]

        observed = float(
            current["Observed Amount"]
        )

        result = {
            "Period": str(period),
            "Observed Amount": observed,
            "Historical Median": np.nan,
            "Upper Monitoring Limit": np.nan,
            "Lower Monitoring Limit": np.nan,
            "Modified Z-Score": np.nan,
            "Historical Observations": len(
                historical
            ),
            "Monitoring Status": (
                "Insufficient History"
            )
        }

        if len(historical) >= thresholds[
            "anomaly_min_history"
        ]:

            stats = calculate_modified_zscore(
                observed,
                historical["Observed Amount"]
            )

            median = stats["Median"]

            mad = stats["MAD"]

            score = stats[
                "Modified Z-Score"
            ]

            result["Historical Median"] = median

            result["Modified Z-Score"] = score

            if mad > 1e-9:

                distance = (
                    thresholds["anomaly_zscore"]
                    * mad
                    / 0.67448975
                )

                result[
                    "Upper Monitoring Limit"
                ] = median + distance

                result[
                    "Lower Monitoring Limit"
                ] = median - distance

            material = (
                abs(observed - median)
                >= thresholds["anomaly_min_amount"]
            )

            if (
                material
                and mad <= 1e-9
                and not np.isfinite(score)
            ):

                status = "Stable Baseline Deviation"

            elif (
                material
                and np.isfinite(score)
                and abs(score)
                >= thresholds["anomaly_zscore"]
            ):

                status = "Statistical Anomaly"

            elif mad <= 1e-9:

                status = "Zero-MAD Baseline"

            else:

                status = "Within Monitoring Policy"

            result[
                "Monitoring Status"
            ] = status

        results.append(result)

    return pd.DataFrame(results)


# ==========================================
# ANOMALY VISUALISATION
# ==========================================

def create_anomaly_chart(history):

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=history["Period"],
            y=history["Upper Monitoring Limit"],
            mode="lines",
            line=dict(
                width=0
            ),
            showlegend=False,
            hoverinfo="skip",
            connectgaps=False
        )
    )

    fig.add_trace(
        go.Scatter(
            x=history["Period"],
            y=history["Lower Monitoring Limit"],
            mode="lines",
            line=dict(
                width=0
            ),
            fill="tonexty",
            fillcolor="rgba(45,212,191,0.12)",
            name="Statistical Monitoring Band",
            connectgaps=False
        )
    )

    fig.add_trace(
        go.Scatter(
            x=history["Period"],
            y=history["Historical Median"],
            mode="lines",
            name="Historical Median",
            line=dict(
                color="#94A3B8",
                dash="dash"
            ),
            connectgaps=False
        )
    )

    fig.add_trace(
        go.Scatter(
            x=history["Period"],
            y=history["Observed Amount"],
            mode="lines+markers",
            name="Observed Amount",
            line=dict(
                color="#2DD4BF",
                width=3
            ),
            connectgaps=False
        )
    )

    anomalies = history.loc[
        history["Monitoring Status"].isin([
            "Statistical Anomaly",
            "Stable Baseline Deviation"
        ])
    ]

    fig.add_trace(
        go.Scatter(
            x=anomalies["Period"],
            y=anomalies["Observed Amount"],
            mode="markers",
            name="Detected Anomaly",
            marker=dict(
                color="#F87171",
                size=13,
                symbol="diamond"
            )
        )
    )

    fig.update_layout(
        xaxis_title=None,
        yaxis_title="Financial amount"
    )

    fig.update_xaxes(
        type="category"
    )

    return style_chart(
        fig,
        height=450
    )


# ==========================================
# STATISTICAL INTELLIGENCE LAB
# ==========================================

def render_anomaly_intelligence(
    df,
    thresholds,
    currency,
    signature
):

    render_section(
        "Statistical Monitoring Coverage",
        "Historical account-level anomaly detection "
        "using robust statistical baselines."
    )

    coverage = generate_anomaly_coverage(
        df,
        thresholds
    )

    available = int(
        coverage["Monitoring Status"]
        .eq("Available")
        .sum()
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Monitored Accounts",
        len(coverage)
    )

    c2.metric(
        "Eligible Accounts",
        available
    )

    c3.metric(
        "Eligible Observations",
        int(
            coverage[
                "Eligible Anomaly Observations"
            ].sum()
        )
    )

    if available == 0:

        st.warning(
            "Insufficient historical observations "
            "for statistical anomaly detection. "
            "Import additional reporting months."
        )

    st.dataframe(
        coverage,
        use_container_width=True,
        hide_index=True
    )

    if coverage.empty:

        return

    render_section(
        "Account Anomaly Investigation"
    )

    account_options = list(
        coverage[
            [
                "Account",
                "Financial Category"
            ]
        ].itertuples(
            index=False,
            name=None
        )
    )

    default_index = next(
        (
            index
            for index, item
            in enumerate(account_options)
            if item[0] == "Technology Costs"
        ),
        0
    )

    account, category = st.selectbox(
        "Financial account",
        options=account_options,
        index=default_index,
        format_func=lambda item: (
            f"{item[0]} — {item[1]}"
        ),
        key=f"risk_anomaly_account_{signature}"
    )

    history = prepare_account_monitoring_history(
        df,
        account,
        category,
        thresholds
    )

    if history.empty:

        return

    latest = history.iloc[-1]

    anomaly_count = int(
        history["Monitoring Status"].isin([
            "Statistical Anomaly",
            "Stable Baseline Deviation"
        ]).sum()
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Latest Account Amount",
        format_currency(
            latest["Observed Amount"],
            currency
        )
    )

    median = latest["Historical Median"]

    c2.metric(
        "Historical Median",
        (
            format_currency(
                median,
                currency
            )
            if np.isfinite(median)
            else "N/A"
        )
    )

    c3.metric(
        "Detected Anomalies",
        anomaly_count
    )

    st.plotly_chart(
        create_anomaly_chart(history),
        use_container_width=True
    )

    st.caption(
        "The monitoring band uses preceding "
        "observations and the configured modified "
        "Z-score threshold. It is not a confidence "
        "interval. Missing months are not imputed "
        "as zero. Materiality is evaluated separately."
    )

    st.dataframe(
        history,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Account Monitoring History",
        data=secure_csv_export(history, index=False).encode("utf-8"),
        file_name="TamFinance_Account_Anomalies.csv",
        mime="text/csv",
        key=f"risk_anomaly_download_{signature}"
    )


# ==========================================
# MANAGEMENT ACTION CENTRE
# ==========================================

def render_management_actions(
    alerts,
    coverage
):

    render_section(
        "Prioritised Management Actions",
        "Consolidated investigation recommendations "
        "generated from detected financial risks."
    )

    if alerts.empty:

        st.success(
            "No investigation actions generated "
            "under the current monitoring rules."
        )

    else:

        actions = alerts.groupby(
            [
                "Risk Indicator",
                "Recommended Action"
            ],
            sort=False
        )

        priorities = []

        weights = {
            "LOW": 1,
            "MEDIUM": 2,
            "HIGH": 3,
            "CRITICAL": 4
        }

        for (indicator, action), group in actions:

            severity = max(
                group["Severity"],
                key=lambda value: weights[value]
            )

            priorities.append({
                "Indicator": indicator,
                "Action": action,
                "Severity": severity,
                "Count": len(group),
                "Latest Period": group[
                    "Period"
                ].max(),
                "Weight": weights[severity]
            })

        priorities.sort(
            key=lambda item: (
                item["Weight"],
                item["Latest Period"],
                item["Count"]
            ),
            reverse=True
        )

        for index, item in enumerate(
            priorities,
            start=1
        ):

            with st.container(border=True):

                st.subheader(
                    f"{index}. {item['Indicator']}"
                )

                message = (
                    f"{item['Severity']} severity | "
                    f"{item['Count']} alert(s) | "
                    f"Latest period: "
                    f"{item['Latest Period']}"
                )

                if item["Severity"] in [
                    "HIGH",
                    "CRITICAL"
                ]:

                    st.error(message)

                elif item["Severity"] == "MEDIUM":

                    st.warning(message)

                else:

                    st.info(message)

                st.write(
                    item["Action"]
                )

    insufficient = coverage.loc[
        coverage["Monitoring Status"].eq(
            "Insufficient History"
        )
    ]

    if not insufficient.empty:

        with st.container(border=True):

            st.subheader(
                "Improve Historical Data Coverage"
            )

            st.warning(
                f"{len(insufficient)} account(s) "
                "lack sufficient historical "
                "observations."
            )

            st.write(
                "Obtain additional historical "
                "financial periods before relying "
                "on statistical monitoring."
            )

    st.caption(
        "Recommendations are deterministic "
        "investigation suggestions. They do not "
        "establish fraud, accounting errors or "
        "financial distress."
    )


# ==========================================
# CONTROLS AND EXPORTS
# ==========================================

def render_risk_reports(
    df,
    alerts,
    thresholds,
    coverage,
    signature
):

    render_section(
        "Risk Intelligence Control Centre"
    )

    controls = generate_risk_controls(
        df,
        alerts,
        thresholds
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Passed Controls",
        int(
            controls["Status"]
            .eq("PASS")
            .sum()
        )
    )

    c2.metric(
        "Review Required",
        int(
            controls["Status"]
            .eq("REVIEW")
            .sum()
        )
    )

    c3.metric(
        "Failed Controls",
        int(
            controls["Status"]
            .eq("FAIL")
            .sum()
        )
    )

    st.dataframe(
        controls,
        use_container_width=True,
        hide_index=True
    )

    render_section(
        "Monitoring Policy Documentation"
    )

    settings = pd.DataFrame([
        {
            "Monitoring Threshold": key,
            "Configured Value": value
        }
        for key, value in thresholds.items()
    ])

    st.dataframe(
        settings,
        use_container_width=True,
        hide_index=True
    )

    render_section(
        "Risk Intelligence Reports"
    )

    reports = [
        (
            "Complete Risk Register",
            alerts,
            "TamFinance_Risk_Register.csv"
        ),
        (
            "Risk Distribution",
            generate_risk_distribution(alerts),
            "TamFinance_Risk_Distribution.csv"
        ),
        (
            "Monthly Risk Trend",
            generate_monthly_risk_trend(
                df,
                alerts
            ),
            "TamFinance_Monthly_Risk_Trend.csv"
        ),
        (
            "Anomaly Monitoring Coverage",
            coverage,
            "TamFinance_Anomaly_Coverage.csv"
        ),
        (
            "Risk Control Report",
            controls,
            "TamFinance_Risk_Controls.csv"
        ),
        (
            "Monitoring Configuration",
            settings,
            "TamFinance_Risk_Configuration.csv"
        )
    ]

    columns = st.columns(2)

    for index, (label, data, filename) in enumerate(
        reports
    ):

        with columns[index % 2]:

            st.download_button(
                label=f"Download {label}",
                data=secure_csv_export(data, index=False).encode("utf-8"),
                file_name=filename,
                mime="text/csv",
                key=(
                    f"risk_report_{index}_"
                    f"{signature}"
                ),
                use_container_width=True
            )


# ==========================================
# MAIN RISK DASHBOARD
# ==========================================

def render_risk_dashboard(
    df,
    company,
    industry,
    currency
):

    if df is None or df.empty:

        st.warning(
            "Upload, validate and approve your "
            "financial dataset in Financial Data "
            "Centre before running risk analysis."
        )

        return

    signature = risk_dataset_signature(
        df
    )

    render_section(
        "Financial Monitoring Workspace",
        f"{company} | {industry} | {currency}"
    )

    try:

        thresholds = render_risk_settings(
            signature
        )

    except ValueError as error:

        st.error(
            str(error)
        )

        return

    try:

        alerts = generate_risk_alerts(
            df,
            thresholds
        )

        coverage = generate_anomaly_coverage(
            df,
            thresholds
        )

    except Exception as error:

        st.error(
            f"Risk analysis could not be completed: "
            f"{error}"
        )

        return

    tabs = st.tabs([
        "Risk Overview",
        "Alert Register",
        "Anomaly Intelligence",
        "Management Actions",
        "Controls & Reports"
    ])

    with tabs[0]:

        render_risk_overview(
            df,
            alerts,
            thresholds
        )

    with tabs[1]:

        render_alert_register(
            alerts,
            signature
        )

    with tabs[2]:

        render_anomaly_intelligence(
            df,
            thresholds,
            currency,
            signature
        )

    with tabs[3]:

        render_management_actions(
            alerts,
            coverage
        )

    with tabs[4]:

        render_risk_reports(
            df,
            alerts,
            thresholds,
            coverage,
            signature
        )
