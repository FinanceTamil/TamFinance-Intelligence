
import re
import math


# ==========================================
# FINANCIAL QUESTION CLASSIFICATION
# ==========================================

INTENT_KEYWORDS = {
    "Unavailable": [
        "cash flow",
        "cash position",
        "cash balance",
        "liquidity",
        "working capital",
        "balance sheet",
        "current ratio",
        "quick ratio",
        "debt to equity",
        "cash runway",
        "customer churn",
        "customer concentration",
        "fraud detection",
        "inventory turnover"
    ],

    "Executive": [
        "board summary",
        "board report",
        "executive summary",
        "management report",
        "overall performance",
        "company performance",
        "financial health",
        "how is my company",
        "how are we doing",
        "management priorities",
        "financial overview",
        "summarise",
        "summarize"
    ],

    "Budget": [
        "budget",
        "budgets",
        "variance",
        "variances",
        "overspending",
        "over budget",
        "under budget",
        "actual vs plan",
        "actual versus plan"
    ],

    "Scenarios": [
        "scenario",
        "scenarios",
        "bull case",
        "bear case",
        "base case",
        "worst case",
        "best case",
        "what if",
        "stress test",
        "sensitivity"
    ],

    "Forecast": [
        "forecast",
        "forecasts",
        "projection",
        "projections",
        "projected",
        "future",
        "next month",
        "next quarter",
        "next year",
        "prediction",
        "outlook"
    ],

    "Risk": [
        "risk",
        "risks",
        "anomaly",
        "anomalies",
        "unusual",
        "concentration",
        "warning",
        "warnings",
        "alert",
        "alerts",
        "red flag"
    ],

    "Controls": [
        "reconciliation",
        "control",
        "controls",
        "data quality",
        "reliable",
        "accuracy",
        "duplicate",
        "audit",
        "validation"
    ],

    "Costs": [
        "cost",
        "costs",
        "expense",
        "expenses",
        "opex",
        "spending",
        "salary",
        "salaries",
        "cost reduction",
        "cost optimisation",
        "cost optimization"
    ],

    "Revenue": [
        "revenue",
        "sales",
        "income growth",
        "revenue growth"
    ],

    "Performance": [
        "profit",
        "profits",
        "profitability",
        "margin",
        "margins",
        "ebitda",
        "ebit",
        "performance",
        "earnings",
        "income statement",
        "financial results"
    ]
}


SUGGESTED_QUESTIONS = [
    "How is my company performing?",
    "What is driving revenue growth?",
    "Which operating expenses should management investigate?",
    "How are we performing against budget?",
    "What is our projected profitability?",
    "Compare the base, bull and bear scenarios.",
    "What are our biggest financial risks?",
    "How reliable is my financial data?",
    "Prepare a board summary."
]


# ==========================================
# FINANCIAL FORMATTING
# ==========================================

CURRENCY_SYMBOLS = {
    "EUR": "€",
    "GBP": "£",
    "USD": "$",
    "INR": "₹",
    "CHF": "CHF ",
    "CAD": "C$",
    "AUD": "A$",
    "SGD": "S$",
    "JPY": "¥"
}


def numeric_value(value):

    try:

        number = float(value)

        if math.isfinite(number):
            return number

    except (TypeError, ValueError):
        pass

    return None


def format_money(value, currency="EUR"):

    number = numeric_value(value)

    if number is None:
        return "N/A"

    symbol = CURRENCY_SYMBOLS.get(
        currency,
        f"{currency} "
    )

    sign = "-" if number < 0 else ""

    return (
        f"{sign}{symbol}"
        f"{abs(number):,.2f}"
    )


def format_percent(value):

    number = numeric_value(value)

    if number is None:
        return "N/A"

    return f"{number:,.2f}%"


def format_signed_percent(value):

    number = numeric_value(value)

    if number is None:
        return "N/A"

    return f"{number:+,.2f}%"


def format_pp(value):

    number = numeric_value(value)

    if number is None:
        return "N/A"

    return f"{number:+,.2f} pp"


# ==========================================
# QUESTION UNDERSTANDING
# ==========================================

def normalise_question(question):

    text = str(question).lower().strip()

    text = re.sub(
        r"[^a-z0-9\s]",
        " ",
        text
    )

    return re.sub(
        r"\s+",
        " ",
        text
    ).strip()


def detect_question_intents(question):

    text = normalise_question(question)

    if not text:
        return ["Unknown"]

    matches = {}

    for intent, keywords in (
        INTENT_KEYWORDS.items()
    ):

        score = 0

        for keyword in keywords:

            pattern = (
                r"\b"
                + re.escape(keyword)
                + r"\b"
            )

            if re.search(pattern, text):

                score += (
                    len(keyword.split()) + 1
                )

        if score > 0:

            matches[intent] = score

    if not matches:
        return ["Unknown"]

    if "Unavailable" in matches:
        return ["Unavailable"]

    if "Executive" in matches:
        return ["Executive"]

    # Specialist modules take priority
    # over generic financial terminology.

    specialist = [
        "Budget",
        "Scenarios",
        "Forecast",
        "Risk",
        "Controls"
    ]

    selected = [
        intent
        for intent in specialist
        if intent in matches
    ]

    if selected:

        return sorted(
            selected,
            key=lambda item: matches[item],
            reverse=True
        )[:3]

    return sorted(
        matches,
        key=matches.get,
        reverse=True
    )[:3]


# ==========================================
# CONTEXT ACCESS
# ==========================================

def get_module(context, name):

    return context.get(
        "Financial Modules",
        {}
    ).get(
        name,
        {
            "available": False,
            "reason": (
                "Financial module is unavailable."
            ),
            "data": None
        }
    )


def get_currency(context):

    return context.get(
        "Company",
        {}
    ).get(
        "Reporting Currency",
        "EUR"
    )


def get_module_data(context, name):

    module = get_module(
        context,
        name
    )

    if not module.get("available"):

        return None

    return module.get("data")


def unavailable_module_response(
    context,
    name
):

    module = get_module(
        context,
        name
    )

    reason = module.get(
        "reason",
        "Required information is unavailable."
    )

    return (
        f"### {name} intelligence\n\n"
        f"Analysis is currently unavailable. "
        f"{reason}\n\n"
        "Additional or corrected financial data "
        "is required before drawing conclusions."
    )


# ==========================================
# FINANCIAL PERFORMANCE
# ==========================================

def generate_performance_response(context):

    data = get_module_data(
        context,
        "Performance"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Performance"
        )

    currency = get_currency(context)

    summary = data["Financial Summary"]

    changes = data[
        "First-to-Last Period Changes"
    ]

    margins = data["Margin Changes"]

    first_period = summary.get(
        "First Period",
        "N/A"
    )

    latest_period = summary.get(
        "Latest Period",
        "N/A"
    )

    net_profit = numeric_value(
        summary.get("Net Profit")
    )

    lines = [
        "### Financial performance",

        f"Reporting period: **{first_period} "
        f"to {latest_period}**.",

        "| Financial indicator | Result |",
        "|---|---:|",

        f"| Revenue | "
        f"{format_money(summary.get('Revenue'), currency)} |",

        f"| Gross profit | "
        f"{format_money(summary.get('Gross Profit'), currency)} |",

        f"| EBITDA | "
        f"{format_money(summary.get('EBITDA'), currency)} |",

        f"| EBIT | "
        f"{format_money(summary.get('EBIT'), currency)} |",

        f"| Net profit | "
        f"{format_money(net_profit, currency)} |",

        f"| EBITDA margin | "
        f"{format_percent(summary.get('EBITDA Margin'))} |",

        f"| Net profit margin | "
        f"{format_percent(summary.get('Net Profit Margin'))} |"
    ]

    if net_profit is not None:

        if net_profit > 0:

            lines.append(
                "\nThe uploaded income statement "
                "records show positive aggregate "
                "net profitability."
            )

        elif net_profit < 0:

            lines.append(
                "\nThe uploaded records show "
                "an aggregate net loss."
            )

        else:

            lines.append(
                "\nAggregate net profit is zero."
            )

    if data["Total Historical Months"] > 1:

        lines.extend([
            "\n**Performance movements**",

            f"- Revenue change: "
            f"{format_signed_percent(changes['Revenue']['Percentage Change'])}.",

            f"- EBITDA change: "
            f"{format_signed_percent(changes['EBITDA']['Percentage Change'])}.",

            f"- Net profit change: "
            f"{format_signed_percent(changes['Net Profit']['Percentage Change'])}.",

            f"- EBITDA margin movement: "
            f"{format_pp(margins['EBITDA Margin']['Change in Percentage Points'])}."
        ])

    lines.append(
        "\nThese changes compare the first and "
        "latest observed reporting periods. "
        "They are not annualised growth rates."
    )

    return "\n".join(lines)


# ==========================================
# REVENUE INTELLIGENCE
# ==========================================

def generate_revenue_response(context):

    data = get_module_data(
        context,
        "Revenue"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Revenue"
        )

    currency = get_currency(context)

    lines = [
        "### Revenue intelligence",

        f"Total recorded revenue is "
        f"**{format_money(data['Total Revenue'], currency)}**.",

        "\n| Revenue account | Amount | Share |",
        "|---|---:|---:|"
    ]

    for account in data[
        "Top Revenue Accounts"
    ][:5]:

        name = str(
            account["Account"]
        ).replace("|", "/").replace("\n", " ")

        lines.append(
            f"| {name} | "
            f"{format_money(account['Revenue'], currency)} | "
            f"{format_percent(account['Revenue Share %'])} |"
        )

    performance = get_module_data(
        context,
        "Performance"
    )

    if performance is not None:

        change = performance[
            "First-to-Last Period Changes"
        ]["Revenue"]

        lines.append(
            "\nFirst-to-last observed revenue "
            f"change: **"
            f"{format_signed_percent(change['Percentage Change'])}**."
        )

    largest = data[
        "Largest Revenue Account"
    ]

    lines.extend([
        "\n**Management interpretation**",

        f"The largest recorded revenue account "
        f"is {largest['Account']}, representing "
        f"{format_percent(largest['Revenue Share %'])} "
        "of aggregate recorded revenue.",

        "Investigate product mix, pricing, "
        "sales volume and customer retention "
        "to establish the underlying causes "
        "of revenue movements.",

        "\nAccount composition alone cannot "
        "establish customer concentration or "
        "causal drivers of growth."
    ])

    return "\n".join(lines)


# ==========================================
# OPERATING COST INTELLIGENCE
# ==========================================

def generate_cost_response(context):

    data = get_module_data(
        context,
        "Costs"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Costs"
        )

    currency = get_currency(context)

    lines = [
        "### Operating cost intelligence",

        f"Total operating expenses: "
        f"**{format_money(data['Total Operating Expenses'], currency)}**.",

        "\n| Expense account | Cost | OPEX share |",
        "|---|---:|---:|"
    ]

    for account in data[
        "Top Operating Expenses"
    ][:5]:

        name = str(
            account["Account"]
        ).replace("|", "/").replace("\n", " ")

        lines.append(
            f"| {name} | "
            f"{format_money(account['Cost'], currency)} | "
            f"{format_percent(account['Share of OPEX %'])} |"
        )

    largest = data[
        "Largest Operating Expense"
    ]

    lines.extend([
        "\n**Recommended investigation**",

        f"Start with {largest['Account']}, "
        "the largest recorded operating "
        "expense account.",

        "Review contractual commitments, "
        "cost allocation, productivity, "
        "supplier terms and budget performance.",

        "\nA large expense is not necessarily "
        "inefficient. Cost reductions should "
        "not be recommended solely on the "
        "basis of account size."
    ])

    return "\n".join(lines)


# ==========================================
# BUDGET INTELLIGENCE
# ==========================================

def generate_budget_response(context):

    data = get_module_data(
        context,
        "Budget"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Budget"
        )

    currency = get_currency(context)

    summary = data["Budget Summary"]

    lines = [
        "### Budget performance",

        "The following results come from "
        "the confirmed budget comparison.",

        "\n| Budget indicator | Result |",
        "|---|---:|"
    ]

    def render_budget_value(key, value):

        label = str(key).replace(
            "|", "/"
        ).replace("\n", " ")

        if isinstance(value, bool):

            result = (
                "Yes" if value else "No"
            )

        elif isinstance(value, (int, float)):

            lower = label.lower()

            if any(
                word in lower
                for word in [
                    "%",
                    "percentage",
                    "margin",
                    "rate",
                    "utilisation"
                ]
            ):

                result = format_percent(value)

            elif any(
                word in lower
                for word in [
                    "count",
                    "records",
                    "months",
                    "periods",
                    "accounts"
                ]
            ):

                result = f"{value:,.0f}"

            else:

                result = format_money(
                    value,
                    currency
                )

        elif value is None:

            result = "N/A"

        else:

            result = str(value).replace(
                "|", "/"
            ).replace("\n", " ")

        return f"| {label} | {result} |"

    for key, value in summary.items():

        if not isinstance(
            value,
            (dict, list)
        ):

            lines.append(
                render_budget_value(
                    key,
                    value
                )
            )

    lines.extend([
        "\n**Management interpretation**",

        "Investigate material unfavourable "
        "variances at account and department "
        "level in Budget & Actuals.",

        "A favourable aggregate result can "
        "conceal adverse individual cost "
        "or revenue movements.",

        "\nBudget variances do not independently "
        "establish their underlying business causes."
    ])

    return "\n".join(lines)


# ==========================================
# FORECAST INTELLIGENCE
# ==========================================

def generate_forecast_response(context):

    data = get_module_data(
        context,
        "Forecast"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Forecast"
        )

    currency = get_currency(context)

    summary = data[
        "Forecast Summary"
    ]

    lines = [
        "### Financial forecast",

        f"Method: **{data['Forecast Method']}**.",

        f"Forecast horizon: "
        f"**{data['Forecast Horizon']} months**.",

        f"Assumption source: "
        f"{data['Assumption Source']}.",

        "\n| Projected indicator | Result |",
        "|---|---:|"
    ]

    for metric in [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "EBIT",
        "Net Profit"
    ]:

        lines.append(
            f"| {metric} | "
            f"{format_money(summary.get(metric), currency)} |"
        )

    for metric in [
        "Gross Margin",
        "EBITDA Margin",
        "Net Profit Margin"
    ]:

        lines.append(
            f"| {metric} | "
            f"{format_percent(summary.get(metric))} |"
        )

    assumptions = data.get(
        "Effective Driver Assumptions"
    )

    if assumptions:

        lines.append(
            "\n**Effective model assumptions**"
        )

        for key, value in assumptions.items():

            label = key.replace(
                "_", " "
            ).title()

            lines.append(
                f"- {label}: "
                f"{format_percent(value)}."
            )

    readiness = data.get(
        "Forecast Readiness",
        {}
    )

    warnings = readiness.get(
        "Warnings",
        []
    )

    if warnings:

        lines.append(
            "\n**Forecast limitations**"
        )

        for warning in warnings:

            lines.append(
                f"- {warning}"
            )

    lines.append(
        "\nThese are conditional projections, "
        "not guaranteed financial outcomes. "
        "Review assumptions and historical "
        "backtesting before using the forecast "
        "for management decisions."
    )

    return "\n".join(lines)


# ==========================================
# SCENARIO INTELLIGENCE
# ==========================================

def generate_scenario_response(context):

    data = get_module_data(
        context,
        "Scenarios"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Scenarios"
        )

    currency = get_currency(context)

    comparison = data[
        "Scenario Comparison"
    ]

    lines = [
        "### Strategic scenario comparison",

        f"Forecast horizon: "
        f"**{data['Scenario Horizon']} months**.",

        f"Assumption source: "
        f"{data['Assumption Source']}.",

        "\n| Scenario | Revenue | EBITDA | Net profit |",
        "|---|---:|---:|---:|"
    ]

    for scenario in comparison:

        lines.append(
            f"| {scenario.get('Scenario')} | "
            f"{format_money(scenario.get('Revenue'), currency)} | "
            f"{format_money(scenario.get('EBITDA'), currency)} | "
            f"{format_money(scenario.get('Net Profit'), currency)} |"
        )

    valid = [
        scenario
        for scenario in comparison
        if numeric_value(
            scenario.get("Net Profit")
        ) is not None
    ]

    if valid:

        lowest = min(
            valid,
            key=lambda row: row["Net Profit"]
        )

        highest = max(
            valid,
            key=lambda row: row["Net Profit"]
        )

        spread = (
            highest["Net Profit"]
            - lowest["Net Profit"]
        )

        lines.extend([
            "\n**Scenario exposure**",

            f"- Lowest projected net profit: "
            f"{lowest['Scenario']} — "
            f"{format_money(lowest['Net Profit'], currency)}.",

            f"- Highest projected net profit: "
            f"{highest['Scenario']} — "
            f"{format_money(highest['Net Profit'], currency)}.",

            f"- Profit range between tested "
            f"scenarios: "
            f"{format_money(spread, currency)}."
        ])

    lines.append(
        "\nThese results compare the configured "
        "scenarios only. They are not absolute "
        "best-case or worst-case outcomes. "
        "No scenario probabilities are assigned."
    )

    return "\n".join(lines)


# ==========================================
# RISK INTELLIGENCE
# ==========================================

def generate_risk_response(context):

    data = get_module_data(
        context,
        "Risk"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Risk"
        )

    summary = data[
        "Risk Summary"
    ]

    lines = [
        "### Financial risk intelligence",

        f"Monitoring status: "
        f"**{summary['Monitoring Status']}**.",

        f"- Total alerts: "
        f"{summary['Total Alerts']}.",

        f"- Critical alerts: "
        f"{summary['Critical Alerts']}.",

        f"- High alerts: "
        f"{summary['High Alerts']}.",

        f"- Medium alerts: "
        f"{summary['Medium Alerts']}."
    ]

    alerts = data[
        "Priority Risk Alerts"
    ]

    if alerts:

        lines.append(
            "\n**Priority investigation areas**"
        )

        seen = set()

        for alert in alerts:

            identity = (
                alert["Risk Indicator"],
                alert["Account"]
            )

            if identity in seen:
                continue

            seen.add(identity)

            lines.extend([
                f"\n**{alert['Severity']} — "
                f"{alert['Risk Indicator']}**",

                f"Account: {alert['Account']}. "
                f"Period: {alert['Period']}.",

                alert["Explanation"],

                f"Recommended action: "
                f"{alert['Recommended Action']}"
            ])

            if len(seen) >= 5:
                break

    lines.extend([
        "\n**Statistical monitoring coverage**",

        f"{data['Eligible Anomaly Accounts']} "
        f"of {data['Monitored Accounts']} "
        "accounts have sufficient historical "
        "observations for anomaly monitoring.",

        "\nAlerts identify investigation priorities. "
        "They do not establish fraud, insolvency "
        "or the probability of financial distress."
    ])

    return "\n".join(lines)


# ==========================================
# FINANCIAL CONTROLS
# ==========================================

def generate_controls_response(context):

    data = get_module_data(
        context,
        "Controls"
    )

    if data is None:

        return unavailable_module_response(
            context,
            "Controls"
        )

    lines = [
        "### Financial control assessment",

        f"- Passed controls: "
        f"{data['Passed Controls']}.",

        f"- Controls requiring review: "
        f"{data['Review Controls']}.",

        f"- Failed controls: "
        f"{data['Failed Controls']}.",

        "\n| Control | Status |",
        "|---|---|"
    ]

    for control in data[
        "Financial Controls"
    ]:

        lines.append(
            f"| {control['Control']} | "
            f"{control['Status']} |"
        )

    for control in data[
        "Financial Controls"
    ]:

        if control["Status"] != "PASS":

            lines.append(
                f"\n**{control['Control']}:** "
                f"{control['Details']}"
            )

    lines.append(
        "\nPassing internal financial controls "
        "does not establish that the uploaded "
        "records are complete, audited or compliant "
        "with applicable accounting standards."
    )

    return "\n".join(lines)


# ==========================================
# UNSUPPORTED FINANCIAL QUESTIONS
# ==========================================

def generate_unavailable_response(context):

    return (
        "### Additional financial data required\n\n"

        "The current platform cannot reliably "
        "answer this question from its available "
        "income statement context.\n\n"

        "| Analysis | Additional information required |\n"
        "|---|---|\n"
        "| Liquidity | Cash balances and current liabilities |\n"
        "| Cash flow | Cash movements and opening balances |\n"
        "| Working capital | Receivables, payables and inventory |\n"
        "| Leverage | Debt and equity balances |\n"
        "| Customer concentration | Customer-level revenue |\n"
        "| Customer churn | Customer acquisition and retention records |\n"
        "| Fraud investigation | Transaction-level evidence and supporting documents |\n\n"

        "I will not estimate these indicators "
        "without sufficient supporting data."
    )


# ==========================================
# EXECUTIVE MANAGEMENT SUMMARY
# ==========================================

def generate_executive_response(context):

    company = context.get(
        "Company",
        {}
    ).get(
        "Name",
        "Company"
    )

    sections = [
        f"# Executive financial summary — {company}",

        generate_performance_response(
            context
        ),

        generate_revenue_response(
            context
        ),

        generate_cost_response(
            context
        )
    ]

    if get_module(
        context,
        "Budget"
    ).get("available"):

        sections.append(
            generate_budget_response(
                context
            )
        )

    sections.extend([
        generate_forecast_response(
            context
        ),

        generate_risk_response(
            context
        ),

        generate_controls_response(
            context
        ),

        "### Management priorities\n\n"

        "1. Investigate material financial "
        "variances and high-severity alerts.\n"

        "2. Validate forecast assumptions "
        "against operational business drivers.\n"

        "3. Review revenue concentration and "
        "operating cost commitments.\n"

        "4. Resolve data quality and reporting "
        "coverage limitations before relying "
        "on financial conclusions."
    ])

    return "\n\n---\n\n".join(
        sections
    )


# ==========================================
# GENERAL FALLBACK
# ==========================================

def generate_unknown_response():

    lines = [
        "I could not reliably identify the "
        "financial analysis required.",

        "\nLocal CFO mode supports the "
        "following types of questions:"
    ]

    for question in SUGGESTED_QUESTIONS:

        lines.append(
            f"- {question}"
        )

    lines.append(
        "\nRephrase your question using one "
        "of these financial topics."
    )

    return "\n".join(lines)


# ==========================================
# UNIFIED LOCAL CFO ASSISTANT
# ==========================================

def answer_financial_question(
    question,
    context
):

    if not str(question).strip():

        raise ValueError(
            "Enter a financial question."
        )

    if not isinstance(context, dict):

        raise ValueError(
            "A valid financial context is required."
        )

    intents = detect_question_intents(
        question
    )

    handlers = {
        "Executive": generate_executive_response,
        "Performance": generate_performance_response,
        "Revenue": generate_revenue_response,
        "Costs": generate_cost_response,
        "Budget": generate_budget_response,
        "Forecast": generate_forecast_response,
        "Scenarios": generate_scenario_response,
        "Risk": generate_risk_response,
        "Controls": generate_controls_response,
        "Unavailable": generate_unavailable_response
    }

    sections = []

    sources = []

    for intent in intents:

        if intent == "Unknown":

            sections.append(
                generate_unknown_response()
            )

            continue

        sections.append(
            handlers[intent](context)
        )

        if intent == "Executive":

            sources.extend([
                module["source"]
                for module in context.get(
                    "Financial Modules",
                    {}
                ).values()
                if module.get("available")
            ])

        elif intent != "Unavailable":

            module = get_module(
                context,
                intent
            )

            if module.get("available"):

                sources.append(
                    module["source"]
                )

    # Local mode does not execute new custom
    # calculations based on free-text assumptions.

    if any(
        intent in [
            "Forecast",
            "Scenarios"
        ]
        for intent in intents
    ):

        sections.append(
            "**Calculation scope:** This response "
            "uses the forecast or scenarios already "
            "included in the financial context. "
            "Custom assumptions in your question "
            "have not been applied automatically. "
            "Configure them in Forecasting or "
            "Scenario Lab."
        )

    sections.append(
        "**Analysis mode:** Local financial "
        "intelligence. Results are derived from "
        "uploaded data and deterministic rules."
    )

    return {
        "Question": str(question).strip(),
        "Answer": "\n\n".join(sections),
        "Intents": intents,
        "Sources": list(
            dict.fromkeys(sources)
        ),
        "Mode": "Local Intelligence",
        "External API Used": False
    }
