
import numpy as np
import pandas as pd

from core.financial_engine import (
    validate_engine_input,
    calculate_monthly_performance
)


# ==========================================
# RISK CONFIGURATION
# ==========================================

DEFAULT_RISK_THRESHOLDS = {
    "revenue_decline_medium": 10.0,
    "revenue_decline_high": 20.0,
    "margin_decline_medium": 5.0,
    "margin_decline_high": 10.0,
    "opex_growth_medium": 15.0,
    "opex_growth_high": 30.0,
    "concentration_medium": 60.0,
    "concentration_high": 80.0,
    "anomaly_zscore": 3.5,
    "anomaly_high_zscore": 5.0,
    "anomaly_min_history": 6,
    "anomaly_lookback": 12,
    "anomaly_min_amount": 1000.0
}

SEVERITY_WEIGHTS = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4
}

ALERT_COLUMNS = [
    "Period",
    "Risk Category",
    "Risk Indicator",
    "Severity",
    "Account",
    "Observed Value",
    "Reference Value",
    "Deviation",
    "Unit",
    "Explanation",
    "Recommended Action"
]

EXPENSE_CATEGORIES = [
    "Cost of Goods Sold",
    "Operating Expenses",
    "Depreciation & Amortisation",
    "Other Operating Expenses",
    "Finance Costs",
    "Income Tax",
    "Other Non-Operating Expenses"
]

INCOME_CATEGORIES = [
    "Revenue",
    "Other Operating Income",
    "Finance Income",
    "Other Non-Operating Income"
]


# ==========================================
# CONFIGURATION VALIDATION
# ==========================================

def get_default_risk_thresholds():

    return DEFAULT_RISK_THRESHOLDS.copy()


def validate_risk_thresholds(thresholds=None):

    config = get_default_risk_thresholds()

    if thresholds is not None:

        if not isinstance(thresholds, dict):
            raise ValueError(
                "Risk thresholds must be a dictionary."
            )

        unknown = set(thresholds) - set(config)

        if unknown:
            raise ValueError(
                f"Unknown thresholds: {sorted(unknown)}"
            )

        config.update(thresholds)

    for name, value in config.items():

        try:
            number = float(value)

        except (TypeError, ValueError):
            raise ValueError(
                f"Invalid threshold: {name}"
            )

        if not np.isfinite(number) or number <= 0:
            raise ValueError(
                f"{name} must be positive and finite."
            )

        config[name] = number

    pairs = [
        (
            "revenue_decline_medium",
            "revenue_decline_high"
        ),
        (
            "margin_decline_medium",
            "margin_decline_high"
        ),
        (
            "opex_growth_medium",
            "opex_growth_high"
        ),
        (
            "concentration_medium",
            "concentration_high"
        ),
        (
            "anomaly_zscore",
            "anomaly_high_zscore"
        )
    ]

    for medium, high in pairs:

        if config[high] < config[medium]:
            raise ValueError(
                f"{high} cannot be below {medium}."
            )

    if config["concentration_high"] > 100:
        raise ValueError(
            "Concentration cannot exceed 100%."
        )

    for field in [
        "anomaly_min_history",
        "anomaly_lookback"
    ]:

        if not config[field].is_integer():
            raise ValueError(
                f"{field} must be an integer."
            )

        config[field] = int(config[field])

    if config["anomaly_min_history"] < 3:
        raise ValueError(
            "At least three historical observations "
            "are required."
        )

    if (
        config["anomaly_lookback"]
        < config["anomaly_min_history"]
    ):
        raise ValueError(
            "Lookback cannot be shorter than "
            "the minimum history requirement."
        )

    return config


# ==========================================
# STANDARD ALERT STRUCTURE
# ==========================================

def create_risk_alert(
    period,
    category,
    indicator,
    severity,
    observed,
    reference,
    deviation,
    unit,
    explanation,
    action,
    account="Company-wide"
):

    if severity not in SEVERITY_WEIGHTS:
        raise ValueError(
            "Unsupported severity."
        )

    return {
        "Period": str(period),
        "Risk Category": category,
        "Risk Indicator": indicator,
        "Severity": severity,
        "Account": str(account),
        "Observed Value": observed,
        "Reference Value": reference,
        "Deviation": deviation,
        "Unit": unit,
        "Explanation": explanation,
        "Recommended Action": action
    }


def alerts_to_dataframe(alerts):

    return pd.DataFrame(
        alerts,
        columns=ALERT_COLUMNS
    )


def determine_severity(
    magnitude,
    high_threshold
):

    return (
        "HIGH"
        if magnitude >= high_threshold
        else "MEDIUM"
    )


# ==========================================
# MONTHLY FINANCIAL RISK MONITORING
# ==========================================

def detect_monthly_financial_risks(
    df,
    thresholds=None
):

    validate_engine_input(df)

    config = validate_risk_thresholds(
        thresholds
    )

    monthly = calculate_monthly_performance(
        df
    ).copy()

    monthly["Period"] = pd.PeriodIndex(
        monthly["Period"],
        freq="M"
    )

    monthly = monthly.sort_values(
        "Period"
    ).reset_index(drop=True)

    alerts = []

    for index, current in monthly.iterrows():

        period = current["Period"]

        # Negative net profit

        if current["Net Profit"] < 0:

            alerts.append(
                create_risk_alert(
                    period=period,
                    category="Profitability",
                    indicator="Loss-Making Period",
                    severity="HIGH",
                    observed=current["Net Profit"],
                    reference=0.0,
                    deviation=current["Net Profit"],
                    unit="Currency",
                    explanation=(
                        "Monthly net profit is negative."
                    ),
                    action=(
                        "Review revenue performance, "
                        "cost structure and exceptional "
                        "expenses."
                    )
                )
            )

        if index == 0:
            continue

        previous = monthly.iloc[index - 1]

        # Compare consecutive months only.

        if (
            period.ordinal
            - previous["Period"].ordinal
            != 1
        ):
            continue

        # Revenue deterioration

        if previous["Revenue"] > 0:

            growth = (
                (
                    current["Revenue"]
                    - previous["Revenue"]
                )
                / previous["Revenue"]
                * 100
            )

            decline = -growth

            if decline >= config[
                "revenue_decline_medium"
            ]:

                alerts.append(
                    create_risk_alert(
                        period=period,
                        category="Revenue",
                        indicator="Revenue Deterioration",
                        severity=determine_severity(
                            decline,
                            config["revenue_decline_high"]
                        ),
                        observed=current["Revenue"],
                        reference=previous["Revenue"],
                        deviation=growth,
                        unit="%",
                        explanation=(
                            f"Revenue declined by "
                            f"{decline:.2f}% month-on-month."
                        ),
                        action=(
                            "Investigate sales volume, "
                            "pricing, customer retention "
                            "and revenue recognition."
                        )
                    )
                )

        # EBITDA margin compression

        if (
            previous["Revenue"] > 0
            and current["Revenue"] > 0
            and np.isfinite(
                previous["EBITDA Margin"]
            )
            and np.isfinite(
                current["EBITDA Margin"]
            )
        ):

            change = (
                current["EBITDA Margin"]
                - previous["EBITDA Margin"]
            )

            compression = -change

            if compression >= config[
                "margin_decline_medium"
            ]:

                alerts.append(
                    create_risk_alert(
                        period=period,
                        category="Profitability",
                        indicator="EBITDA Margin Compression",
                        severity=determine_severity(
                            compression,
                            config["margin_decline_high"]
                        ),
                        observed=current["EBITDA Margin"],
                        reference=previous["EBITDA Margin"],
                        deviation=change,
                        unit="pp",
                        explanation=(
                            f"EBITDA margin declined by "
                            f"{compression:.2f} percentage "
                            "points."
                        ),
                        action=(
                            "Review gross margin, pricing "
                            "and operating expense movements."
                        )
                    )
                )

        # Operating cost escalation

        previous_cost = -previous[
            "Operating Expenses"
        ]

        current_cost = -current[
            "Operating Expenses"
        ]

        if previous_cost > 0 and current_cost >= 0:

            growth = (
                (current_cost - previous_cost)
                / previous_cost
                * 100
            )

            if growth >= config[
                "opex_growth_medium"
            ]:

                alerts.append(
                    create_risk_alert(
                        period=period,
                        category="Operating Costs",
                        indicator="Operating Cost Escalation",
                        severity=determine_severity(
                            growth,
                            config["opex_growth_high"]
                        ),
                        observed=current_cost,
                        reference=previous_cost,
                        deviation=growth,
                        unit="%",
                        explanation=(
                            f"Operating expenses increased "
                            f"by {growth:.2f}%."
                        ),
                        action=(
                            "Review departmental spending, "
                            "supplier costs and exceptional "
                            "operating expenses."
                        )
                    )
                )

    return alerts_to_dataframe(alerts)


# ==========================================
# REVENUE CONCENTRATION
# ==========================================

def detect_revenue_concentration(
    df,
    thresholds=None
):

    validate_engine_input(df)

    config = validate_risk_thresholds(
        thresholds
    )

    revenue = df.loc[
        df["category"].eq("Revenue")
    ].copy()

    if revenue.empty:
        return alerts_to_dataframe([])

    grouped = (
        revenue.groupby(
            ["period", "account"],
            as_index=False
        )["amount"]
        .sum()
    )

    alerts = []

    for period, group in grouped.groupby(
        "period"
    ):

        # Negative net account revenue can distort
        # concentration ratios.

        if group["amount"].lt(0).any():
            continue

        total = group["amount"].sum()

        if total <= 0:
            continue

        for _, row in group.iterrows():

            share = (
                row["amount"] / total * 100
            )

            if share >= config[
                "concentration_medium"
            ]:

                alerts.append(
                    create_risk_alert(
                        period=period,
                        category="Revenue",
                        indicator="Revenue Account Concentration",
                        severity=determine_severity(
                            share,
                            config["concentration_high"]
                        ),
                        observed=share,
                        reference=config[
                            "concentration_medium"
                        ],
                        deviation=(
                            share
                            - config["concentration_medium"]
                        ),
                        unit="pp",
                        account=row["account"],
                        explanation=(
                            f"This account represents "
                            f"{share:.2f}% of monthly "
                            "net revenue."
                        ),
                        action=(
                            "Review revenue diversification "
                            "and obtain customer or product "
                            "level data to assess actual "
                            "concentration exposure."
                        )
                    )
                )

    return alerts_to_dataframe(alerts)


# ==========================================
# ROBUST STATISTICAL ANOMALIES
# ==========================================

def calculate_modified_zscore(
    value,
    historical_values
):

    history = np.asarray(
        historical_values,
        dtype=float
    )

    if (
        history.ndim != 1
        or history.size == 0
        or not np.isfinite(history).all()
        or not np.isfinite(value)
    ):
        raise ValueError(
            "Invalid statistical observations."
        )

    median = float(np.median(history))

    mad = float(
        np.median(
            np.abs(history - median)
        )
    )

    difference = float(value - median)

    if mad <= 1e-9:

        if abs(difference) <= 1e-9:
            score = 0.0
        else:
            score = np.nan

    else:

        score = (
            0.67448975
            * difference
            / mad
        )

    return {
        "Median": median,
        "MAD": mad,
        "Modified Z-Score": score,
        "Absolute Deviation": abs(difference)
    }


def detect_account_anomalies(
    df,
    thresholds=None
):

    validate_engine_input(df)

    config = validate_risk_thresholds(
        thresholds
    )

    selected = df.loc[
        df["category"].isin(
            EXPENSE_CATEGORIES
            + INCOME_CATEGORIES
        )
    ].copy()

    if selected.empty:
        return alerts_to_dataframe([])

    # Convert expenses into positive cost
    # magnitudes for intuitive monitoring.

    selected["monitoring_amount"] = np.where(
        selected["category"].isin(
            EXPENSE_CATEGORIES
        ),
        -selected["amount"],
        selected["amount"]
    )

    monthly = (
        selected.groupby(
            ["account", "category", "period"],
            as_index=False
        )["monitoring_amount"]
        .sum()
    )

    monthly["period"] = pd.PeriodIndex(
        monthly["period"],
        freq="M"
    )

    alerts = []

    for (account, category), group in (
        monthly.groupby(
            ["account", "category"]
        )
    ):

        group = group.sort_values(
            "period"
        ).reset_index(drop=True)

        for index, current in group.iterrows():

            period = current["period"]

            historical = group.iloc[:index]

            # Restrict the baseline to preceding
            # calendar months.

            historical = historical.loc[
                historical["period"].ge(
                    period - config["anomaly_lookback"]
                )
            ]

            if len(historical) < config[
                "anomaly_min_history"
            ]:
                continue

            value = float(
                current["monitoring_amount"]
            )

            stats = calculate_modified_zscore(
                value,
                historical["monitoring_amount"]
            )

            score = stats["Modified Z-Score"]

            median = stats["Median"]

            difference = value - median

            if abs(difference) < config[
                "anomaly_min_amount"
            ]:
                continue

            if not np.isfinite(score):

                # A zero MAD does not support a
                # valid modified Z-score.

                if stats["MAD"] <= 1e-9:

                    alerts.append(
                        create_risk_alert(
                            period=period,
                            category="Statistical Anomaly",
                            indicator="Stable Baseline Deviation",
                            severity="MEDIUM",
                            observed=value,
                            reference=median,
                            deviation=difference,
                            unit="Currency",
                            account=account,
                            explanation=(
                                "Material deviation from "
                                "a zero-MAD historical baseline. "
                                "A statistical score cannot "
                                "be calculated reliably."
                            ),
                            action=(
                                "Investigate the account "
                                "movement and verify whether "
                                "the historical baseline "
                                "is representative."
                            )
                        )
                    )

                continue

            if abs(score) < config[
                "anomaly_zscore"
            ]:
                continue

            direction = (
                "above"
                if difference > 0
                else "below"
            )

            alerts.append(
                create_risk_alert(
                    period=period,
                    category="Statistical Anomaly",
                    indicator="Unusual Account Movement",
                    severity=determine_severity(
                        abs(score),
                        config["anomaly_high_zscore"]
                    ),
                    observed=value,
                    reference=median,
                    deviation=score,
                    unit="Modified Z-Score",
                    account=account,
                    explanation=(
                        f"Account movement is {direction} "
                        f"its historical median. "
                        f"Modified Z-score: {score:.2f}. "
                        f"Baseline observations: "
                        f"{len(historical)}."
                    ),
                    action=(
                        "Review transaction details, "
                        "seasonality, exceptional items "
                        "and classification accuracy."
                    )
                )
            )

    return alerts_to_dataframe(alerts)


# ==========================================
# FINANCIAL DATA INTEGRITY
# ==========================================

def detect_data_integrity_risks(df):

    validate_engine_input(df)

    alerts = []

    duplicate_columns = [
        "date",
        "account",
        "amount",
        "category"
    ]

    if "department" in df.columns:

        duplicate_columns.append(
            "department"
        )

    duplicates = df.loc[
        df.duplicated(
            subset=duplicate_columns,
            keep=False
        )
    ]

    for period, group in duplicates.groupby(
        "period"
    ):

        excess = int(
            group.duplicated(
                subset=duplicate_columns
            ).sum()
        )

        alerts.append(
            create_risk_alert(
                period=period,
                category="Data Integrity",
                indicator="Potential Duplicate Records",
                severity="MEDIUM",
                observed=excess,
                reference=0,
                deviation=excess,
                unit="Records",
                explanation=(
                    f"{excess} repeated record(s) "
                    "identified beyond the first "
                    "occurrence."
                ),
                action=(
                    "Compare source transaction IDs "
                    "and supporting documents before "
                    "removing any records."
                )
            )
        )

    unexpected = df.loc[
        (
            df["category"].isin(
                EXPENSE_CATEGORIES
            )
            & df["amount"].gt(0)
        )
        |
        (
            df["category"].isin(
                INCOME_CATEGORIES
            )
            & df["amount"].lt(0)
        )
    ]

    for (period, account), group in (
        unexpected.groupby(
            ["period", "account"]
        )
    ):

        count = len(group)

        alerts.append(
            create_risk_alert(
                period=period,
                category="Data Integrity",
                indicator="Unexpected Accounting Sign",
                severity="MEDIUM",
                observed=count,
                reference=0,
                deviation=count,
                unit="Records",
                account=account,
                explanation=(
                    f"{count} record(s) have signs "
                    "that differ from the expected "
                    "income or expense convention."
                ),
                action=(
                    "Verify credit notes, reversals, "
                    "refunds and accounting sign "
                    "conventions."
                )
            )
        )

    periods = pd.PeriodIndex(
        df.loc[
            df["statement"].eq("Income Statement"),
            "period"
        ].dropna().unique(),
        freq="M"
    ).sort_values()

    if len(periods) > 1:

        expected = pd.period_range(
            periods.min(),
            periods.max(),
            freq="M"
        )

        missing = expected.difference(periods)

        for period in missing:

            alerts.append(
                create_risk_alert(
                    period=period,
                    category="Data Integrity",
                    indicator="Missing Financial Period",
                    severity="MEDIUM",
                    observed=0,
                    reference=1,
                    deviation=-1,
                    unit="Periods",
                    explanation=(
                        "No income statement records "
                        "are available for this month."
                    ),
                    action=(
                        "Verify reporting coverage "
                        "and obtain missing records."
                    )
                )
            )

    return alerts_to_dataframe(alerts)


# ==========================================
# UNIFIED RISK INTELLIGENCE
# ==========================================

def generate_risk_alerts(
    df,
    thresholds=None
):

    validate_engine_input(df)

    config = validate_risk_thresholds(
        thresholds
    )

    results = [
        detect_monthly_financial_risks(
            df, config
        ),
        detect_revenue_concentration(
            df, config
        ),
        detect_account_anomalies(
            df, config
        ),
        detect_data_integrity_risks(df)
    ]

    non_empty = [
        result
        for result in results
        if not result.empty
    ]

    if not non_empty:

        return alerts_to_dataframe([])

    alerts = pd.concat(
        non_empty,
        ignore_index=True
    )

    alerts["_severity_order"] = (
        alerts["Severity"]
        .map(SEVERITY_WEIGHTS)
    )

    alerts = alerts.sort_values(
        [
            "_severity_order",
            "Period",
            "Risk Indicator",
            "Account"
        ],
        ascending=[
            False,
            False,
            True,
            True
        ]
    )

    return (
        alerts.drop(
            columns="_severity_order"
        )
        .reset_index(drop=True)
    )


# ==========================================
# RISK EXECUTIVE SUMMARY
# ==========================================

def calculate_risk_summary(alerts):

    counts = {
        severity: int(
            alerts["Severity"]
            .eq(severity)
            .sum()
        )
        for severity in SEVERITY_WEIGHTS
    }

    total = len(alerts)

    weighted_count = sum(
        counts[severity] * weight
        for severity, weight
        in SEVERITY_WEIGHTS.items()
    )

    if counts["CRITICAL"] > 0:
        status = "CRITICAL ALERTS PRESENT"

    elif counts["HIGH"] > 0:
        status = "HIGH ALERTS PRESENT"

    elif counts["MEDIUM"] > 0:
        status = "REVIEW REQUIRED"

    elif total > 0:
        status = "LOW ALERTS PRESENT"

    else:
        status = "NO ALERTS DETECTED"

    return {
        "Total Alerts": total,
        "Critical Alerts": counts["CRITICAL"],
        "High Alerts": counts["HIGH"],
        "Medium Alerts": counts["MEDIUM"],
        "Low Alerts": counts["LOW"],
        "Weighted Alert Count": weighted_count,
        "Risk Categories": int(
            alerts["Risk Category"].nunique()
        ),
        "Affected Periods": int(
            alerts["Period"].nunique()
        ),
        "Monitoring Status": status
    }


# ==========================================
# RISK DISTRIBUTION
# ==========================================

def generate_risk_distribution(alerts):

    columns = [
        "Risk Category",
        "LOW",
        "MEDIUM",
        "HIGH",
        "CRITICAL",
        "Total Alerts"
    ]

    if alerts.empty:

        return pd.DataFrame(
            columns=columns
        )

    distribution = pd.crosstab(
        alerts["Risk Category"],
        alerts["Severity"]
    )

    distribution = distribution.reindex(
        columns=list(SEVERITY_WEIGHTS),
        fill_value=0
    )

    distribution["Total Alerts"] = (
        distribution.sum(axis=1)
    )

    return (
        distribution.reset_index()
        .sort_values(
            "Total Alerts",
            ascending=False
        )
        .reset_index(drop=True)
    )


def generate_monthly_risk_trend(
    df,
    alerts
):

    validate_engine_input(df)

    periods = pd.PeriodIndex(
        df["period"].dropna().unique(),
        freq="M"
    )

    if not alerts.empty:

        alert_periods = pd.PeriodIndex(
            alerts["Period"].unique(),
            freq="M"
        )

        periods = periods.union(
            alert_periods
        )

    timeline = pd.period_range(
        periods.min(),
        periods.max(),
        freq="M"
    ).astype(str)

    trend = pd.DataFrame({
        "Period": timeline
    })

    for severity in SEVERITY_WEIGHTS:

        counts = (
            alerts.loc[
                alerts["Severity"].eq(
                    severity
                )
            ]
            .groupby("Period")
            .size()
        )

        trend[severity] = (
            trend["Period"]
            .map(counts)
            .fillna(0)
            .astype(int)
        )

    trend["Total Alerts"] = trend[
        list(SEVERITY_WEIGHTS)
    ].sum(axis=1)

    return trend


# ==========================================
# ANOMALY MONITORING COVERAGE
# ==========================================

def generate_anomaly_coverage(
    df,
    thresholds=None
):

    validate_engine_input(df)

    config = validate_risk_thresholds(
        thresholds
    )

    selected = df.loc[
        df["category"].isin(
            EXPENSE_CATEGORIES
            + INCOME_CATEGORIES
        )
    ]

    results = []

    for (account, category), group in (
        selected.groupby(
            ["account", "category"]
        )
    ):

        periods = pd.PeriodIndex(
            group["period"].dropna().unique(),
            freq="M"
        ).sort_values()

        eligible = 0

        for period in periods:

            history_count = int(
                (
                    (periods < period)
                    & (
                        periods
                        >= period - config["anomaly_lookback"]
                    )
                ).sum()
            )

            if history_count >= config[
                "anomaly_min_history"
            ]:

                eligible += 1

        results.append({
            "Account": account,
            "Financial Category": category,
            "Observed Months": len(periods),
            "Eligible Anomaly Observations": eligible,
            "Monitoring Status": (
                "Available"
                if eligible > 0
                else "Insufficient History"
            )
        })

    return pd.DataFrame(
        results,
        columns=[
            "Account",
            "Financial Category",
            "Observed Months",
            "Eligible Anomaly Observations",
            "Monitoring Status"
        ]
    )


# ==========================================
# RISK INTELLIGENCE CONTROLS
# ==========================================

def generate_risk_controls(
    df,
    alerts,
    thresholds=None
):

    coverage = generate_anomaly_coverage(
        df,
        thresholds
    )

    eligible_accounts = int(
        coverage["Monitoring Status"]
        .eq("Available")
        .sum()
    )

    invalid_severity = int(
        (
            ~alerts["Severity"].isin(
                SEVERITY_WEIGHTS
            )
        ).sum()
    )

    incomplete_alerts = int(
        alerts[
            [
                "Explanation",
                "Recommended Action"
            ]
        ].fillna("").apply(
            lambda column:
                column.astype(str).str.strip().eq("")
        ).any(axis=1).sum()
    )

    invalid_values = int(
        (
            ~np.isfinite(
                alerts[
                    [
                        "Observed Value",
                        "Reference Value",
                        "Deviation"
                    ]
                ].to_numpy(dtype=float)
            )
        ).sum()
    )

    return pd.DataFrame([
        {
            "Control": "Risk Severity Integrity",
            "Status": (
                "PASS"
                if invalid_severity == 0
                else "FAIL"
            ),
            "Details": (
                f"{invalid_severity} invalid "
                "severity values."
            )
        },
        {
            "Control": "Alert Explainability",
            "Status": (
                "PASS"
                if incomplete_alerts == 0
                else "FAIL"
            ),
            "Details": (
                f"{incomplete_alerts} incomplete "
                "alert explanations."
            )
        },
        {
            "Control": "Financial Value Integrity",
            "Status": (
                "PASS"
                if invalid_values == 0
                else "FAIL"
            ),
            "Details": (
                f"{invalid_values} invalid "
                "numeric values."
            )
        },
        {
            "Control": "Statistical Monitoring Coverage",
            "Status": (
                "PASS"
                if (
                    len(coverage) > 0
                    and eligible_accounts == len(coverage)
                )
                else "REVIEW"
            ),
            "Details": (
                f"{eligible_accounts} of "
                f"{len(coverage)} accounts have "
                "sufficient historical observations."
            )
        }
    ])
