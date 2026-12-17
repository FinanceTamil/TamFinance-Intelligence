
import hashlib

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from core.forecasting_engine import (
    prepare_forecast_history,
    assess_forecast_readiness
)

from core.scenario_engine import (
    get_default_scenarios,
    generate_scenario_forecasts,
    calculate_scenario_comparison,
    generate_sensitivity_matrix,
    calculate_break_even_analysis,
    calculate_reverse_stress_test,
    generate_scenario_assumption_table,
    generate_scenario_controls
)

from components.executive_dashboard import (
    format_currency,
    format_percentage,
    style_chart
)

from components.ui import render_section
from core.export_security import secure_csv_export


# ==========================================
# VISUAL CONFIGURATION
# ==========================================

TEAL = "#2DD4BF"
BLUE = "#60A5FA"
RED = "#F87171"
PURPLE = "#A78BFA"
AMBER = "#F59E0B"
MUTED = "#94A3B8"

SCENARIO_COLOURS = {
    "Base Case": BLUE,
    "Bull Case": TEAL,
    "Bear Case": RED,
    "Custom Case": PURPLE
}

DRIVER_LABELS = {
    "revenue_growth": "Monthly Revenue Growth",
    "gross_margin": "Gross Margin",
    "opex_growth": "Monthly OPEX Growth",
    "tax_rate": "Effective Tax Rate"
}

DRIVER_LIMITS = {
    "revenue_growth": (-99.0, 100.0),
    "gross_margin": (0.0, 100.0),
    "opex_growth": (-99.0, 100.0),
    "tax_rate": (0.0, 100.0)
}

FINANCIAL_METRICS = [
    "Revenue",
    "Gross Profit",
    "EBITDA",
    "EBIT",
    "Net Profit"
]


# ==========================================
# DATASET FINGERPRINT
# ==========================================

def scenario_dataset_signature(df):

    values = pd.util.hash_pandas_object(
        df,
        index=True
    ).to_numpy().tobytes()

    return hashlib.sha256(
        values
    ).hexdigest()


# ==========================================
# SCENARIO ASSUMPTION INPUTS
# ==========================================

def render_scenario_inputs(
    name,
    defaults,
    signature
):

    st.markdown(f"**{name}**")

    assumptions = {}

    for driver, label in DRIVER_LABELS.items():

        lower, upper = DRIVER_LIMITS[driver]

        assumptions[driver] = st.number_input(
            f"{label} (%)",
            min_value=lower,
            max_value=upper,
            value=float(defaults[driver]),
            step=0.5,
            key=(
                f"scenario_{signature}_"
                f"{name}_{driver}"
            )
        )

    return assumptions


# ==========================================
# SCENARIO COMPARISON CHART
# ==========================================

def create_scenario_comparison_chart(
    comparison,
    metric,
    currency
):

    fig = go.Figure()

    for _, row in comparison.iterrows():

        name = row["Scenario"]

        fig.add_trace(
            go.Bar(
                x=[name],
                y=[row[metric]],
                name=name,
                marker_color=SCENARIO_COLOURS.get(
                    name,
                    MUTED
                ),
                text=[
                    format_currency(
                        row[metric],
                        currency
                    )
                ],
                textposition="outside",
                cliponaxis=False
            )
        )

    fig.update_layout(
        showlegend=False,
        yaxis_title=currency
    )

    return style_chart(
        fig,
        height=400
    )


# ==========================================
# MONTHLY SCENARIO PERFORMANCE
# ==========================================

def create_scenario_trend_chart(
    forecasts,
    metric,
    currency
):

    fig = go.Figure()

    for name, group in forecasts.groupby(
        "Scenario",
        sort=False
    ):

        group = group.sort_values("Period")

        fig.add_trace(
            go.Scatter(
                x=group["Period"],
                y=group[metric],
                name=name,
                mode="lines+markers",
                line=dict(
                    color=SCENARIO_COLOURS.get(
                        name,
                        MUTED
                    ),
                    width=3
                ),
                hovertemplate=(
                    "%{x}<br>"
                    + currency
                    + " %{y:,.2f}"
                    + "<extra></extra>"
                )
            )
        )

    fig.add_hline(
        y=0,
        line_dash="dot",
        line_color=MUTED
    )

    fig.update_layout(
        yaxis_title=currency,
        hovermode="x unified"
    )

    return style_chart(
        fig,
        height=430
    )


# ==========================================
# SENSITIVITY HEATMAP
# ==========================================

def create_sensitivity_heatmap(
    matrix,
    x_driver,
    y_driver,
    metric,
    currency
):

    values = matrix.to_numpy(dtype=float)

    maximum = max(
        float(np.abs(values).max()),
        1.0
    )

    fig = go.Figure(
        go.Heatmap(
            x=[
                f"{value:.2f}%"
                for value in matrix.columns
            ],
            y=[
                f"{value:.2f}%"
                for value in matrix.index
            ],
            z=values,
            zmin=-maximum,
            zmax=maximum,
            zmid=0,
            colorscale=[
                [0.0, "#B91C1C"],
                [0.5, "#243449"],
                [1.0, "#0D9488"]
            ],
            texttemplate="%{z:,.0f}",
            textfont=dict(size=11),
            colorbar=dict(
                title=currency
            ),
            hovertemplate=(
                DRIVER_LABELS[x_driver]
                + ": %{x}<br>"
                + DRIVER_LABELS[y_driver]
                + ": %{y}<br>"
                + metric
                + ": "
                + currency
                + " %{z:,.2f}"
                + "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        xaxis_title=DRIVER_LABELS[x_driver],
        yaxis_title=DRIVER_LABELS[y_driver]
    )

    fig.update_xaxes(type="category")
    fig.update_yaxes(type="category")

    return style_chart(
        fig,
        height=470
    )


# ==========================================
# BREAK-EVEN CHART
# ==========================================

def create_break_even_chart(
    analysis,
    currency
):

    fig = go.Figure()

    series = {
        "Projected Revenue": TEAL,
        "EBITDA Break-Even Revenue": BLUE,
        "EBIT Break-Even Revenue": PURPLE,
        "EBT Break-Even Revenue": AMBER
    }

    for metric, colour in series.items():

        fig.add_trace(
            go.Scatter(
                x=analysis["Period"],
                y=analysis[metric],
                name=metric,
                mode="lines+markers",
                line=dict(
                    color=colour,
                    width=3,
                    dash=(
                        "solid"
                        if metric == "Projected Revenue"
                        else "dash"
                    )
                )
            )
        )

    fig.update_layout(
        yaxis_title=currency,
        hovermode="x unified"
    )

    return style_chart(
        fig,
        height=420
    )


# ==========================================
# SCENARIO EXECUTIVE OVERVIEW
# ==========================================

def render_scenario_overview(
    forecasts,
    comparison,
    currency
):

    columns = st.columns(
        len(comparison)
    )

    for column, (_, row) in zip(
        columns,
        comparison.iterrows()
    ):

        with column:

            st.markdown(
                f"**{row['Scenario']}**"
            )

            st.metric(
                "Net Profit",
                format_currency(
                    row["Net Profit"],
                    currency
                )
            )

            st.metric(
                "Revenue",
                format_currency(
                    row["Revenue"],
                    currency
                )
            )

            st.metric(
                "EBITDA Margin",
                format_percentage(
                    row["EBITDA Margin"]
                )
            )

            st.metric(
                "Profit vs Base",
                format_currency(
                    row["Net Profit vs Base"],
                    currency
                )
            )

    metric = st.selectbox(
        "Financial Comparison Metric",
        FINANCIAL_METRICS,
        index=4,
        key="scenario_comparison_metric"
    )

    c1, c2 = st.columns(2)

    with c1:

        st.subheader(
            "Cumulative Scenario Comparison"
        )

        st.plotly_chart(
            create_scenario_comparison_chart(
                comparison,
                metric,
                currency
            ),
            use_container_width=True
        )

    with c2:

        st.subheader(
            "Monthly Scenario Performance"
        )

        st.plotly_chart(
            create_scenario_trend_chart(
                forecasts,
                metric,
                currency
            ),
            use_container_width=True
        )

    selected_columns = [
        "Scenario",
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "EBIT",
        "Net Profit",
        "Net Profit Margin",
        "Net Profit vs Base",
        "Net Profit vs Base %"
    ]

    st.dataframe(
        comparison[selected_columns].round(2),
        hide_index=True,
        use_container_width=True
    )

    best = comparison.loc[
        comparison["Net Profit"].idxmax()
    ]

    worst = comparison.loc[
        comparison["Net Profit"].idxmin()
    ]

    spread = (
        best["Net Profit"]
        - worst["Net Profit"]
    )

    st.markdown(
        "**Scenario exposure:** "
        f"The difference between the highest "
        f"and lowest projected net profit is "
        f"{format_currency(spread, currency)}."
    )

    st.caption(
        "Scenario labels do not guarantee "
        "relative performance. Results depend "
        "on the selected assumptions."
    )


# ==========================================
# SENSITIVITY INTELLIGENCE LAB
# ==========================================

def render_sensitivity_lab(
    df,
    scenarios,
    horizon,
    currency,
    signature
):

    render_section(
        "Financial Sensitivity Intelligence",
        "Evaluate combinations of financial "
        "drivers while holding other "
        "assumptions constant."
    )

    base = scenarios["Base Case"]

    c1, c2 = st.columns(2)

    x_driver = c1.selectbox(
        "Horizontal Financial Driver",
        list(DRIVER_LABELS),
        format_func=lambda value: (
            DRIVER_LABELS[value]
        ),
        key="scenario_sensitivity_x"
    )

    available_y = [
        driver
        for driver in DRIVER_LABELS
        if driver != x_driver
    ]

    y_driver = c2.selectbox(
        "Vertical Financial Driver",
        available_y,
        format_func=lambda value: (
            DRIVER_LABELS[value]
        ),
        key="scenario_sensitivity_y"
    )

    with st.form("scenario_sensitivity_form"):

        c1, c2 = st.columns(2)

        x_spread = c1.number_input(
            "Horizontal Range (+/- pp)",
            min_value=1.0,
            max_value=50.0,
            value=15.0,
            step=1.0
        )

        y_spread = c2.number_input(
            "Vertical Range (+/- pp)",
            min_value=1.0,
            max_value=50.0,
            value=10.0,
            step=1.0
        )

        c1, c2 = st.columns(2)

        points = c1.selectbox(
            "Grid Resolution",
            [5, 7, 9],
            index=0,
            format_func=lambda value: (
                f"{value} x {value}"
            )
        )

        metric = c2.selectbox(
            "Sensitivity Output",
            FINANCIAL_METRICS,
            index=4
        )

        submitted = st.form_submit_button(
            "Run Financial Sensitivity Analysis",
            type="primary",
            use_container_width=True
        )

    settings = (
        signature,
        tuple(sorted(base.items())),
        horizon,
        x_driver,
        y_driver,
        x_spread,
        y_spread,
        points,
        metric
    )

    if submitted:

        st.session_state.pop(
            "scenario_sensitivity_result",
            None
        )

        x_lower, x_upper = DRIVER_LIMITS[
            x_driver
        ]

        y_lower, y_upper = DRIVER_LIMITS[
            y_driver
        ]

        x_values = np.linspace(
            max(
                x_lower,
                base[x_driver] - x_spread
            ),
            min(
                x_upper,
                base[x_driver] + x_spread
            ),
            points
        )

        y_values = np.linspace(
            max(
                y_lower,
                base[y_driver] - y_spread
            ),
            min(
                y_upper,
                base[y_driver] + y_spread
            ),
            points
        )

        x_values = sorted(
            set(
                np.round(x_values, 4).tolist()
                + [base[x_driver]]
            )
        )

        y_values = sorted(
            set(
                np.round(y_values, 4).tolist()
                + [base[y_driver]]
            )
        )

        try:

            with st.spinner(
                "Calculating financial simulations..."
            ):

                matrix = generate_sensitivity_matrix(
                    df=df,
                    base_assumptions=base,
                    x_driver=x_driver,
                    x_values=x_values,
                    y_driver=y_driver,
                    y_values=y_values,
                    metric=metric,
                    horizon=horizon
                )

            st.session_state[
                "scenario_sensitivity_result"
            ] = {
                "settings": settings,
                "matrix": matrix
            }

        except ValueError as error:

            st.error(str(error))

    result = st.session_state.get(
        "scenario_sensitivity_result"
    )

    if (
        result is None
        or result["settings"] != settings
    ):

        st.info(
            "Run sensitivity analysis using "
            "the current assumptions."
        )

        return

    matrix = result["matrix"]

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Financial Simulations",
        matrix.size
    )

    c2.metric(
        "Lowest Outcome",
        format_currency(
            matrix.min().min(),
            currency
        )
    )

    c3.metric(
        "Highest Outcome",
        format_currency(
            matrix.max().max(),
            currency
        )
    )

    st.plotly_chart(
        create_sensitivity_heatmap(
            matrix,
            x_driver,
            y_driver,
            metric,
            currency
        ),
        use_container_width=True
    )

    if metric == "Net Profit":

        loss_count = int(
            (matrix < 0).sum().sum()
        )

        st.metric(
            "Loss-Making Combinations",
            f"{loss_count} / {matrix.size}"
        )

        st.caption(
            "The proportion of loss-making "
            "combinations is not a probability "
            "of financial loss."
        )

    st.dataframe(
        matrix.round(2),
        use_container_width=True
    )

    st.download_button(
        "Download Sensitivity Matrix",
        data=secure_csv_export(matrix, index=True),
        file_name="scenario_sensitivity.csv",
        mime="text/csv",
        use_container_width=True
    )


# ==========================================
# BREAK-EVEN INTELLIGENCE
# ==========================================

def render_break_even_lab(
    forecasts,
    scenarios,
    currency
):

    render_section(
        "Break-Even Financial Intelligence",
        "Identify the minimum revenue "
        "required to cover projected costs."
    )

    selected = st.selectbox(
        "Break-Even Scenario",
        list(scenarios),
        key="scenario_break_even_selection"
    )

    forecast = forecasts.loc[
        forecasts["Scenario"].eq(selected)
    ].copy()

    try:

        analysis = calculate_break_even_analysis(
            forecast=forecast,
            assumptions=scenarios[selected]
        )

    except ValueError as error:

        st.warning(str(error))

        return

    latest = analysis.iloc[-1]

    st.caption(
        f"Final projected month: "
        f"{latest['Period']}"
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Projected Revenue",
        format_currency(
            latest["Projected Revenue"],
            currency
        )
    )

    c2.metric(
        "EBT Break-Even Revenue",
        format_currency(
            latest["EBT Break-Even Revenue"],
            currency
        )
    )

    c3.metric(
        "Revenue Safety Margin",
        format_percentage(
            latest["Revenue Safety Margin %"]
        )
    )

    st.plotly_chart(
        create_break_even_chart(
            analysis,
            currency
        ),
        use_container_width=True
    )

    below = int(
        analysis["Status"]
        .eq("Below Break-Even")
        .sum()
    )

    if below:

        st.warning(
            f"{below} projected months are "
            "below the EBT break-even threshold."
        )

    else:

        st.success(
            "No projected months fall below "
            "the EBT break-even threshold."
        )

    st.dataframe(
        analysis.round(2),
        hide_index=True,
        use_container_width=True
    )

    st.download_button(
        "Download Break-Even Analysis",
        data=secure_csv_export(analysis, index=False),
        file_name="scenario_break_even.csv",
        mime="text/csv",
        use_container_width=True
    )

    st.caption(
        "Break-even analysis assumes a constant "
        "gross margin and treats other projected "
        "costs as fixed relative to revenue. "
        "This is not a cash-flow break-even model."
    )


# ==========================================
# REVERSE STRESS TESTING LAB
# ==========================================

def render_reverse_stress_lab(
    df,
    scenarios,
    horizon,
    currency,
    signature
):

    render_section(
        "Reverse Stress Testing",
        "Identify the monthly revenue growth "
        "threshold at which cumulative "
        "net profit reaches zero."
    )

    selected = st.selectbox(
        "Stress Testing Scenario",
        list(scenarios),
        key="scenario_stress_selection"
    )

    assumptions = scenarios[selected]

    with st.form("scenario_stress_form"):

        c1, c2 = st.columns(2)

        lower = c1.number_input(
            "Lower Growth Boundary (%)",
            min_value=-99.0,
            max_value=99.0,
            value=-50.0,
            step=1.0
        )

        upper = c2.number_input(
            "Upper Growth Boundary (%)",
            min_value=-98.0,
            max_value=100.0,
            value=50.0,
            step=1.0
        )

        submitted = st.form_submit_button(
            "Run Reverse Stress Test",
            type="primary",
            use_container_width=True
        )

    settings = (
        signature,
        selected,
        tuple(sorted(assumptions.items())),
        horizon,
        lower,
        upper
    )

    if submitted:

        st.session_state.pop(
            "scenario_stress_result",
            None
        )

        try:

            with st.spinner(
                "Calculating profitability threshold..."
            ):

                result = calculate_reverse_stress_test(
                    df=df,
                    base_assumptions=assumptions,
                    horizon=horizon,
                    lower_growth=lower,
                    upper_growth=upper
                )

            st.session_state[
                "scenario_stress_result"
            ] = {
                "settings": settings,
                "result": result
            }

        except ValueError as error:

            st.error(str(error))

    saved = st.session_state.get(
        "scenario_stress_result"
    )

    if (
        saved is None
        or saved["settings"] != settings
    ):

        st.info(
            "Run the stress test using "
            "the current assumptions."
        )

        return

    result = saved["result"]

    threshold = result[
        "Break-Even Growth %"
    ]

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Selected Revenue Growth",
        format_percentage(
            result["Base Revenue Growth %"]
        )
    )

    c2.metric(
        "Break-Even Growth",
        format_percentage(threshold)
    )

    headroom = result[
        "Growth Headroom (pp)"
    ]

    c3.metric(
        "Growth Headroom",
        (
            f"{headroom:.2f} pp"
            if np.isfinite(headroom)
            else "N/A"
        )
    )

    st.metric(
        "Selected Scenario Net Profit",
        format_currency(
            result["Base Net Profit"],
            currency
        )
    )

    if np.isfinite(threshold):

        if headroom > 0:

            st.success(
                f"Monthly revenue growth can "
                f"decline by approximately "
                f"{headroom:.2f} percentage points "
                "before cumulative profitability "
                "reaches zero."
            )

        elif headroom < 0:

            st.warning(
                f"Monthly revenue growth must "
                f"improve by approximately "
                f"{abs(headroom):.2f} percentage "
                "points to reach cumulative "
                "break-even."
            )

        else:

            st.info(
                "The selected growth assumption "
                "is at the calculated threshold."
            )

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=[
                    lower,
                    upper
                ],
                y=[0, 0],
                mode="lines",
                line=dict(
                    color=MUTED,
                    width=4
                ),
                showlegend=False,
                hoverinfo="skip"
            )
        )

        fig.add_trace(
            go.Scatter(
                x=[threshold],
                y=[0],
                mode="markers+text",
                text=["Break-Even"],
                textposition="top center",
                marker=dict(
                    color=AMBER,
                    size=15
                ),
                name="Break-Even"
            )
        )

        fig.add_trace(
            go.Scatter(
                x=[
                    result[
                        "Base Revenue Growth %"
                    ]
                ],
                y=[0],
                mode="markers+text",
                text=["Selected Growth"],
                textposition="bottom center",
                marker=dict(
                    color=TEAL,
                    size=15
                ),
                name="Selected Growth"
            )
        )

        fig.update_layout(
            xaxis_title="Monthly Revenue Growth (%)",
            showlegend=False
        )

        fig.update_yaxes(
            visible=False,
            range=[-1, 1]
        )

        st.plotly_chart(
            style_chart(fig, height=220),
            use_container_width=True
        )

    else:

        st.warning(
            result["Status"]
        )

    result_table = pd.DataFrame(
        list(result.items()),
        columns=["Stress Test Metric", "Value"]
    )

    st.dataframe(
        result_table.astype(str),
        hide_index=True,
        use_container_width=True
    )

    st.download_button(
        "Download Reverse Stress Test",
        data=secure_csv_export(result_table, index=False),
        file_name="scenario_reverse_stress.csv",
        mime="text/csv",
        use_container_width=True
    )

    st.caption(
        "This test measures cumulative accounting "
        "profitability. It does not assess liquidity, "
        "debt covenants or insolvency risk."
    )


# ==========================================
# SCENARIO REPORT CENTRE
# ==========================================

def render_scenario_reports(
    forecasts,
    comparison,
    scenarios
):

    render_section(
        "Scenario Financial Controls",
        "Verify scenario consistency and "
        "financial reconciliation."
    )

    controls = generate_scenario_controls(
        forecasts
    )

    c1, c2 = st.columns(2)

    c1.metric(
        "Passed Controls",
        int(
            controls["Status"]
            .eq("PASS")
            .sum()
        )
    )

    c2.metric(
        "Failed Controls",
        int(
            controls["Status"]
            .eq("FAIL")
            .sum()
        )
    )

    for _, row in controls.iterrows():

        message = (
            f"**{row['Control']}** — "
            f"{row['Details']}"
        )

        if row["Status"] == "PASS":

            st.success(message)

        else:

            st.error(message)

    render_section(
        "Scenario Report Centre",
        "Export financial scenarios and "
        "their underlying assumptions."
    )

    assumption_table = (
        generate_scenario_assumption_table(
            scenarios
        )
    )

    st.dataframe(
        assumption_table,
        hide_index=True,
        use_container_width=True
    )

    with st.expander(
        "Complete Monthly Scenario Projections"
    ):

        st.dataframe(
            forecasts.round(2),
            hide_index=True,
            use_container_width=True
        )

    exports = {
        "Scenario Comparison": comparison,
        "Monthly Scenario Forecasts": forecasts,
        "Scenario Assumptions": assumption_table,
        "Scenario Financial Controls": controls
    }

    c1, c2 = st.columns(2)

    for index, (name, table) in enumerate(
        exports.items()
    ):

        column = c1 if index % 2 == 0 else c2

        column.download_button(
            f"Download {name}",
            data=secure_csv_export(table, index=False),
            file_name=(
                name.lower().replace(" ", "_")
                + ".csv"
            ),
            mime="text/csv",
            use_container_width=True
        )


# ==========================================
# MAIN SCENARIO DASHBOARD
# ==========================================

def render_scenario_dashboard(
    df,
    company,
    industry,
    currency
):

    if df is None or df.empty:

        st.warning(
            "Upload, validate and approve your "
            "financial dataset in Financial Data "
            "Centre before running scenarios."
        )

        return

    try:

        readiness = assess_forecast_readiness(df)

        history = prepare_forecast_history(df)

    except ValueError as error:

        st.error(str(error))

        return

    if not readiness["Driver-Based Available"]:

        st.warning(
            "The financial dataset does not "
            "support driver-based scenarios."
        )

        return

    signature = scenario_dataset_signature(df)

    if st.session_state.get(
        "scenario_active_signature"
    ) != signature:

        st.session_state.pop(
            "scenario_sensitivity_result",
            None
        )

        st.session_state.pop(
            "scenario_stress_result",
            None
        )

        st.session_state[
            "scenario_active_signature"
        ] = signature

    render_section(
        "01 — Strategic Planning Baseline",
        f"{company} | {industry} | {currency}"
    )

    latest = history.iloc[-1]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Latest Financial Period",
        str(latest["Period"])
    )

    c2.metric(
        "Monthly Revenue",
        format_currency(
            latest["Revenue"],
            currency
        )
    )

    c3.metric(
        "Monthly EBITDA",
        format_currency(
            latest["EBITDA"],
            currency
        )
    )

    c4.metric(
        "Monthly Net Profit",
        format_currency(
            latest["Net Profit"],
            currency
        )
    )

    for warning in readiness["Warnings"]:

        st.warning(warning)

    render_section(
        "02 — Scenario Configuration",
        "Configure financial assumptions "
        "for alternative business outcomes."
    )

    horizon = st.selectbox(
        "Scenario Planning Horizon",
        [3, 6, 12],
        index=1,
        format_func=lambda value: (
            f"{value} Months"
        ),
        key="scenario_planning_horizon"
    )

    include_custom = st.checkbox(
        "Enable Custom Scenario",
        key="scenario_enable_custom"
    )

    defaults = get_default_scenarios()

    if include_custom:

        defaults["Custom Case"] = (
            defaults["Base Case"].copy()
        )

    with st.expander(
        "Configure Financial Assumptions",
        expanded=True
    ):

        columns = st.columns(
            len(defaults)
        )

        scenarios = {}

        for column, (name, assumptions) in zip(
            columns,
            defaults.items()
        ):

            with column:

                scenarios[name] = (
                    render_scenario_inputs(
                        name,
                        assumptions,
                        signature[:12]
                    )
                )

    st.caption(
        "Revenue and OPEX growth rates compound "
        "monthly. Default assumptions are illustrative "
        "and are not calibrated company predictions."
    )

    try:

        forecasts = generate_scenario_forecasts(
            df=df,
            scenarios=scenarios,
            horizon=horizon
        )

        comparison = (
            calculate_scenario_comparison(
                forecasts
            )
        )

    except ValueError as error:

        st.error(str(error))

        return

    tabs = st.tabs([
        "Scenario Comparison",
        "Sensitivity Analysis",
        "Break-Even Intelligence",
        "Reverse Stress Testing",
        "Controls & Reports"
    ])

    with tabs[0]:

        render_scenario_overview(
            forecasts,
            comparison,
            currency
        )

    with tabs[1]:

        render_sensitivity_lab(
            df,
            scenarios,
            horizon,
            currency,
            signature
        )

    with tabs[2]:

        render_break_even_lab(
            forecasts,
            scenarios,
            currency
        )

    with tabs[3]:

        render_reverse_stress_lab(
            df,
            scenarios,
            horizon,
            currency,
            signature
        )

    with tabs[4]:

        render_scenario_reports(
            forecasts,
            comparison,
            scenarios
        )

    st.caption(
        "All scenario results are conditional "
        "financial simulations. No scenario "
        "probabilities or foreign exchange "
        "conversions are applied."
    )
