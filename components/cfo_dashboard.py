
import hashlib
import json

import pandas as pd
import streamlit as st

from components.ui import render_section

from core.financial_context import (
    build_financial_context,
    summarise_context_availability,
    serialise_financial_context
)

from core.cfo_engine import (
    SUGGESTED_QUESTIONS
)

from core.ai_cfo_engine import (
    DEFAULT_AI_MODEL,
    MAX_QUESTION_LENGTH,
    is_api_key_available,
    determine_relevant_modules,
    generate_external_request_preview,
    answer_hybrid_cfo_question
)

from core.budget_manager import (
    get_confirmed_budget
)


# ==========================================
# SESSION MANAGEMENT
# ==========================================

def initialise_cfo_session():

    defaults = {
        "cfo_messages": [],
        "cfo_context": None,
        "cfo_context_signature": None,
        "cfo_pending_question": None,
        "cfo_pending_request": None,
        "cfo_widget_version": 0
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = value


def clear_cfo_workspace():

    st.session_state["cfo_messages"] = []

    st.session_state["cfo_context"] = None

    st.session_state[
        "cfo_context_signature"
    ] = None

    st.session_state[
        "cfo_pending_question"
    ] = None

    st.session_state[
        "cfo_pending_request"
    ] = None

    st.session_state[
        "cfo_widget_version"
    ] = st.session_state.get(
        "cfo_widget_version",
        0
    ) + 1


def clear_cfo_conversation():

    st.session_state["cfo_messages"] = []

    st.session_state[
        "cfo_pending_question"
    ] = None

    st.session_state[
        "cfo_pending_request"
    ] = None

    st.session_state[
        "cfo_widget_version"
    ] += 1


# ==========================================
# FINANCIAL CONTEXT SIGNATURE
# ==========================================

def generate_cfo_signature(
    df,
    company,
    industry,
    currency,
    budget_df=None,
    settings=None
):

    digest = hashlib.sha256()

    digest.update(
        pd.util.hash_pandas_object(
            df,
            index=True
        ).values.tobytes()
    )

    if budget_df is not None:

        digest.update(
            pd.util.hash_pandas_object(
                budget_df,
                index=True
            ).values.tobytes()
        )

    configuration = {
        "Company": company,
        "Industry": industry,
        "Currency": currency,
        "Settings": settings or {}
    }

    digest.update(
        json.dumps(
            configuration,
            sort_keys=True,
            default=str
        ).encode("utf-8")
    )

    return digest.hexdigest()


# ==========================================
# FORECAST CONTEXT SETTINGS
# ==========================================

def render_cfo_financial_settings():

    with st.expander(
        "Financial Context Configuration",
        expanded=False
    ):

        st.caption(
            "These assumptions apply to the "
            "CFO Assistant's own financial context. "
            "They do not automatically inherit "
            "settings from Forecasting or Scenario Lab."
        )

        horizon = st.selectbox(
            "Forecast horizon",
            options=[3, 6, 12],
            index=1,
            format_func=lambda value: (
                f"{value} months"
            ),
            key="cfo_forecast_horizon"
        )

        method = st.selectbox(
            "Forecast methodology",
            options=[
                "Driver-Based",
                "Historical Average",
                "Linear Trend"
            ],
            key="cfo_forecast_method"
        )

        assumptions = None

        if method == "Driver-Based":

            c1, c2 = st.columns(2)

            revenue_growth = c1.number_input(
                "Monthly revenue growth (%)",
                min_value=-99.0,
                max_value=100.0,
                value=5.0,
                step=1.0,
                key="cfo_revenue_growth"
            )

            gross_margin = c2.number_input(
                "Gross margin (%)",
                min_value=0.0,
                max_value=100.0,
                value=77.0,
                step=1.0,
                key="cfo_gross_margin"
            )

            c3, c4 = st.columns(2)

            opex_growth = c3.number_input(
                "Monthly OPEX growth (%)",
                min_value=-99.0,
                max_value=100.0,
                value=2.0,
                step=1.0,
                key="cfo_opex_growth"
            )

            tax_rate = c4.number_input(
                "Effective tax rate (%)",
                min_value=0.0,
                max_value=100.0,
                value=25.0,
                step=1.0,
                key="cfo_tax_rate"
            )

            assumptions = {
                "revenue_growth": revenue_growth,
                "gross_margin": gross_margin,
                "opex_growth": opex_growth,
                "tax_rate": tax_rate
            }

        st.caption(
            "Scenario comparisons use the engine's "
            "default illustrative scenarios. "
            "Risk analysis uses default monitoring "
            "thresholds."
        )

    return {
        "forecast_horizon": horizon,
        "forecast_method": method,
        "forecast_assumptions": assumptions
    }


# ==========================================
# FINANCIAL CONTEXT PREPARATION
# ==========================================

def prepare_cfo_context(
    df,
    company,
    industry,
    currency,
    settings
):

    budget_df = get_confirmed_budget(actual_df=df)

    signature = generate_cfo_signature(
        df=df,
        company=company,
        industry=industry,
        currency=currency,
        budget_df=budget_df,
        settings=settings
    )

    previous = st.session_state.get(
        "cfo_context_signature"
    )

    if (
        previous != signature
        or st.session_state.get(
            "cfo_context"
        ) is None
    ):

        clear_cfo_workspace()

        with st.spinner(
            "Preparing verified financial context..."
        ):

            context = build_financial_context(
                df=df,
                company=company,
                industry=industry,
                currency=currency,
                budget_df=budget_df,
                forecast_horizon=settings[
                    "forecast_horizon"
                ],
                forecast_method=settings[
                    "forecast_method"
                ],
                forecast_assumptions=settings[
                    "forecast_assumptions"
                ]
            )

        st.session_state[
            "cfo_context"
        ] = context

        st.session_state[
            "cfo_context_signature"
        ] = signature

    return st.session_state[
        "cfo_context"
    ]


# ==========================================
# CONTEXT STATUS
# ==========================================

def render_cfo_context_status(context):

    availability = (
        summarise_context_availability(
            context
        )
    )

    available = int(
        availability["Status"]
        .eq("Available")
        .sum()
    )

    data = context[
        "Data Availability"
    ]

    currency = context[
        "Company"
    ]["Reporting Currency"]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Financial Modules",
        f"{available}/{len(availability)}"
    )

    c2.metric(
        "Financial Records",
        data["Financial Records"]
    )

    c3.metric(
        "Reporting Months",
        data["Reporting Months"]
    )

    c4.metric(
        "Reporting Currency",
        currency
    )

    with st.expander(
        "Inspect Financial Knowledge Base",
        expanded=False
    ):

        st.dataframe(
            availability,
            use_container_width=True,
            hide_index=True
        )

        st.write(
            "**Data availability**"
        )

        st.json(
            data,
            expanded=False
        )

        st.write(
            "**Financial limitations**"
        )

        for limitation in context[
            "Global Limitations"
        ]:

            st.caption(
                f"• {limitation}"
            )

        st.download_button(
            "Download Financial Context",
            data=serialise_financial_context(
                context
            ).encode("utf-8"),
            file_name=(
                "TamFinance_Financial_Context.json"
            ),
            mime="application/json",
            key="cfo_context_download"
        )


# ==========================================
# INTELLIGENCE MODE CONFIGURATION
# ==========================================

def render_intelligence_settings():

    from core.deployment_config import external_ai_allowed

    if not external_ai_allowed():

        st.info(
            "Public demonstration mode. "
            "External AI is disabled. "
            "Local financial intelligence remains available."
        )

        return {
            "mode": "Local Intelligence",
            "api_key": None,
            "model": DEFAULT_AI_MODEL,
            "anonymise_company": True
        }

    mode = st.radio(
        "Intelligence mode",
        options=[
            "Local Intelligence",
            "Generative AI"
        ],
        horizontal=True,
        key="cfo_intelligence_mode"
    )

    settings = {
        "mode": mode,
        "api_key": None,
        "model": DEFAULT_AI_MODEL,
        "anonymise_company": True
    }

    if mode == "Local Intelligence":

        st.success(
            "Local Intelligence active. "
            "Financial analysis is performed "
            "without external API transmission."
        )

        return settings

    st.warning(
        "Generative AI sends your question "
        "and selected financial evidence "
        "to an external AI service. "
        "API usage may incur charges."
    )

    with st.expander(
        "Generative AI Configuration",
        expanded=True
    ):

        api_key = st.text_input(
            "OpenAI API key",
            type="password",
            placeholder="Enter your API key",
            key="cfo_api_key"
        )

        model = st.text_input(
            "AI model",
            value=DEFAULT_AI_MODEL,
            key="cfo_ai_model"
        )

        anonymise = st.checkbox(
            "Mask company name",
            value=True,
            key="cfo_mask_company"
        )

        st.caption(
            "Company-name masking does not "
            "remove account names, financial "
            "amounts or sensitive information "
            "contained in your question."
        )

        if is_api_key_available(api_key):

            st.success(
                "API credential is available. "
                "Live authentication has not "
                "been verified."
            )

        else:

            st.info(
                "No API key is available. "
                "The assistant can still "
                "operate in local mode."
            )

        settings.update({
            "api_key": api_key or None,
            "model": model,
            "anonymise_company": anonymise
        })

    return settings


# ==========================================
# CONVERSATION STORAGE
# ==========================================

def append_cfo_exchange(
    question,
    result
):

    st.session_state[
        "cfo_messages"
    ].append({
        "role": "user",
        "content": question
    })

    st.session_state[
        "cfo_messages"
    ].append({
        "role": "assistant",
        "content": result["Answer"],
        "metadata": {
            "Mode": result.get("Mode"),
            "Model": result.get("Model"),
            "Sources": result.get(
                "Sources",
                []
            ),
            "Fallback Used": result.get(
                "Fallback Used",
                False
            ),
            "Fallback Reason": result.get(
                "Fallback Reason"
            ),
            "External API Used": result.get(
                "External API Used",
                False
            ),
            "External Request Attempted": (
                result.get(
                    "External Request Attempted",
                    False
                )
            ),
            "External Data Sharing Status": (
                result.get(
                    "External Data Sharing Status"
                )
            ),
            "Input Tokens": result.get(
                "Input Tokens"
            ),
            "Output Tokens": result.get(
                "Output Tokens"
            ),
            "Response Status": result.get(
                "Response Status"
            )
        }
    })


# ==========================================
# RESPONSE METADATA
# ==========================================

def render_response_metadata(metadata):

    mode = metadata.get(
        "Mode",
        "Local Intelligence"
    )

    st.caption(
        f"Intelligence mode: {mode}"
    )

    if metadata.get("Fallback Used"):

        st.warning(
            "Local fallback activated: "
            + str(
                metadata.get(
                    "Fallback Reason",
                    "External analysis unavailable."
                )
            )
        )

    sharing_status = metadata.get(
        "External Data Sharing Status"
    )

    if sharing_status:

        st.warning(
            sharing_status
        )

    if metadata.get("External API Used"):

        st.caption(
            f"Model: "
            f"{metadata.get('Model', 'N/A')}"
        )

        st.caption(
            "AI-generated interpretation. "
            "Verify numerical claims against "
            "the financial dashboards."
        )

        response_status = metadata.get(
            "Response Status"
        )

        if response_status not in [
            None,
            "completed"
        ]:

            st.warning(
                "The external response may "
                "be incomplete."
            )

    sources = metadata.get(
        "Sources",
        []
    )

    if sources:

        with st.expander(
            "Financial evidence sources"
        ):

            for source in sources:

                st.write(
                    f"• {source}"
                )

            if metadata.get(
                "External API Used"
            ):

                st.caption(
                    "These are the available "
                    "context sources, not verified "
                    "claim-level citations."
                )

    input_tokens = metadata.get(
        "Input Tokens"
    )

    output_tokens = metadata.get(
        "Output Tokens"
    )

    if input_tokens is not None:

        st.caption(
            f"API input tokens: {input_tokens:,} "
            f"| Output tokens: "
            f"{output_tokens or 0:,}"
        )


# ==========================================
# CONVERSATION DISPLAY
# ==========================================

def render_cfo_conversation():

    messages = st.session_state[
        "cfo_messages"
    ]

    for message in messages:

        avatar = (
            "📊"
            if message["role"] == "assistant"
            else None
        )

        with st.chat_message(
            message["role"],
            avatar=avatar
        ):

            st.markdown(
                message["content"],
                unsafe_allow_html=False
            )

            if message["role"] == "assistant":

                render_response_metadata(
                    message.get(
                        "metadata",
                        {}
                    )
                )


# ==========================================
# SUGGESTED QUESTIONS
# ==========================================

def render_suggested_questions():

    render_section(
        "Suggested Financial Questions"
    )

    columns = st.columns(3)

    for index, question in enumerate(
        SUGGESTED_QUESTIONS
    ):

        with columns[index % 3]:

            if st.button(
                question,
                key=f"cfo_suggestion_{index}",
                use_container_width=True
            ):

                st.session_state[
                    "cfo_pending_question"
                ] = question

                st.rerun()


# ==========================================
# LOCAL QUESTION EXECUTION
# ==========================================

def execute_local_question(
    question,
    context
):

    with st.spinner(
        "Analysing financial evidence..."
    ):

        result = answer_hybrid_cfo_question(
            question=question,
            context=context,
            mode="Local Intelligence"
        )

    append_cfo_exchange(
        question,
        result
    )

    st.session_state[
        "cfo_pending_question"
    ] = None

    st.session_state[
        "cfo_pending_request"
    ] = None

    st.rerun()


# ==========================================
# EXTERNAL CONSENT GATEWAY
# ==========================================

def render_external_consent_gateway(
    question,
    context,
    settings
):

    render_section(
        "External AI Request Approval",
        "Review the financial information "
        "before authorising transmission."
    )

    st.write(
        "**Question:**",
        question
    )

    available_modules = list(
        context["Financial Modules"]
    )

    recommended_modules = [
        module
        for module in determine_relevant_modules(
            question
        )
        if module in available_modules
    ]

    request_id = hashlib.sha256(
        (
            question
            + st.session_state[
                "cfo_context_signature"
            ]
            + str(
                st.session_state[
                    "cfo_widget_version"
                ]
            )
        ).encode("utf-8")
    ).hexdigest()[:16]

    selected_modules = st.multiselect(
        "Financial modules to transmit",
        options=available_modules,
        default=recommended_modules,
        key=f"cfo_modules_{request_id}"
    )

    try:

        preview = (
            generate_external_request_preview(
                context=context,
                question=question,
                anonymise_company=settings[
                    "anonymise_company"
                ],
                modules=selected_modules
            )
        )

    except ValueError as error:

        st.error(
            str(error)
        )

        if st.button(
            "Answer Locally Instead",
            key=f"cfo_local_error_{request_id}"
        ):

            execute_local_question(
                question,
                context
            )

        if st.button(
            "Cancel Question",
            key=f"cfo_cancel_error_{request_id}"
        ):

            st.session_state[
                "cfo_pending_question"
            ] = None

            st.rerun()

        return

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Selected Modules",
        len(selected_modules)
    )

    c2.metric(
        "Context Characters",
        f"{preview['Context Characters']:,}"
    )

    c3.metric(
        "Company Name Masked",
        (
            "Yes"
            if preview["Company Name Masked"]
            else "No"
        )
    )

    st.warning(
        preview["Privacy Notice"]
    )

    with st.expander(
        "Inspect Exact Financial Context",
        expanded=False
    ):

        st.json(
            preview["Financial Context"],
            expanded=False
        )

    consent_signature = hashlib.sha256(
        json.dumps(
            {
                "Question": question,
                "Context": preview[
                    "Financial Context"
                ],
                "Model": settings["model"]
            },
            sort_keys=True,
            ensure_ascii=False
        ).encode("utf-8")
    ).hexdigest()[:20]

    with st.form(
        key=f"cfo_consent_{consent_signature}"
    ):

        consent = st.checkbox(
            "I authorise this question and "
            "the displayed financial context "
            "to be sent to OpenAI. I understand "
            "that API charges may apply."
        )

        submit = st.form_submit_button(
            "Approve and Generate AI Response",
            use_container_width=True
        )

    if submit:

        if not consent:

            st.error(
                "Explicit consent is required."
            )

        elif not is_api_key_available(
            settings["api_key"]
        ):

            st.error(
                "An API key is required. "
                "Enter a key or use local mode."
            )

        else:

            with st.spinner(
                "Generating financial AI analysis..."
            ):

                result = (
                    answer_hybrid_cfo_question(
                        question=question,
                        context=context,
                        mode="Generative AI",
                        api_key=settings[
                            "api_key"
                        ],
                        model=settings[
                            "model"
                        ],
                        consent=True,
                        anonymise_company=settings[
                            "anonymise_company"
                        ],
                        modules=selected_modules,
                        fallback_to_local=True
                    )
                )

            append_cfo_exchange(
                question,
                result
            )

            st.session_state[
                "cfo_pending_question"
            ] = None

            st.session_state[
                "cfo_pending_request"
            ] = None

            st.session_state[
                "cfo_widget_version"
            ] += 1

            st.rerun()

    left, right = st.columns(2)

    if left.button(
        "Answer Locally Instead",
        key=f"cfo_local_{request_id}",
        use_container_width=True
    ):

        execute_local_question(
            question,
            context
        )

    if right.button(
        "Cancel Question",
        key=f"cfo_cancel_{request_id}",
        use_container_width=True
    ):

        st.session_state[
            "cfo_pending_question"
        ] = None

        st.session_state[
            "cfo_widget_version"
        ] += 1

        st.rerun()


# ==========================================
# CONVERSATION EXPORT
# ==========================================

def export_cfo_conversation(
    context,
    messages
):

    company = context[
        "Company"
    ]["Name"]

    lines = [
        "# TamFinance CFO Conversation",
        "",
        f"Company: {company}",
        "",
        "Financial context generated: "
        + context["Generated At"],
        "",
        "This conversation is financial "
        "decision-support material and "
        "requires management verification."
    ]

    for message in messages:

        role = (
            "User"
            if message["role"] == "user"
            else "TamFinance CFO"
        )

        lines.extend([
            "",
            "---",
            "",
            f"## {role}",
            "",
            message["content"]
        ])

        metadata = message.get(
            "metadata",
            {}
        )

        if metadata:

            lines.extend([
                "",
                "Mode: "
                + str(
                    metadata.get("Mode")
                ),
                "",
                "Sources: "
                + ", ".join(
                    metadata.get(
                        "Sources",
                        []
                    )
                )
            ])

            if metadata.get(
                "External Data Sharing Status"
            ):

                lines.append(
                    metadata[
                        "External Data Sharing Status"
                    ]
                )

    return "\n".join(lines)


# ==========================================
# MAIN CFO DASHBOARD
# ==========================================

def render_cfo_dashboard(
    df,
    company,
    industry,
    currency
):

    initialise_cfo_session()

    if df is None or df.empty:

        clear_cfo_workspace()

        st.warning(
            "Upload, validate and approve "
            "your financial dataset in "
            "Financial Data Centre before "
            "using the CFO Assistant."
        )

        return

    render_section(
        "AI CFO Financial Workspace",
        f"{company} | {industry} | {currency}"
    )

    settings = render_cfo_financial_settings()

    try:

        context = prepare_cfo_context(
            df=df,
            company=company,
            industry=industry,
            currency=currency,
            settings=settings
        )

    except Exception as error:


        st.error(
            "Financial context could not "
            "be generated. Review the approved "
            "dataset and financial configuration."
        )

        return

    render_cfo_context_status(
        context
    )

    intelligence_settings = (
        render_intelligence_settings()
    )

    st.caption(
        "Each question is analysed independently "
        "against the current financial context. "
        "Conversation history is displayed but "
        "is not used for multi-turn reasoning."
    )

    messages = st.session_state[
        "cfo_messages"
    ]

    if messages:

        left, right = st.columns(2)

        if left.button(
            "Clear Conversation",
            use_container_width=True,
            key="cfo_clear_chat"
        ):

            clear_cfo_conversation()

            st.rerun()

        right.download_button(
            "Download Conversation",
            data=export_cfo_conversation(
                context,
                messages
            ).encode("utf-8"),
            file_name=(
                "TamFinance_CFO_Conversation.md"
            ),
            mime="text/markdown",
            use_container_width=True,
            key="cfo_download_chat"
        )

    pending = st.session_state.get(
        "cfo_pending_question"
    )

    if not messages and not pending:

        render_suggested_questions()

        with st.chat_message(
            "assistant",
            avatar="📊"
        ):

            st.markdown(
                "### Welcome to TamFinance AI CFO\n\n"
                "Your approved financial context "
                "is ready for analysis.\n\n"
                "Ask me about financial performance, "
                "revenue, operating costs, budgets, "
                "forecasts, scenarios or financial risks."
            )

    render_cfo_conversation()

    if pending:

        if intelligence_settings[
            "mode"
        ] == "Local Intelligence":

            execute_local_question(
                pending,
                context
            )

        else:

            render_external_consent_gateway(
                question=pending,
                context=context,
                settings=intelligence_settings
            )

        return

    question = st.chat_input(
        "Ask your CFO a financial question...",
        max_chars=MAX_QUESTION_LENGTH,
        key="cfo_chat_input"
    )

    if question:

        st.session_state[
            "cfo_pending_question"
        ] = question.strip()

        st.rerun()
