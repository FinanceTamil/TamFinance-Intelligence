
import json
import re

from datetime import datetime, timezone
from uuid import uuid4

import pandas as pd

from core.financial_context import (
    build_financial_context,
    make_json_safe,
    summarise_context_availability
)

from core.reporting_engine import (
    generate_income_statement,
    generate_vertical_analysis,
    generate_horizontal_analysis,
    generate_period_coverage
)

from core.cfo_engine import (
    format_money,
    format_percent
)


# ==========================================
# REPORT CONFIGURATION
# ==========================================

REPORT_VERSION = "1.0"

REPORT_TYPES = [
    "Executive Management Report",
    "Comprehensive Financial Report",
    "Board Performance Report"
]

DEFAULT_REPORT_TITLE = (
    "Financial Performance & Strategic Outlook"
)

REPORT_SECTIONS = [
    "Executive Summary",
    "Financial Performance",
    "Financial Statements",
    "Revenue Intelligence",
    "Operating Cost Intelligence",
    "Budget Performance",
    "Financial Forecast",
    "Scenario Analysis",
    "Risk Assessment",
    "Financial Controls",
    "Management Recommendations",
    "Data Availability & Limitations"
]

REPORT_SECTION_PRESETS = {
    "Executive Management Report": [
        "Executive Summary",
        "Financial Performance",
        "Budget Performance",
        "Financial Forecast",
        "Risk Assessment",
        "Management Recommendations",
        "Data Availability & Limitations"
    ],

    "Comprehensive Financial Report": (
        REPORT_SECTIONS.copy()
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


# ==========================================
# REPORT UTILITIES
# ==========================================

def get_report_module(context, module):

    return context[
        "Financial Modules"
    ].get(
        module,
        {}
    )


def get_report_module_data(
    context,
    module
):

    information = get_report_module(
        context,
        module
    )

    if not information.get(
        "available",
        False
    ):

        return None

    return information.get("data")


def create_report_filename(
    company,
    extension
):

    company = re.sub(
        r"[^A-Za-z0-9_-]+",
        "_",
        str(company)
    ).strip("_")

    company = company[:80] or "Company"

    extension = str(
        extension
    ).lower().lstrip(".")

    if extension not in [
        "pdf",
        "xlsx",
        "html",
        "json"
    ]:

        raise ValueError(
            "Unsupported report file extension."
        )

    date = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d")

    return (
        f"TamFinance_{company}_"
        f"Management_Report_{date}.{extension}"
    )


def dataframe_to_report_table(
    dataframe,
    include_index=False
):

    frame = dataframe.copy()

    if include_index:

        frame = frame.reset_index()

    frame.columns = [
        str(column)
        for column in frame.columns
    ]

    return {
        "Columns": list(frame.columns),
        "Rows": make_json_safe(
            frame.to_dict(
                orient="records"
            )
        )
    }


def records_to_report_table(records):

    if records is None:

        records = []

    return dataframe_to_report_table(
        pd.DataFrame(records)
    )


def dictionary_to_report_table(
    information
):

    return {
        "Columns": [
            "Financial Indicator",
            "Value"
        ],

        "Rows": [
            {
                "Financial Indicator": key,
                "Value": make_json_safe(value)
            }
            for key, value in information.items()
        ]
    }


def create_report_section(
    title,
    source,
    available=True,
    narrative=None,
    tables=None,
    metrics=None,
    limitations=None
):

    return {
        "Title": title,
        "Source": source,
        "Available": bool(available),
        "Narrative": narrative or [],
        "Tables": tables or {},
        "Metrics": metrics or {},
        "Limitations": limitations or []
    }


def create_unavailable_section(
    title,
    module
):

    reason = module.get(
        "reason",
        "Required financial information "
        "is unavailable."
    )

    return create_report_section(
        title=title,
        source=module.get(
            "source",
            "Financial Context Engine"
        ),
        available=False,
        narrative=[reason],
        limitations=module.get(
            "limitations",
            []
        )
    )


# ==========================================
# REPORT CONFIGURATION VALIDATION
# ==========================================

def validate_report_configuration(
    report_type,
    title,
    selected_sections=None
):

    if report_type not in REPORT_TYPES:

        raise ValueError(
            "Unsupported management report type."
        )

    if not isinstance(title, str):

        raise ValueError(
            "Report title must be text."
        )

    title = title.strip()

    if not title:

        raise ValueError(
            "Report title cannot be empty."
        )

    if len(title) > 200:

        raise ValueError(
            "Report title cannot exceed "
            "200 characters."
        )

    if selected_sections is None:

        selected_sections = (
            REPORT_SECTION_PRESETS[
                report_type
            ].copy()
        )

    if not isinstance(
        selected_sections,
        (list, tuple)
    ):

        raise ValueError(
            "Report sections must be a list."
        )

    if not selected_sections:

        raise ValueError(
            "Select at least one report section."
        )

    unknown = [
        section
        for section in selected_sections
        if section not in REPORT_SECTIONS
    ]

    if unknown:

        raise ValueError(
            "Unsupported report sections: "
            + ", ".join(map(str, unknown))
        )

    selected = set(selected_sections)

    # Financial limitations must always
    # accompany exported reports.

    selected.add(
        "Data Availability & Limitations"
    )

    ordered_sections = [
        section
        for section in REPORT_SECTIONS
        if section in selected
    ]

    return {
        "Report Type": report_type,
        "Title": title,
        "Selected Sections": ordered_sections
    }


# ==========================================
# EXECUTIVE SUMMARY
# ==========================================

def build_executive_summary(context):

    performance = get_report_module_data(
        context,
        "Performance"
    )

    if performance is None:

        return create_unavailable_section(
            "Executive Summary",
            get_report_module(
                context,
                "Performance"
            )
        )

    summary = performance[
        "Financial Summary"
    ]

    currency = context[
        "Company"
    ]["Reporting Currency"]

    availability = context[
        "Data Availability"
    ]

    revenue = summary.get("Revenue")

    ebitda = summary.get("EBITDA")

    net_profit = summary.get("Net Profit")

    ebitda_margin = summary.get(
        "EBITDA Margin"
    )

    net_margin = summary.get(
        "Net Profit Margin"
    )

    narrative = [
        (
            "The financial analysis covers "
            f"{availability['Reporting Months']} "
            "reporting months, from "
            f"{availability['First Reporting Period']} "
            "to "
            f"{availability['Latest Reporting Period']}."
        ),

        (
            "Recorded revenue amounted to "
            f"{format_money(revenue, currency)}, "
            "with EBITDA of "
            f"{format_money(ebitda, currency)} "
            "and net profit of "
            f"{format_money(net_profit, currency)}."
        ),

        (
            "The EBITDA margin was "
            f"{format_percent(ebitda_margin)}, "
            "while the net profit margin was "
            f"{format_percent(net_margin)}."
        )
    ]

    changes = performance.get(
        "First-to-Last Period Changes",
        {}
    )

    revenue_change = changes.get(
        "Revenue",
        {}
    ).get(
        "Percentage Change"
    )

    if revenue_change is not None:

        direction = (
            "increased"
            if revenue_change > 0
            else "decreased"
            if revenue_change < 0
            else "remained unchanged"
        )

        narrative.append(
            (
                f"Revenue {direction} by "
                f"{format_percent(abs(revenue_change))} "
                "between the first and latest "
                "observed reporting months."
            )
        )

    risk = get_report_module_data(
        context,
        "Risk"
    )

    if risk is not None:

        risk_summary = risk[
            "Risk Summary"
        ]

        narrative.append(
            (
                "Financial monitoring identified "
                f"{risk_summary.get('Total Alerts', 0)} "
                "risk alerts, including "
                f"{risk_summary.get('High Alerts', 0)} "
                "high-severity alerts and "
                f"{risk_summary.get('Critical Alerts', 0)} "
                "critical alerts."
            )
        )

    budget = get_report_module_data(
        context,
        "Budget"
    )

    if budget is None:

        narrative.append(
            "Budget performance could not be "
            "assessed because a reconciled "
            "budget dataset was unavailable."
        )

    metrics = {
        "Revenue": revenue,
        "Gross Profit": summary.get(
            "Gross Profit"
        ),
        "EBITDA": ebitda,
        "EBIT": summary.get("EBIT"),
        "Net Profit": net_profit,
        "Gross Margin": summary.get(
            "Gross Margin"
        ),
        "EBITDA Margin": ebitda_margin,
        "Net Profit Margin": net_margin
    }

    return create_report_section(
        title="Executive Summary",
        source="Financial Context Engine",
        narrative=narrative,
        metrics=metrics,
        limitations=[
            "Recorded profitability does not "
            "establish cash availability or solvency."
        ]
    )


# ==========================================
# FINANCIAL PERFORMANCE
# ==========================================

def build_performance_section(context):

    module = get_report_module(
        context,
        "Performance"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Financial Performance",
            module
        )

    data = module["data"]

    changes = []

    for metric, values in data.get(
        "First-to-Last Period Changes",
        {}
    ).items():

        changes.append({
            "Financial Indicator": metric,
            **values
        })

    margins = []

    for metric, values in data.get(
        "Margin Changes",
        {}
    ).items():

        margins.append({
            "Margin": metric,
            **values
        })

    return create_report_section(
        title="Financial Performance",
        source=module["source"],
        narrative=[
            "Historical financial performance "
            "is calculated from the approved "
            "income statement classifications.",

            "First-to-last changes compare "
            "observed reporting periods and "
            "are not annualised growth rates."
        ],
        metrics=data[
            "Financial Summary"
        ],
        tables={
            "Monthly Financial Performance":
                records_to_report_table(
                    data[
                        "Monthly Financial History"
                    ]
                ),

            "Financial Performance Changes":
                records_to_report_table(
                    changes
                ),

            "Margin Changes":
                records_to_report_table(
                    margins
                )
        },
        limitations=module.get(
            "limitations",
            []
        )
    )


# ==========================================
# FINANCIAL STATEMENTS
# ==========================================

def build_financial_statements_section(
    df,
    frequency="Monthly"
):

    statement = generate_income_statement(
        df,
        frequency=frequency
    )

    vertical = generate_vertical_analysis(
        statement
    )

    horizontal = generate_horizontal_analysis(
        statement,
        frequency=frequency
    )

    coverage = generate_period_coverage(
        df,
        frequency=frequency
    )

    return create_report_section(
        title="Financial Statements",
        source="Financial Reporting Engine",
        narrative=[
            f"The income statement is presented "
            f"using {frequency.lower()} "
            "reporting periods.",

            "Vertical analysis expresses "
            "financial items relative to revenue.",

            "Horizontal analysis compares "
            "consecutive reporting periods."
        ],
        tables={
            "Income Statement":
                dataframe_to_report_table(
                    statement,
                    include_index=True
                ),

            "Vertical Analysis (%)":
                dataframe_to_report_table(
                    vertical,
                    include_index=True
                ),

            "Horizontal Analysis (%)":
                dataframe_to_report_table(
                    horizontal,
                    include_index=True
                ),

            "Reporting Period Coverage":
                dataframe_to_report_table(
                    coverage
                )
        },
        limitations=[
            "Balance sheet and cash flow "
            "statements are not generated "
            "by the current reporting engine.",

            "Partial reporting periods may "
            "not be directly comparable."
        ]
    )


# ==========================================
# REVENUE INTELLIGENCE
# ==========================================

def build_revenue_section(context):

    module = get_report_module(
        context,
        "Revenue"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Revenue Intelligence",
            module
        )

    data = module["data"]

    currency = context[
        "Company"
    ]["Reporting Currency"]

    narrative = [
        (
            "Recorded revenue totalled "
            f"{format_money(data.get('Total Revenue'), currency)}."
        )
    ]

    largest = data.get(
        "Largest Revenue Account"
    )

    if largest:

        narrative.append(
            (
                f"The largest revenue account "
                f"was {largest.get('Account')}, "
                "representing "
                f"{format_percent(largest.get('Revenue Share %'))} "
                "of recorded revenue."
            )
        )

    return create_report_section(
        title="Revenue Intelligence",
        source=module["source"],
        narrative=narrative,
        metrics={
            "Total Revenue": data.get(
                "Total Revenue"
            ),
            "Revenue Accounts": data.get(
                "Revenue Accounts"
            )
        },
        tables={
            "Revenue Account Composition":
                records_to_report_table(
                    data.get(
                        "Top Revenue Accounts",
                        []
                    )
                )
        },
        limitations=module.get(
            "limitations",
            []
        ) + [
            "Revenue account concentration "
            "does not measure customer concentration."
        ]
    )


# ==========================================
# OPERATING COST INTELLIGENCE
# ==========================================

def build_cost_section(context):

    module = get_report_module(
        context,
        "Costs"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Operating Cost Intelligence",
            module
        )

    data = module["data"]

    currency = context[
        "Company"
    ]["Reporting Currency"]

    narrative = [
        (
            "Operating expenses amounted to "
            f"{format_money(data.get('Total Operating Expenses'), currency)}."
        )
    ]

    largest = data.get(
        "Largest Operating Expense"
    )

    if largest:

        narrative.append(
            (
                f"The largest operating expense "
                f"was {largest.get('Account')}, "
                "with recorded expenditure of "
                f"{format_money(largest.get('Cost'), currency)}."
            )
        )

    return create_report_section(
        title="Operating Cost Intelligence",
        source=module["source"],
        narrative=narrative,
        metrics={
            "Total Operating Expenses":
                data.get(
                    "Total Operating Expenses"
                ),

            "Operating Expense Accounts":
                data.get(
                    "Operating Expense Accounts"
                )
        },
        tables={
            "Operating Expense Composition":
                records_to_report_table(
                    data.get(
                        "Top Operating Expenses",
                        []
                    )
                ),

            "Department Operating Expenses":
                records_to_report_table(
                    data.get(
                        "Department Operating Expenses",
                        []
                    )
                )
        },
        limitations=module.get(
            "limitations",
            []
        ) + [
            "Large expenditure does not "
            "automatically indicate inefficiency."
        ]
    )


# ==========================================
# BUDGET PERFORMANCE
# ==========================================

def build_budget_section(context):

    module = get_report_module(
        context,
        "Budget"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Budget Performance",
            module
        )

    data = module["data"]

    summary = data.get(
        "Budget Summary",
        {}
    )

    return create_report_section(
        title="Budget Performance",
        source=module["source"],
        narrative=[
            "Budget performance is based on "
            "the reconciled actual and budget "
            "financial datasets.",

            "Variances should be investigated "
            "in conjunction with operational "
            "drivers and approved budgets."
        ],
        metrics=summary,
        tables={
            "Budget Performance Summary":
                dictionary_to_report_table(
                    summary
                )
        },
        limitations=module.get(
            "limitations",
            []
        )
    )


# ==========================================
# FINANCIAL FORECAST
# ==========================================

def build_forecast_section(context):

    module = get_report_module(
        context,
        "Forecast"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Financial Forecast",
            module
        )

    data = module["data"]

    assumptions = data.get(
        "Effective Driver Assumptions"
    ) or {}

    tables = {
        "Monthly Financial Forecast":
            records_to_report_table(
                data.get(
                    "Monthly Forecast",
                    []
                )
            )
    }

    if assumptions:

        tables["Forecast Assumptions"] = (
            dictionary_to_report_table(
                assumptions
            )
        )

    readiness = data.get(
        "Forecast Readiness",
        {}
    )

    warnings = readiness.get(
        "Warnings",
        []
    )

    return create_report_section(
        title="Financial Forecast",
        source=module["source"],
        narrative=[
            (
                "The report contains a "
                f"{data.get('Forecast Horizon')}-month "
                "financial forecast generated "
                "using the "
                f"{data.get('Forecast Method')} "
                "methodology."
            ),

            (
                "Assumption source: "
                f"{data.get('Assumption Source', 'Not specified')}."
            ),

            "Forecast results are conditional "
            "projections rather than guaranteed "
            "financial outcomes."
        ],
        metrics=data.get(
            "Forecast Summary",
            {}
        ),
        tables=tables,
        limitations=module.get(
            "limitations",
            []
        ) + list(warnings)
    )


# ==========================================
# SCENARIO ANALYSIS
# ==========================================

def build_scenario_section(context):

    module = get_report_module(
        context,
        "Scenarios"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Scenario Analysis",
            module
        )

    data = module["data"]

    assumptions = []

    for scenario, drivers in data.get(
        "Scenario Assumptions",
        {}
    ).items():

        assumptions.append({
            "Scenario": scenario,
            **drivers
        })

    return create_report_section(
        title="Scenario Analysis",
        source=module["source"],
        narrative=[
            (
                "Alternative financial outcomes "
                "are assessed over a "
                f"{data.get('Scenario Horizon')}-month "
                "scenario horizon."
            ),

            (
                "Assumption source: "
                f"{data.get('Assumption Source', 'Not specified')}."
            ),

            "The scenarios are conditional "
            "illustrations and are not "
            "probability-weighted forecasts."
        ],
        tables={
            "Scenario Comparison":
                records_to_report_table(
                    data.get(
                        "Scenario Comparison",
                        []
                    )
                ),

            "Scenario Assumptions":
                records_to_report_table(
                    assumptions
                )
        },
        limitations=module.get(
            "limitations",
            []
        )
    )


# ==========================================
# RISK ASSESSMENT
# ==========================================

def build_risk_section(context):

    module = get_report_module(
        context,
        "Risk"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Risk Assessment",
            module
        )

    data = module["data"]

    summary = data.get(
        "Risk Summary",
        {}
    )

    narrative = [
        (
            "The risk engine identified "
            f"{summary.get('Total Alerts', 0)} "
            "financial monitoring alerts."
        ),

        (
            f"{data.get('Eligible Anomaly Accounts', 0)} "
            "accounts had sufficient eligible "
            "historical observations for "
            "statistical anomaly monitoring."
        ),

        "Financial alerts indicate areas "
        "requiring investigation and do not "
        "establish fraud or financial distress."
    ]

    return create_report_section(
        title="Risk Assessment",
        source=module["source"],
        narrative=narrative,
        metrics=summary,
        tables={
            "Priority Risk Alerts":
                records_to_report_table(
                    data.get(
                        "Priority Risk Alerts",
                        []
                    )
                ),

            "Anomaly Monitoring Coverage":
                records_to_report_table(
                    data.get(
                        "Monitoring Coverage",
                        []
                    )
                )
        },
        limitations=module.get(
            "limitations",
            []
        ) + [
            (
                "The report includes "
                f"{data.get('Included Risk Alerts', 0)} "
                "priority alerts from "
                f"{data.get('Total Risk Alerts', 0)} "
                "total detected alerts."
            )
        ]
    )


# ==========================================
# FINANCIAL CONTROLS
# ==========================================

def build_controls_section(context):

    module = get_report_module(
        context,
        "Controls"
    )

    if not module.get("available"):

        return create_unavailable_section(
            "Financial Controls",
            module
        )

    data = module["data"]

    return create_report_section(
        title="Financial Controls",
        source=module["source"],
        narrative=[
            "Financial controls evaluate "
            "selected data integrity and "
            "reconciliation conditions.",

            "Passing these controls does "
            "not constitute an independent "
            "financial audit."
        ],
        metrics={
            "Passed Controls": data.get(
                "Passed Controls"
            ),
            "Review Controls": data.get(
                "Review Controls"
            ),
            "Failed Controls": data.get(
                "Failed Controls"
            )
        },
        tables={
            "Financial Control Register":
                records_to_report_table(
                    data.get(
                        "Financial Controls",
                        []
                    )
                )
        },
        limitations=module.get(
            "limitations",
            []
        )
    )


# ==========================================
# MANAGEMENT RECOMMENDATIONS
# ==========================================

def build_management_recommendations(
    context
):

    actions = []

    def add_action(
        priority,
        area,
        evidence,
        recommendation,
        owner
    ):

        actions.append({
            "Priority": priority,
            "Management Area": area,
            "Supporting Evidence": evidence,
            "Recommended Action": recommendation,
            "Suggested Owner": owner
        })

    performance = get_report_module_data(
        context,
        "Performance"
    )

    currency = context[
        "Company"
    ]["Reporting Currency"]

    if performance:

        summary = performance[
            "Financial Summary"
        ]

        net_profit = summary.get(
            "Net Profit"
        )

        if (
            net_profit is not None
            and net_profit < 0
        ):

            add_action(
                "HIGH",
                "Profitability",
                (
                    "Recorded net loss: "
                    f"{format_money(net_profit, currency)}"
                ),
                "Investigate revenue, gross "
                "margin and operating expense "
                "drivers before developing a "
                "profitability recovery plan.",
                "CFO / FP&A"
            )

    risk = get_report_module_data(
        context,
        "Risk"
    )

    if risk:

        seen = set()

        for alert in risk.get(
            "Priority Risk Alerts",
            []
        ):

            indicator = alert.get(
                "Risk Indicator",
                "Financial risk"
            )

            account = alert.get(
                "Account",
                ""
            )

            identity = (
                indicator,
                account
            )

            if identity in seen:

                continue

            seen.add(identity)

            add_action(
                alert.get(
                    "Severity",
                    "MEDIUM"
                ),
                alert.get(
                    "Risk Category",
                    "Risk Management"
                ),
                alert.get(
                    "Explanation",
                    indicator
                ),
                alert.get(
                    "Recommended Action",
                    "Investigate the alert."
                ),
                "CFO / Risk Management"
            )

            if len(seen) >= 5:

                break

        if risk.get(
            "Eligible Anomaly Accounts",
            0
        ) == 0:

            add_action(
                "MEDIUM",
                "Financial Monitoring",
                "Insufficient eligible history "
                "for account-level anomaly monitoring.",
                "Collect additional historical "
                "financial periods and reassess "
                "statistical monitoring coverage.",
                "Financial Controller"
            )

    costs = get_report_module_data(
        context,
        "Costs"
    )

    if costs:

        largest = costs.get(
            "Largest Operating Expense"
        )

        if largest:

            add_action(
                "MEDIUM",
                "Cost Management",
                (
                    f"{largest.get('Account')}: "
                    f"{format_money(largest.get('Cost'), currency)}"
                ),
                "Review expenditure drivers, "
                "budget alignment and operational "
                "requirements before considering "
                "cost reduction.",
                "FP&A / Department Head"
            )

    budget = get_report_module_data(
        context,
        "Budget"
    )

    if budget is None:

        add_action(
            "MEDIUM",
            "Budget Management",
            "No reconciled budget dataset "
            "was available.",
            "Upload and reconcile the approved "
            "budget to enable variance analysis.",
            "FP&A"
        )

    forecast = get_report_module_data(
        context,
        "Forecast"
    )

    if forecast:

        add_action(
            "MEDIUM",
            "Financial Planning",
            (
                f"{forecast.get('Forecast Horizon')}-month "
                "conditional financial forecast."
            ),
            "Validate forecast assumptions "
            "against operational plans and "
            "perform historical backtesting "
            "where sufficient data exists.",
            "CFO / FP&A"
        )

    controls = get_report_module_data(
        context,
        "Controls"
    )

    if controls:

        for control in controls.get(
            "Financial Controls",
            []
        ):

            status = str(
                control.get(
                    "Status",
                    ""
                )
            ).upper()

            if status in [
                "FAIL",
                "FAILED",
                "REVIEW"
            ]:

                add_action(
                    (
                        "HIGH"
                        if status in [
                            "FAIL",
                            "FAILED"
                        ]
                        else "MEDIUM"
                    ),
                    "Financial Controls",
                    control.get(
                        "Details",
                        ""
                    ),
                    (
                        "Investigate control: "
                        + str(
                            control.get(
                                "Control",
                                "Unspecified"
                            )
                        )
                    ),
                    "Financial Controller"
                )

    priority_order = {
        "CRITICAL": 0,
        "HIGH": 1,
        "MEDIUM": 2,
        "LOW": 3
    }

    actions.sort(
        key=lambda action: (
            priority_order.get(
                action["Priority"],
                4
            )
        )
    )

    for index, action in enumerate(
        actions,
        start=1
    ):

        action["Action ID"] = (
            f"ACT-{index:03d}"
        )

    return create_report_section(
        title="Management Recommendations",
        source="Rule-Based Management Intelligence",
        narrative=[
            "The following management actions "
            "are generated from available "
            "financial evidence and predefined "
            "decision-support rules.",

            "Suggested owners are illustrative "
            "roles and have not been assigned "
            "by company management."
        ],
        metrics={
            "Recommended Actions": len(actions),
            "Critical Actions": sum(
                action["Priority"] == "CRITICAL"
                for action in actions
            ),
            "High Priority Actions": sum(
                action["Priority"] == "HIGH"
                for action in actions
            )
        },
        tables={
            "Management Action Register":
                records_to_report_table(
                    actions
                )
        },
        limitations=[
            "Recommendations require management "
            "review and operational validation."
        ]
    )


# ==========================================
# DATA AVAILABILITY AND LIMITATIONS
# ==========================================

def build_limitations_section(context):

    availability = (
        summarise_context_availability(
            context
        )
    )

    data = context[
        "Data Availability"
    ]

    return create_report_section(
        title="Data Availability & Limitations",
        source="Financial Context Engine",
        narrative=[
            "This report reflects the "
            "approved dataset and selected "
            "financial assumptions.",

            "Unavailable information must "
            "not be interpreted as a zero "
            "financial balance."
        ],
        metrics=data,
        tables={
            "Financial Module Availability":
                dataframe_to_report_table(
                    availability
                ),

            "Financial Data Availability":
                dictionary_to_report_table(
                    data
                )
        },
        limitations=context.get(
            "Global Limitations",
            []
        )
    )


# ==========================================
# MAIN MANAGEMENT REPORT GENERATOR
# ==========================================

def generate_management_report(
    df,
    company,
    industry,
    currency,
    budget_df=None,
    report_type="Comprehensive Financial Report",
    title=DEFAULT_REPORT_TITLE,
    selected_sections=None,
    frequency="Monthly",
    forecast_horizon=6,
    forecast_method="Driver-Based",
    forecast_assumptions=None,
    scenarios=None,
    risk_thresholds=None
):

    if df is None or df.empty:

        raise ValueError(
            "An approved financial dataset "
            "is required."
        )

    if frequency not in [
        "Monthly",
        "Quarterly",
        "Annual"
    ]:

        raise ValueError(
            "Unsupported reporting frequency."
        )

    configuration = (
        validate_report_configuration(
            report_type=report_type,
            title=title,
            selected_sections=selected_sections
        )
    )

    context = build_financial_context(
        df=df,
        company=company,
        industry=industry,
        currency=currency,
        budget_df=budget_df,
        forecast_horizon=forecast_horizon,
        forecast_method=forecast_method,
        forecast_assumptions=forecast_assumptions,
        scenarios=scenarios,
        risk_thresholds=risk_thresholds
    )

    builders = {
        "Executive Summary":
            lambda: build_executive_summary(
                context
            ),

        "Financial Performance":
            lambda: build_performance_section(
                context
            ),

        "Financial Statements":
            lambda: build_financial_statements_section(
                df,
                frequency
            ),

        "Revenue Intelligence":
            lambda: build_revenue_section(
                context
            ),

        "Operating Cost Intelligence":
            lambda: build_cost_section(
                context
            ),

        "Budget Performance":
            lambda: build_budget_section(
                context
            ),

        "Financial Forecast":
            lambda: build_forecast_section(
                context
            ),

        "Scenario Analysis":
            lambda: build_scenario_section(
                context
            ),

        "Risk Assessment":
            lambda: build_risk_section(
                context
            ),

        "Financial Controls":
            lambda: build_controls_section(
                context
            ),

        "Management Recommendations":
            lambda: build_management_recommendations(
                context
            ),

        "Data Availability & Limitations":
            lambda: build_limitations_section(
                context
            )
    }

    sections = {}

    for section in configuration[
        "Selected Sections"
    ]:

        sections[section] = (
            builders[section]()
        )

    available_sections = sum(
        section["Available"]
        for section in sections.values()
    )

    report = {
        "Report Version": REPORT_VERSION,

        "Report ID": (
            "TF-" + uuid4().hex[:12].upper()
        ),

        "Generated At": datetime.now(
            timezone.utc
        ).isoformat(),

        "Report Type": configuration[
            "Report Type"
        ],

        "Title": configuration["Title"],

        "Company": context["Company"],

        "Reporting Period": {
            "First Period": context[
                "Data Availability"
            ]["First Reporting Period"],

            "Latest Period": context[
                "Data Availability"
            ]["Latest Reporting Period"],

            "Reporting Months": context[
                "Data Availability"
            ]["Reporting Months"],

            "Statement Frequency": frequency
        },

        "Report Configuration": {
            "Selected Sections": configuration[
                "Selected Sections"
            ],

            "Forecast Horizon": forecast_horizon,

            "Forecast Method": forecast_method,

            "Forecast Assumptions":
                forecast_assumptions,

            "Scenario Assumptions": scenarios,

            "Risk Thresholds": risk_thresholds
        },

        "Report Summary": {
            "Total Sections": len(sections),

            "Available Sections":
                available_sections,

            "Unavailable Sections":
                len(sections) - available_sections,

            "Financial Records": context[
                "Data Availability"
            ]["Financial Records"],

            "External AI Used": False
        },

        "Sections": sections,

        "Confidentiality": (
            "Confidential - Management Use Only"
        ),

        "Disclaimer": (
            "This report is generated from "
            "user-supplied financial data and "
            "deterministic financial models. "
            "It is intended for management "
            "decision support and does not "
            "constitute audited financial "
            "statements or guaranteed forecasts."
        )
    }

    return make_json_safe(report)


# ==========================================
# REPORT SERIALISATION
# ==========================================

def serialise_management_report(
    report,
    indent=2
):

    return json.dumps(
        make_json_safe(report),
        ensure_ascii=False,
        allow_nan=False,
        indent=indent
    )


def get_report_section_summary(report):

    rows = []

    for name, section in report[
        "Sections"
    ].items():

        rows.append({
            "Report Section": name,

            "Status": (
                "Available"
                if section["Available"]
                else "Unavailable"
            ),

            "Financial Tables": len(
                section["Tables"]
            ),

            "Financial Metrics": len(
                section["Metrics"]
            ),

            "Source": section["Source"]
        })

    return pd.DataFrame(rows)
