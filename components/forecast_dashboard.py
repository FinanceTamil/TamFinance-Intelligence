
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from core.forecasting_engine import (
    assess_forecast_readiness,
    prepare_forecast_history,
    generate_financial_forecast,
    calculate_forecast_summary,
    combine_actual_and_forecast,
    generate_forecast_controls
)

from core.forecast_validation import (
    assess_backtest_readiness,
    estimate_historical_assumptions,
    compare_forecast_models,
    rank_forecast_models,
    recommend_forecast_model,
    generate_backtest_controls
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
PURPLE = "#A78BFA"
AMBER = "#F59E0B"
RED = "#F87171"
MUTED = "#94A3B8"

METRIC_COLOURS = {
    "Revenue": TEAL,
    "Gross Profit": BLUE,
    "EBITDA": PURPLE,
    "EBIT": AMBER,
    "Net Profit": "#34D399"
}


# ==========================================
# HISTORICAL AND FORECAST CHART
# ==========================================

def create_forecast_chart(
    combined,
    currency,
    metrics
):

    fig = go.Figure()

    actual = combined.loc[
        combined["Data Type"].eq("Actual")
    ]

    forecast = combined.loc[
        combined["Data Type"].eq("Forecast")
    ]

    for metric in metrics:

        colour = METRIC_COLOURS.get(
            metric,
            TEAL
        )

        fig.add_trace(
            go.Scatter(
                x=actual["Period"],
                y=actual[metric],
                name=f"{metric} - Actual",
                mode="lines+markers",
                line=dict(
                    color=colour,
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

        bridge = pd.concat(
            [
                actual.tail(1),
                forecast
            ],
            ignore_index=True
        )

        fig.add_trace(
            go.Scatter(
                x=bridge["Period"],
                y=bridge[metric],
                name=f"{metric} - Forecast",
                mode="lines+markers",
                line=dict(
                    color=colour,
                    width=3,
                    dash="dash"
                ),
                hovertemplate=(
                    "%{x}<br>"
                    + currency
                    + " %{y:,.2f}"
                    + "<extra></extra>"
                )
            )
        )

    fig.update_layout(
        yaxis_title=currency,
        xaxis_title=None,
        hovermode="x unified"
    )

    fig.update_xaxes(
        type="category"
    )

    return style_chart(
        fig,
        height=440
    )


# ==========================================
# PROJECTED PROFITABILITY CHART
# ==========================================

def create_forecast_margin_chart(
    forecast
):

    fig = go.Figure()

    margins = {
        "Gross Margin": TEAL,
        "EBITDA Margin": BLUE,
        "Operating Margin": PURPLE,
        "Net Profit Margin": AMBER
    }

    for metric, colour in margins.items():

        fig.add_trace(
            go.Scatter(
                x=forecast["Period"],
                y=forecast[metric],
                name=metric,
                mode="lines+markers",
                line=dict(
                    color=colour,
                    width=3
                ),
                hovertemplate=(
                    "%{x}<br>"
                    "%{y:.2f}%"
                    "<extra></extra>"
                )
            )
        )

    fig.update_layout(
        yaxis_title="Margin (%)",
        hovermode="x unified"
    )

    return style_chart(
        fig,
        height=380
    )


# ==========================================
# PROJECTED PROFIT CHART
# ==========================================

def create_forecast_profit_chart(
    forecast,
    currency
):

    colours = [
        TEAL if value >= 0 else RED
        for value in forecast["Net Profit"]
    ]

    fig = go.Figure(
        go.Bar(
            x=forecast["Period"],
            y=forecast["Net Profit"],
            marker_color=colours,
            name="Projected Net Profit",
            hovertemplate=(
                "%{x}<br>"
                + currency
                + " %{y:,.2f}"
                + "<extra></extra>"
            )
        )
    )

    fig.update_layout(
        yaxis_title=currency,
        showlegend=False
    )

    return style_chart(
        fig,
        height=380
    )


# ==========================================
# BACKTEST MODEL COMPARISON CHART
# ==========================================

def create_model_comparison_chart(
    ranking,
    ranking_metric
):

    colours = [
        TEAL if rank == 1 else BLUE
        for rank in ranking["Rank"]
    ]

    fig = go.Figure(
        go.Bar(
            x=ranking["Method"],
            y=ranking[ranking_metric],
            marker_color=colours,
            text=ranking[
                ranking_metric
            ].round(2),
            textposition="outside",
            cliponaxis=False
        )
    )

    fig.update_layout(
        yaxis_title=ranking_metric,
        showlegend=False
    )

    return style_chart(
        fig,
        height=380
    )


# ==========================================
# HISTORICAL BACKTEST PERFORMANCE
# ==========================================

def create_backtest_chart(
    results,
    metric,
    currency
):

    selected = results.loc[
        results["Financial Metric"].eq(metric)
    ].copy()

    fig = go.Figure()

    actual = (
        selected[
            ["Period", "Actual"]
        ]
        .drop_duplicates()
        .sort_values("Period")
    )

    fig.add_trace(
        go.Scatter(
            x=actual["Period"],
            y=actual["Actual"],
            name="Actual",
            mode="lines+markers",
            line=dict(
                color=TEAL,
                width=4
            )
        )
    )

    model_colours = {
        "Historical Average": BLUE,
        "Linear Trend": PURPLE,
        "Driver-Based": AMBER
    }

    for method, group in selected.groupby(
        "Method"
    ):

        group = group.sort_values(
            "Period"
        )

        fig.add_trace(
            go.Scatter(
                x=group["Period"],
                y=group["Forecast"],
                name=method,
                mode="lines+markers",
                line=dict(
                    color=model_colours.get(
                        method,
                        MUTED
                    ),
                    dash="dash",
                    width=2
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
# FORECAST CONTROL DISPLAY
# ==========================================

def render_control_results(controls):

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

    for _, row in controls.iterrows():

        message = (
            f"**{row['Control']}** — "
            f"{row['Details']}"
        )

        if row["Status"] == "PASS":

            st.success(message)

        elif row["Status"] == "REVIEW":

            st.warning(message)

        else:

            st.error(message)


# ==========================================
# FORECAST MANAGEMENT COMMENTARY
# ==========================================

def render_forecast_commentary(
    history,
    forecast,
    summary,
    currency
):

    latest_actual = history.iloc[-1]

    latest_forecast = forecast.iloc[-1]

    historical_revenue = float(
        latest_actual["Revenue"]
    )

    future_revenue = float(
        latest_forecast["Revenue"]
    )

    if historical_revenue > 0:

        growth = (
            future_revenue
            / historical_revenue
            - 1
        ) * 100

        st.markdown(
            "**Revenue outlook:** "
            f"Final-month projected revenue is "
            f"{format_currency(future_revenue, currency)}, "
            f"representing a {growth:+.2f}% change "
            "from the latest historical month."
        )

    else:

        st.markdown(
            "**Revenue outlook:** "
            "Percentage growth is unavailable "
            "because the historical revenue "
            "baseline is not positive."
        )

    st.markdown(
        "**Profitability outlook:** "
        f"Projected cumulative EBITDA is "
        f"{format_currency(summary['EBITDA'], currency)}, "
        "with an aggregate EBITDA margin of "
        f"{format_percentage(summary['EBITDA Margin'])}."
    )

    st.markdown(
        "**Net earnings outlook:** "
        f"Projected cumulative net profit is "
        f"{format_currency(summary['Net Profit'], currency)} "
        f"across {summary['Forecast Months']} months."
    )

    loss_months = summary[
        "Loss-Making Months"
    ]

    if loss_months > 0:

        st.warning(
            f"{loss_months} forecast months "
            "are projected to be loss-making."
        )

    else:

        st.success(
            "No loss-making months under "
            "the selected forecasting assumptions."
        )

    st.caption(
        "Commentary is generated deterministically "
        "from the forecast calculations. It is not "
        "an independently validated AI prediction."
    )


# ==========================================
# BACKTESTING LABORATORY
# ==========================================

def render_backtesting_lab(
    df,
    currency
):

    render_section(
        "Historical Model Intelligence",
        "Evaluate forecasting methods using "
        "historical out-of-sample observations."
    )

    readiness = assess_backtest_readiness(
        df
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Historical Months",
        readiness["Historical Months"]
    )

    c2.metric(
        "Minimum Required",
        readiness["Required Months"]
    )

    c3.metric(
        "Available Test Months",
        readiness["Available Test Months"]
    )

    if not readiness[
        "Ready for Backtesting"
    ]:

        st.warning(
            "Historical data is insufficient "
            "or incomplete for backtesting."
        )

        for warning in readiness["Warnings"]:

            st.caption(warning)

        return

    for warning in readiness["Warnings"]:

        st.warning(warning)

    max_training = (
        readiness["Historical Months"] - 3
    )

    with st.form("forecast_backtest_form"):

        c1, c2 = st.columns(2)

        training_months = c1.number_input(
            "Initial Training Months",
            min_value=6,
            max_value=max_training,
            value=6,
            step=1
        )

        lookback = c2.number_input(
            "Model Lookback Months",
            min_value=2,
            max_value=12,
            value=3,
            step=1
        )

        run_backtest = st.form_submit_button(
            "Run Historical Model Comparison",
            type="primary",
            use_container_width=True
        )

    # Include dataset contents in the cache key
    # to prevent reuse across different datasets.

    fingerprint = pd.util.hash_pandas_object(
        df[
            [
                "date",
                "account",
                "amount",
                "category",
                "department"
            ]
        ],
        index=True
    ).to_numpy().tobytes()

    import hashlib

    signature = hashlib.sha256(
        fingerprint
    ).hexdigest()

    if st.session_state.get(
        "forecast_backtest_signature"
    ) != signature:

        st.session_state[
            "forecast_backtest_result"
        ] = None

        st.session_state[
            "forecast_backtest_signature"
        ] = signature

    if run_backtest:

        st.session_state[
            "forecast_backtest_result"
        ] = None

        try:

            with st.spinner(
                "Evaluating historical models..."
            ):

                result = compare_forecast_models(
                    df=df,
                    training_months=int(
                        training_months
                    ),
                    lookback=int(lookback)
                )

            st.session_state[
                "forecast_backtest_result"
            ] = result

            st.session_state[
                "forecast_backtest_settings"
            ] = (
                int(training_months),
                int(lookback)
            )

        except ValueError as error:

            st.error(str(error))

    result = st.session_state.get(
        "forecast_backtest_result"
    )

    if result is None:

        st.info(
            "Run the model comparison to "
            "evaluate historical forecast accuracy."
        )

        return

    saved_settings = st.session_state.get(
        "forecast_backtest_settings"
    )

    current_settings = (
        int(training_months),
        int(lookback)
    )

    if saved_settings != current_settings:

        st.warning(
            "Backtest settings have changed. "
            "Run the comparison again."
        )

        return

    accuracy = result["Accuracy Summary"]

    observations = result["Backtest Results"]

    unavailable = result["Unavailable Models"]

    if not unavailable.empty:

        st.warning(
            "Some models could not complete "
            "the historical comparison."
        )

        st.dataframe(
            unavailable,
            hide_index=True,
            use_container_width=True
        )

    c1, c2 = st.columns(2)

    metric = c1.selectbox(
        "Financial Metric",
        [
            "Revenue",
            "Gross Profit",
            "EBITDA",
            "EBIT",
            "Net Profit"
        ],
        key="forecast_ranking_financial_metric"
    )

    ranking_metric = c2.selectbox(
        "Model Ranking Metric",
        [
            "WAPE %",
            "MAE",
            "RMSE",
            "MAPE %"
        ],
        key="forecast_ranking_error_metric"
    )

    ranking = rank_forecast_models(
        accuracy,
        financial_metric=metric,
        ranking_metric=ranking_metric
    )

    recommendation = recommend_forecast_model(
        accuracy,
        financial_metric=metric,
        ranking_metric=ranking_metric
    )

    recommended = recommendation[
        "Recommended Model"
    ]

    if recommended is not None:

        st.success(
            f"Best observed historical model "
            f"for {metric}: {recommended}"
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Historical Model",
            recommended
        )

        c2.metric(
            ranking_metric,
            f"{recommendation['Accuracy Score']:,.2f}"
        )

        c3.metric(
            "Test Observations",
            recommendation["Observations"]
        )

    else:

        st.info(
            recommendation["Reason"]
        )

    st.caption(
        "Historical model rankings do not "
        "guarantee future forecast accuracy. "
        "Backtesting evaluates one-month-ahead "
        "predictions, not the full forecast horizon."
    )

    if not ranking.empty:

        st.plotly_chart(
            create_model_comparison_chart(
                ranking,
                ranking_metric
            ),
            use_container_width=True
        )

        st.dataframe(
            ranking.round(4),
            hide_index=True,
            use_container_width=True
        )

    st.subheader(
        "Actual vs Historical Predictions"
    )

    st.plotly_chart(
        create_backtest_chart(
            observations,
            metric,
            currency
        ),
        use_container_width=True
    )

    with st.expander(
        "Complete Model Accuracy Results"
    ):

        st.dataframe(
            accuracy.round(4),
            hide_index=True,
            use_container_width=True
        )

    with st.expander(
        "Historical Backtest Observations"
    ):

        st.dataframe(
            observations.round(4),
            hide_index=True,
            use_container_width=True
        )

    with st.expander(
        "Backtesting Financial Controls"
    ):

        controls = generate_backtest_controls(
            observations
        )

        render_control_results(
            controls
        )

    c1, c2 = st.columns(2)

    c1.download_button(
        "Download Model Accuracy",
        data=secure_csv_export(accuracy, index=False),
        file_name="forecast_model_accuracy.csv",
        mime="text/csv",
        use_container_width=True
    )

    c2.download_button(
        "Download Backtest Observations",
        data=secure_csv_export(observations, index=False),
        file_name="forecast_backtest_results.csv",
        mime="text/csv",
        use_container_width=True
    )


# ==========================================
# MAIN FORECAST DASHBOARD
# ==========================================

def render_forecast_dashboard(
    df,
    company,
    industry,
    currency
):

    if df is None or df.empty:

        st.warning(
            "Upload, validate and approve your "
            "financial dataset in Financial Data "
            "Centre before generating forecasts."
        )

        return

    try:

        readiness = assess_forecast_readiness(
            df
        )

        history = prepare_forecast_history(
            df
        )

    except ValueError as error:

        st.error(str(error))

        return

    render_section(
        "01 — Historical Financial Intelligence",
        "Review the financial baseline and "
        "forecast model availability."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Historical Months",
        readiness["Historical Months"]
    )

    c2.metric(
        "Latest Reporting Month",
        readiness["Latest Period"]
    )

    c3.metric(
        "Latest Monthly Revenue",
        format_currency(
            history.iloc[-1]["Revenue"],
            currency
        )
    )

    c4.metric(
        "Latest Monthly EBITDA",
        format_currency(
            history.iloc[-1]["EBITDA"],
            currency
        )
    )

    for warning in readiness["Warnings"]:

        st.warning(warning)

    forecast_tab, backtest_tab = st.tabs(
        [
            "Financial Forecasting",
            "Model Intelligence & Backtesting"
        ]
    )

    with forecast_tab:

        render_section(
            "02 — Forecast Configuration",
            "Select a forecasting methodology "
            "and planning horizon."
        )

        methods = []

        if readiness[
            "Driver-Based Available"
        ]:

            methods.append(
                "Driver-Based"
            )

        if readiness[
            "Historical Average Available"
        ]:

            methods.append(
                "Historical Average"
            )

        if readiness[
            "Linear Trend Available"
        ]:

            methods.append(
                "Linear Trend"
            )

        if not methods:

            st.error(
                "No forecasting methods are "
                "available for this dataset."
            )

        else:

            c1, c2 = st.columns(2)

            method = c1.selectbox(
                "Forecasting Method",
                methods,
                key="forecast_selected_method"
            )

            horizon = c2.selectbox(
                "Forecast Horizon",
                [3, 6, 12],
                index=1,
                format_func=lambda value: (
                    f"{value} Months"
                ),
                key="forecast_selected_horizon"
            )

            assumptions = None

            lookback = 3

            if method == "Driver-Based":

                st.subheader(
                    "Financial Driver Assumptions"
                )

                assumption_source = st.radio(
                    "Assumption Source",
                    [
                        "Custom Management Assumptions",
                        "Historical Driver Estimates"
                    ],
                    horizontal=True,
                    key="forecast_assumption_source"
                )

                if assumption_source == (
                    "Historical Driver Estimates"
                ):

                    try:

                        assumptions = (
                            estimate_historical_assumptions(
                                history,
                                lookback=3
                            )
                        )

                        st.caption(
                            "Estimates are derived from "
                            "recent historical financial "
                            "performance."
                        )

                    except ValueError as error:

                        st.error(str(error))

                        assumptions = None

                else:

                    c1, c2 = st.columns(2)

                    revenue_growth = c1.number_input(
                        "Monthly Revenue Growth (%)",
                        min_value=-99.0,
                        max_value=100.0,
                        value=5.0,
                        step=0.5,
                        key="forecast_revenue_growth"
                    )

                    gross_margin = c2.number_input(
                        "Target Gross Margin (%)",
                        min_value=0.0,
                        max_value=100.0,
                        value=77.0,
                        step=0.5,
                        key="forecast_gross_margin"
                    )

                    c1, c2 = st.columns(2)

                    opex_growth = c1.number_input(
                        "Monthly OPEX Growth (%)",
                        min_value=-99.0,
                        max_value=100.0,
                        value=2.0,
                        step=0.5,
                        key="forecast_opex_growth"
                    )

                    tax_rate = c2.number_input(
                        "Effective Tax Rate (%)",
                        min_value=0.0,
                        max_value=100.0,
                        value=25.0,
                        step=0.5,
                        key="forecast_tax_rate"
                    )

                    assumptions = {
                        "revenue_growth":
                            revenue_growth,

                        "gross_margin":
                            gross_margin,

                        "opex_growth":
                            opex_growth,

                        "tax_rate":
                            tax_rate
                    }

                if assumptions is not None:

                    assumption_table = pd.DataFrame(
                        {
                            "Financial Driver": [
                                "Monthly Revenue Growth",
                                "Gross Margin",
                                "Monthly OPEX Growth",
                                "Effective Tax Rate"
                            ],
                            "Assumption (%)": [
                                assumptions[
                                    "revenue_growth"
                                ],
                                assumptions[
                                    "gross_margin"
                                ],
                                assumptions[
                                    "opex_growth"
                                ],
                                assumptions[
                                    "tax_rate"
                                ]
                            ]
                        }
                    )

                    with st.expander(
                        "Active Forecast Assumptions"
                    ):

                        st.dataframe(
                            assumption_table.round(2),
                            hide_index=True,
                            use_container_width=True
                        )

                st.caption(
                    "Depreciation, financing costs "
                    "and other income or expenses "
                    "remain at their latest historical "
                    "monthly values."
                )

            elif method == "Historical Average":

                max_lookback = min(
                    len(history),
                    12
                )

                lookback = st.number_input(
                    "Historical Lookback Months",
                    min_value=1,
                    max_value=max_lookback,
                    value=min(
                        3,
                        max_lookback
                    ),
                    step=1,
                    key="forecast_average_lookback"
                )

                st.caption(
                    "Each financial category is "
                    "projected using its recent "
                    "historical monthly average."
                )

            else:

                st.caption(
                    "Linear regression extrapolates "
                    "historical financial categories. "
                    "Projected signs and amounts "
                    "require management review."
                )

            forecast = None

            can_forecast = (
                method != "Driver-Based"
                or assumptions is not None
            )

            if can_forecast:

                try:

                    forecast = (
                        generate_financial_forecast(
                            df=df,
                            method=method,
                            horizon=int(horizon),
                            assumptions=assumptions,
                            lookback=int(lookback)
                        )
                    )

                except ValueError as error:

                    st.error(str(error))

            if forecast is not None:

                summary = (
                    calculate_forecast_summary(
                        forecast
                    )
                )

                combined = (
                    combine_actual_and_forecast(
                        df,
                        forecast
                    )
                )

                controls = (
                    generate_forecast_controls(
                        df,
                        forecast
                    )
                )

                render_section(
                    "03 — Executive Forecast",
                    f"{company} | {industry} | "
                    f"{method} | {currency}"
                )

                st.caption(
                    f"Forecast period: "
                    f"{summary['First Period']} "
                    f"to {summary['Latest Period']}"
                )

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "Forecast Revenue",
                    format_currency(
                        summary["Revenue"],
                        currency
                    )
                )

                c2.metric(
                    "Forecast Gross Profit",
                    format_currency(
                        summary["Gross Profit"],
                        currency
                    )
                )

                c3.metric(
                    "Forecast EBITDA",
                    format_currency(
                        summary["EBITDA"],
                        currency
                    )
                )

                c4.metric(
                    "Forecast Net Profit",
                    format_currency(
                        summary["Net Profit"],
                        currency
                    )
                )

                c1, c2, c3, c4 = st.columns(4)

                c1.metric(
                    "Gross Margin",
                    format_percentage(
                        summary["Gross Margin"]
                    )
                )

                c2.metric(
                    "EBITDA Margin",
                    format_percentage(
                        summary["EBITDA Margin"]
                    )
                )

                c3.metric(
                    "Net Profit Margin",
                    format_percentage(
                        summary["Net Profit Margin"]
                    )
                )

                c4.metric(
                    "Loss-Making Months",
                    summary["Loss-Making Months"]
                )

                render_section(
                    "04 — Predictive Financial Analytics",
                    "Explore historical performance "
                    "and projected financial outcomes."
                )

                metrics = st.multiselect(
                    "Financial Metrics",
                    [
                        "Revenue",
                        "Gross Profit",
                        "EBITDA",
                        "EBIT",
                        "Net Profit"
                    ],
                    default=[
                        "Revenue",
                        "EBITDA",
                        "Net Profit"
                    ],
                    key="forecast_chart_metrics"
                )

                if metrics:

                    st.plotly_chart(
                        create_forecast_chart(
                            combined,
                            currency,
                            metrics
                        ),
                        use_container_width=True
                    )

                else:

                    st.info(
                        "Select at least one "
                        "financial metric."
                    )

                c1, c2 = st.columns(2)

                with c1:

                    st.subheader(
                        "Projected Profitability"
                    )

                    st.plotly_chart(
                        create_forecast_margin_chart(
                            forecast
                        ),
                        use_container_width=True
                    )

                with c2:

                    st.subheader(
                        "Monthly Net Profit"
                    )

                    st.plotly_chart(
                        create_forecast_profit_chart(
                            forecast,
                            currency
                        ),
                        use_container_width=True
                    )

                render_section(
                    "05 — Management Intelligence",
                    "Calculation-based financial "
                    "commentary and planning insights."
                )

                render_forecast_commentary(
                    history,
                    forecast,
                    summary,
                    currency
                )

                render_section(
                    "06 — Projected Income Statement",
                    "Review the complete monthly "
                    "financial forecast."
                )

                statement = forecast.drop(
                    columns=["Method"]
                ).set_index(
                    "Period"
                ).T

                statement.index.name = (
                    "Financial Item"
                )

                st.dataframe(
                    statement.round(2),
                    use_container_width=True
                )

                render_section(
                    "07 — Forecast Financial Controls",
                    "Review reconciliation, historical "
                    "coverage and forecast plausibility."
                )

                render_control_results(
                    controls
                )

                render_section(
                    "08 — Forecast Report Centre",
                    "Export financial projections "
                    "for further analysis."
                )

                c1, c2 = st.columns(2)

                c1.download_button(
                    "Download Financial Forecast",
                    data=secure_csv_export(forecast, index=False),
                    file_name=(
                        "tamfinance_financial_forecast.csv"
                    ),
                    mime="text/csv",
                    use_container_width=True
                )

                c2.download_button(
                    "Download Actual & Forecast",
                    data=secure_csv_export(combined, index=False),
                    file_name=(
                        "tamfinance_actual_and_forecast.csv"
                    ),
                    mime="text/csv",
                    use_container_width=True
                )

                st.download_button(
                    "Download Forecast Controls",
                    data=secure_csv_export(controls, index=False),
                    file_name=(
                        "tamfinance_forecast_controls.csv"
                    ),
                    mime="text/csv",
                    use_container_width=True
                )

                st.caption(
                    "Forecasts are conditional "
                    "projections, not guaranteed "
                    "financial outcomes. No foreign "
                    "exchange conversion is applied."
                )

    with backtest_tab:

        render_backtesting_lab(
            df,
            currency
        )
