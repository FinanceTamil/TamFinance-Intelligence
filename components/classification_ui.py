
import hashlib

import pandas as pd
import streamlit as st

from core.account_classifier import (
    FINANCIAL_CATEGORIES,
    CATEGORY_GROUPS,
    generate_account_mapping,
    validate_account_mapping,
    apply_account_mapping
)

from components.ui import render_section
from core.export_security import secure_csv_export


# ==========================================
# CLASSIFICATION INTERFACE
# ==========================================

def render_account_classification(df):

    render_section(
        "06 — Intelligent Account Classification",
        "Review and approve financial account categories "
        "before generating financial statements."
    )

    # Identify the active dataset and mapping

    signature = hashlib.sha256(
        repr(
            st.session_state.get("mapping_signature")
        ).encode("utf-8")
    ).hexdigest()

    if (
        st.session_state.get("classification_signature")
        != signature
        or not isinstance(
            st.session_state.get("account_mapping"),
            pd.DataFrame
        )
    ):

        st.session_state["account_mapping"] = (
            generate_account_mapping(df)
        )

        st.session_state["classification_signature"] = (
            signature
        )

        st.session_state["classified_data"] = None

        st.session_state["classification_editor_version"] = (
            st.session_state.get(
                "classification_editor_version", 0
            ) + 1
        )

    if "classification_editor_version" not in st.session_state:

        st.session_state["classification_editor_version"] = 0

    mapping = st.session_state["account_mapping"].copy()

    # ==========================================
    # CLASSIFICATION SUMMARY
    # ==========================================

    total_accounts = len(mapping)

    recognised_accounts = int(
        (
            mapping["Suggested Category"]
            != "Unclassified"
        ).sum()
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Unique Financial Accounts",
        total_accounts
    )

    c2.metric(
        "Automatically Recognised",
        recognised_accounts
    )

    c3.metric(
        "Manual Classification Required",
        total_accounts - recognised_accounts
    )

    st.caption(
        "Suggestions are generated using explainable "
        "account classification rules. "
        "Review all categories before approval."
    )

    # ==========================================
    # CLASSIFICATION CONTROLS
    # ==========================================

    c1, c2 = st.columns(2)

    with c1:

        if st.button(
            "Approve All Classified Accounts",
            use_container_width=True
        ):

            mapping["Approved"] = (
                mapping["Final Category"]
                != "Unclassified"
            )

            st.session_state["account_mapping"] = (
                mapping.copy()
            )

            st.session_state["classified_data"] = None

            st.session_state[
                "classification_editor_version"
            ] += 1

            st.rerun()

    with c2:

        if st.button(
            "Reset Account Classifications",
            use_container_width=True
        ):

            st.session_state["account_mapping"] = (
                generate_account_mapping(df)
            )

            st.session_state["classified_data"] = None

            st.session_state[
                "classification_editor_version"
            ] += 1

            st.rerun()

    # ==========================================
    # INTERACTIVE CLASSIFICATION TABLE
    # ==========================================

    editor_key = (
        f"classification_editor_{signature}_"
        f'{st.session_state["classification_editor_version"]}'
    )

    edited_mapping = st.data_editor(

        mapping,

        use_container_width=True,

        hide_index=True,

        num_rows="fixed",

        key=editor_key,

        disabled=[
            "Account",
            "Records",
            "Total Amount",
            "Suggested Category",
            "Match Strength",
            "Matched Rule",
            "Statement"
        ],

        column_order=[
            "Account",
            "Total Amount",
            "Suggested Category",
            "Final Category",
            "Approved",
            "Match Strength",
            "Matched Rule",
            "Records"
        ],

        column_config={

            "Account": st.column_config.TextColumn(
                "Financial Account",
                width="medium"
            ),

            "Total Amount": st.column_config.NumberColumn(
                "Total Amount",
                format="%.2f"
            ),

            "Suggested Category":
                st.column_config.TextColumn(
                    "System Suggestion",
                    width="medium"
                ),

            "Final Category":
                st.column_config.SelectboxColumn(
                    "Final Classification",
                    options=FINANCIAL_CATEGORIES,
                    required=True,
                    width="medium"
                ),

            "Approved":
                st.column_config.CheckboxColumn(
                    "Approved",
                    default=False
                ),

            "Match Strength":
                st.column_config.TextColumn(
                    "Match Type"
                ),

            "Matched Rule":
                st.column_config.TextColumn(
                    "Classification Rule"
                )

        }
    )

    # ==========================================
    # DETECT CLASSIFICATION CHANGES
    # ==========================================

    changed_categories = (
        edited_mapping["Final Category"]
        != mapping["Final Category"]
    )

    edited_mapping.loc[
        changed_categories,
        "Approved"
    ] = False

    edited_mapping["Statement"] = (
        edited_mapping["Final Category"]
        .map(CATEGORY_GROUPS)
    )

    if not edited_mapping.equals(mapping):

        st.session_state["account_mapping"] = (
            edited_mapping.copy()
        )

        # Invalidate previously classified data

        st.session_state["classified_data"] = None

        # Refresh the editor using the updated mapping

        st.session_state[
            "classification_editor_version"
        ] += 1

        st.rerun()

    # ==========================================
    # CLASSIFICATION VALIDATION
    # ==========================================

    validation = validate_account_mapping(
        edited_mapping
    )

    render_section(
        "07 — Classification Controls",
        "Ensure every financial account has a valid "
        "and approved classification."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Accounts",
        validation["total_accounts"]
    )

    c2.metric(
        "Approved Accounts",
        validation["approved_accounts"]
    )

    c3.metric(
        "Unclassified Accounts",
        validation["unclassified_accounts"]
    )

    c4.metric(
        "Completion Rate",
        f'{validation["classification_rate"]:.1f}%'
    )

    st.progress(
        validation["classification_rate"] / 100
    )

    if not validation["ready_for_analysis"]:

        st.warning(
            "Some accounts require classification "
            "or approval."
        )

        with st.expander(
            "View Accounts Requiring Review"
        ):

            st.dataframe(
                validation["unresolved_accounts"],
                use_container_width=True,
                hide_index=True
            )

    else:

        st.success(
            "All financial accounts are classified "
            "and approved."
        )

    # ==========================================
    # APPLY CLASSIFICATIONS
    # ==========================================

    if st.button(

        "Confirm Classification & Prepare Financial Analysis",

        type="primary",

        use_container_width=True,

        disabled=not validation["ready_for_analysis"]

    ):

        classified_data = apply_account_mapping(
            df,
            edited_mapping
        )

        st.session_state["classified_data"] = (
            classified_data.copy()
        )

    # ==========================================
    # CLASSIFIED DATA PREVIEW
    # ==========================================

    classified_data = st.session_state.get(
        "classified_data"
    )

    if classified_data is not None:

        render_section(
            "08 — Financial Intelligence Dataset",
            "Your approved financial dataset is ready "
            "for the financial calculation engine."
        )

        st.success(
            "Account classifications successfully applied."
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Classified Records",
            len(classified_data)
        )

        c2.metric(
            "Financial Categories",
            classified_data["category"].nunique()
        )

        c3.metric(
            "Reporting Months",
            classified_data["period"].nunique()
        )

        # ==========================================
        # CATEGORY SUMMARY
        # ==========================================

        category_summary = (
            classified_data.groupby(
                ["statement", "category"],
                dropna=False
            )
            .agg(
                Records=("amount", "size"),
                Total_Amount=("amount", "sum")
            )
            .reset_index()
        )

        st.subheader("Financial Category Summary")

        st.dataframe(
            category_summary,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Total_Amount":
                    st.column_config.NumberColumn(
                        "Total Amount",
                        format="%.2f"
                    )
            }
        )

        with st.expander(
            "View Complete Classified Dataset"
        ):

            st.dataframe(
                classified_data,
                use_container_width=True,
                hide_index=True
            )

        st.download_button(
            "Download Classified Financial Dataset",
            data=secure_csv_export(classified_data, index=False),
            file_name="classified_financial_data.csv",
            mime="text/csv"
        )

        st.info(
            "Next stage: Automated financial statement "
            "generation and executive financial analytics."
        )
