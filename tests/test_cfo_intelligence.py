
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from core.data_mapper import (
    standardise_financial_data
)

from core.account_classifier import (
    generate_account_mapping,
    apply_account_mapping
)

from core.financial_context import (
    make_json_safe,
    build_financial_context,
    summarise_context_availability,
    select_financial_context,
    serialise_financial_context
)

from core.cfo_engine import (
    detect_question_intents,
    answer_financial_question,
    format_money,
    format_percent
)

from core.ai_cfo_engine import (
    determine_relevant_modules,
    prepare_external_context,
    generate_external_request_preview,
    generate_ai_cfo_response,
    answer_hybrid_cfo_question,
    validate_ai_question,
    classify_ai_error
)


ROOT = Path(__file__).resolve().parent.parent


# ==========================================
# TEST DATA FIXTURES
# ==========================================

def load_classified_data(filename):

    raw = pd.read_csv(
        ROOT / "data" / filename
    )

    standardised = standardise_financial_data(
        df=raw,
        date_column="Transaction Date",
        account_column="Account Name",
        amount_column="Amount",
        department_column="Department",
        date_format="%Y-%m-%d"
    )

    mapping = generate_account_mapping(
        standardised
    )

    mapping.loc[
        mapping["Account"].eq("Tax Expense"),
        "Final Category"
    ] = "Income Tax"

    mapping["Approved"] = True

    return apply_account_mapping(
        standardised,
        mapping
    )


@pytest.fixture(scope="module")
def actual_data():

    return load_classified_data(
        "sample_financial_data.csv"
    )


@pytest.fixture(scope="module")
def budget_data():

    return load_classified_data(
        "sample_budget_data.csv"
    )


@pytest.fixture(scope="module")
def context(actual_data):

    return build_financial_context(
        df=actual_data,
        company="NovaPay Technologies",
        industry="General Corporate",
        currency="EUR"
    )


@pytest.fixture(scope="module")
def budget_context(
    actual_data,
    budget_data
):

    return build_financial_context(
        df=actual_data,
        company="NovaPay Technologies",
        industry="General Corporate",
        currency="EUR",
        budget_df=budget_data
    )


# ==========================================
# JSON SERIALISATION TESTS
# ==========================================

def test_numpy_integer():

    assert make_json_safe(
        np.int64(100)
    ) == 100


def test_numpy_float():

    assert make_json_safe(
        np.float64(12.5)
    ) == 12.5


@pytest.mark.parametrize(
    "value",
    [
        np.nan,
        np.inf,
        -np.inf,
        pd.NA,
        pd.NaT
    ]
)
def test_missing_values(value):

    assert make_json_safe(value) is None


def test_period_serialisation():

    period = pd.Period(
        "2026-03",
        freq="M"
    )

    assert make_json_safe(
        period
    ) == "2026-03"


def test_dataframe_serialisation():

    frame = pd.DataFrame({
        "Revenue": [100, 200]
    })

    result = make_json_safe(frame)

    assert result == [
        {"Revenue": 100},
        {"Revenue": 200}
    ]


def test_strict_json(context):

    serialised = serialise_financial_context(
        context
    )

    parsed = json.loads(serialised)

    assert parsed["Company"]["Name"] == (
        "NovaPay Technologies"
    )

    assert "NaN" not in serialised

    assert "Infinity" not in serialised


# ==========================================
# FINANCIAL CONTEXT ACCURACY
# ==========================================

def test_company_configuration(context):

    company = context["Company"]

    assert company["Name"] == (
        "NovaPay Technologies"
    )

    assert company["Reporting Currency"] == "EUR"


def test_financial_module_count(context):

    assert len(
        context["Financial Modules"]
    ) == 8


@pytest.mark.parametrize(
    "metric, expected",
    [
        ("Revenue", 525000),
        ("Gross Profit", 405000),
        ("EBITDA", 158000),
        ("EBIT", 149000),
        ("Net Profit", 107000)
    ]
)
def test_financial_accuracy(
    context,
    metric,
    expected
):

    summary = context[
        "Financial Modules"
    ]["Performance"]["data"][
        "Financial Summary"
    ]

    assert summary[metric] == pytest.approx(
        expected
    )


def test_revenue_growth(context):

    changes = context[
        "Financial Modules"
    ]["Performance"]["data"][
        "First-to-Last Period Changes"
    ]

    assert changes["Revenue"][
        "Percentage Change"
    ] == pytest.approx(
        (195000 - 155000)
        / 155000 * 100
    )


def test_ebitda_growth(context):

    changes = context[
        "Financial Modules"
    ]["Performance"]["data"][
        "First-to-Last Period Changes"
    ]

    assert changes["EBITDA"][
        "Percentage Change"
    ] == pytest.approx(
        (63000 - 43000)
        / 43000 * 100
    )


def test_operating_cost_context(context):

    costs = context[
        "Financial Modules"
    ]["Costs"]["data"]

    assert costs[
        "Total Operating Expenses"
    ] == pytest.approx(247000)

    largest = costs[
        "Largest Operating Expense"
    ]

    assert largest["Account"] == (
        "Staff Salaries"
    )

    assert largest["Cost"] == pytest.approx(
        140000
    )


def test_risk_context(context):

    risk = context[
        "Financial Modules"
    ]["Risk"]["data"]

    assert risk["Total Risk Alerts"] == 3

    assert risk[
        "Eligible Anomaly Accounts"
    ] == 0


def test_missing_budget(context):

    budget = context[
        "Financial Modules"
    ]["Budget"]

    assert budget["available"] is False

    assert budget["data"] is None


def test_confirmed_budget(budget_context):

    budget = budget_context[
        "Financial Modules"
    ]["Budget"]

    assert budget["available"] is True

    assert budget["data"][
        "Budget Summary"
    ]


def test_forecast_context(context):

    forecast = context[
        "Financial Modules"
    ]["Forecast"]

    assert forecast["available"] is True

    assert forecast["data"][
        "Forecast Horizon"
    ] == 6

    assert len(
        forecast["data"]["Monthly Forecast"]
    ) == 6


def test_scenario_context(context):

    scenarios = context[
        "Financial Modules"
    ]["Scenarios"]

    assert scenarios["available"] is True

    comparison = scenarios["data"][
        "Scenario Comparison"
    ]

    assert len(comparison) == 3

    assert {
        row["Scenario"]
        for row in comparison
    } == {
        "Base Case",
        "Bull Case",
        "Bear Case"
    }


def test_unavailable_financial_data(context):

    availability = context[
        "Data Availability"
    ]

    assert availability[
        "Income Statement Analysis"
    ] is True

    assert availability[
        "Balance Sheet Analysis"
    ] is False

    assert availability[
        "Cash Flow Analysis"
    ] is False

    assert availability[
        "Working Capital Analysis"
    ] is False


def test_module_availability(context):

    availability = (
        summarise_context_availability(
            context
        )
    )

    assert len(availability) == 8

    assert availability[
        "Status"
    ].eq("Available").sum() == 7


# ==========================================
# CONTEXT SELECTION AND PRIVACY
# ==========================================

def test_select_context_modules(context):

    selected = select_financial_context(
        context,
        modules=["Risk", "Controls"]
    )

    assert set(
        selected["Financial Modules"]
    ) == {
        "Risk",
        "Controls"
    }


def test_company_name_masking(context):

    selected = select_financial_context(
        context,
        modules=["Performance"],
        anonymise_company=True
    )

    assert selected["Company"]["Name"] == (
        "Anonymised Company"
    )

    assert context["Company"]["Name"] == (
        "NovaPay Technologies"
    )


def test_invalid_context_module(context):

    with pytest.raises(ValueError):

        select_financial_context(
            context,
            modules=["Invalid Module"]
        )


def test_external_request_preview(context):

    preview = generate_external_request_preview(
        context=context,
        question="What are our biggest risks?"
    )

    assert preview[
        "Company Name Masked"
    ] is True

    assert "Risk" in preview[
        "Selected Modules"
    ]

    assert preview[
        "Context Characters"
    ] > 0

    assert "account names" in preview[
        "Privacy Notice"
    ]


def test_context_size_limit(context):

    with patch(
        "core.ai_cfo_engine.MAX_CONTEXT_CHARACTERS",
        10
    ):

        with pytest.raises(ValueError):

            prepare_external_context(
                context=context,
                question="Prepare a board summary"
            )


# ==========================================
# LOCAL INTENT RECOGNITION
# ==========================================

@pytest.mark.parametrize(
    "question, expected",
    [
        (
            "What are our biggest risks?",
            "Risk"
        ),
        (
            "Which costs should I investigate?",
            "Costs"
        ),
        (
            "Are we exceeding our budget?",
            "Budget"
        ),
        (
            "What is our projected profitability?",
            "Forecast"
        ),
        (
            "Compare our scenarios",
            "Scenarios"
        ),
        (
            "Prepare a board summary",
            "Executive"
        ),
        (
            "What is my cash position?",
            "Unavailable"
        ),
        (
            "How reliable is my financial data?",
            "Controls"
        ),
        (
            "Show profit margins",
            "Performance"
        ),
        (
            "Show revenue growth",
            "Revenue"
        ),
        (
            "Hello there",
            "Unknown"
        )
    ]
)
def test_question_intents(
    question,
    expected
):

    assert expected in detect_question_intents(
        question
    )


# ==========================================
# LOCAL CFO FINANCIAL RESPONSES
# ==========================================

def test_local_performance_answer(context):

    result = answer_financial_question(
        "Show profitability",
        context
    )

    assert "€525,000.00" in result["Answer"]

    assert "€107,000.00" in result["Answer"]

    assert result[
        "External API Used"
    ] is False


def test_local_cost_answer(context):

    result = answer_financial_question(
        "Which costs should I investigate?",
        context
    )

    assert "Staff Salaries" in result["Answer"]

    assert "€140,000.00" in result["Answer"]


def test_local_risk_answer(context):

    result = answer_financial_question(
        "What are our biggest risks?",
        context
    )

    assert "Total alerts: 3" in result["Answer"]

    assert "Product Sales" in result["Answer"]


def test_local_missing_budget(context):

    result = answer_financial_question(
        "Show budget performance",
        context
    )

    assert "unavailable" in (
        result["Answer"].lower()
    )


def test_local_budget_answer(budget_context):

    result = answer_financial_question(
        "Show budget performance",
        budget_context
    )

    assert "confirmed budget comparison" in (
        result["Answer"]
    )


def test_local_forecast_answer(context):

    result = answer_financial_question(
        "Show forecast profitability",
        context
    )

    assert "6 months" in result["Answer"]

    assert "conditional projections" in (
        result["Answer"]
    )


def test_local_scenario_answer(context):

    result = answer_financial_question(
        "Compare our scenarios",
        context
    )

    for scenario in [
        "Base Case",
        "Bull Case",
        "Bear Case"
    ]:

        assert scenario in result["Answer"]


def test_local_unavailable_answer(context):

    result = answer_financial_question(
        "What is my cash position?",
        context
    )

    assert "Additional financial data required" in (
        result["Answer"]
    )

    assert result["Sources"] == []


def test_local_executive_answer(context):

    result = answer_financial_question(
        "Prepare a board summary",
        context
    )

    assert "Executive financial summary" in (
        result["Answer"]
    )

    assert "Management priorities" in (
        result["Answer"]
    )

    assert "€525,000.00" in result["Answer"]


def test_local_unknown_answer(context):

    result = answer_financial_question(
        "Hello there",
        context
    )

    assert "could not reliably identify" in (
        result["Answer"]
    )


def test_local_empty_question(context):

    with pytest.raises(ValueError):

        answer_financial_question(
            "",
            context
        )


# ==========================================
# FINANCIAL FORMATTING
# ==========================================

def test_currency_format():

    assert format_money(
        525000,
        "EUR"
    ) == "€525,000.00"


def test_negative_currency_format():

    assert format_money(
        -1000,
        "GBP"
    ) == "-£1,000.00"


def test_missing_currency_value():

    assert format_money(None) == "N/A"


def test_percentage_format():

    assert format_percent(
        20.38095
    ) == "20.38%"


# ==========================================
# AI CONTEXT ROUTING
# ==========================================

@pytest.mark.parametrize(
    "question, expected",
    [
        (
            "What are our biggest risks?",
            "Risk"
        ),
        (
            "Show budget performance",
            "Budget"
        ),
        (
            "Show forecast profitability",
            "Forecast"
        ),
        (
            "Compare our scenarios",
            "Scenarios"
        )
    ]
)
def test_ai_context_routing(
    question,
    expected
):

    modules = determine_relevant_modules(
        question
    )

    assert expected in modules

    assert len(modules) < 8


def test_executive_context_routing():

    modules = determine_relevant_modules(
        "Prepare a board summary"
    )

    assert len(modules) == 8


# ==========================================
# QUESTION VALIDATION
# ==========================================

@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        None,
        123,
        "a" * 4001
    ]
)
def test_invalid_ai_question(question):

    with pytest.raises(ValueError):

        validate_ai_question(question)


# ==========================================
# EXTERNAL CONSENT ENFORCEMENT
# ==========================================

def test_direct_api_consent_required(context):

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as client:

        with pytest.raises(PermissionError):

            generate_ai_cfo_response(
                question="Show profitability",
                context=context,
                api_key="test-key",
                consent=False
            )

        client.assert_not_called()


def test_hybrid_no_consent(context):

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as client:

        result = answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Generative AI",
            api_key="test-key",
            consent=False
        )

        assert result["Fallback Used"] is True

        assert result[
            "External Request Attempted"
        ] is False

        assert result[
            "External API Used"
        ] is False

        client.assert_not_called()


def test_local_mode_never_calls_api(context):

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as client:

        result = answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Local Intelligence"
        )

        assert result["Fallback Used"] is False

        assert result[
            "External API Used"
        ] is False

        client.assert_not_called()


def test_missing_api_key(
    context,
    monkeypatch
):

    monkeypatch.delenv(
        "OPENAI_API_KEY",
        raising=False
    )

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as client:

        result = answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Generative AI",
            consent=True
        )

        assert result["Fallback Used"] is True

        assert result[
            "External Request Attempted"
        ] is False

        client.assert_not_called()


# ==========================================
# MOCKED EXTERNAL API TESTS
# ==========================================

def test_successful_mocked_api(context):

    mock_response = SimpleNamespace(
        output_text=(
            "Recorded net profit is €107,000."
        ),
        usage=SimpleNamespace(
            input_tokens=1000,
            output_tokens=100
        ),
        status="completed"
    )

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as mock_client:

        client = (
            mock_client.return_value
            .__enter__.return_value
        )

        client.responses.create.return_value = (
            mock_response
        )

        result = answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Generative AI",
            api_key="test-key",
            consent=True
        )

        assert result[
            "External API Used"
        ] is True

        assert result["Fallback Used"] is False

        assert result["Input Tokens"] == 1000

        assert result["Output Tokens"] == 100

        assert "€107,000" in result["Answer"]

        request = (
            client.responses.create
            .call_args.kwargs
        )

        assert request["store"] is False

        payload = json.loads(
            request["input"]
        )

        assert payload[
            "financial_evidence"
        ]["Company"]["Name"] == (
            "Anonymised Company"
        )

        assert "test-key" not in request[
            "input"
        ]


def test_api_failure_fallback(context):

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as mock_client:

        client = (
            mock_client.return_value
            .__enter__.return_value
        )

        client.responses.create.side_effect = (
            RuntimeError(
                "Sensitive internal error"
            )
        )

        result = answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Generative AI",
            api_key="test-key",
            consent=True
        )

        assert result["Fallback Used"] is True

        assert result["Mode"] == (
            "Local Intelligence"
        )

        assert "€107,000.00" in result["Answer"]

        assert "Sensitive internal error" not in (
            result["Fallback Reason"]
        )


def test_empty_api_response(context):

    with patch(
        "core.ai_cfo_engine.OpenAI"
    ) as mock_client:

        client = (
            mock_client.return_value
            .__enter__.return_value
        )

        client.responses.create.return_value = (
            SimpleNamespace(output_text="")
        )

        result = answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Generative AI",
            api_key="test-key",
            consent=True
        )

        assert result["Fallback Used"] is True


def test_safe_error_classification():

    error = RuntimeError(
        "Secret API credential"
    )

    message = classify_ai_error(error)

    assert "Secret API credential" not in message


def test_fallback_disabled(context):

    with pytest.raises(PermissionError):

        answer_hybrid_cfo_question(
            question="Show profitability",
            context=context,
            mode="Generative AI",
            api_key="test-key",
            consent=False,
            fallback_to_local=False
        )
