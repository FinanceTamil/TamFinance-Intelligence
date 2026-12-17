
import hashlib

import pandas as pd
import streamlit as st

from core.financial_engine import PNL_CATEGORIES

from core.account_classifier import CATEGORY_GROUPS

from core.data_mapper import validate_financial_data

from core.budget_engine import (
    reconcile_budget_accounts,
    generate_budget_reconciliation
)


# ==========================================
# BUDGET SESSION MANAGEMENT
# ==========================================

def initialise_budget_session():

    defaults = {
        "budget_raw_data": None,
        "budget_standardised_data": None,
        "budget_classified_data": None,
        "budget_account_mapping": None,
        "budget_department_mapping": None,
        "budget_comparison": None,
        "budget_reconciliation": None,
        "budget_filename": None,
        "budget_confirmed": False,
        "budget_actual_signature": None,
        "budget_source_signature": None,
        "budget_upload_version": 0
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = value


# ==========================================
# DATASET FINGERPRINT
# ==========================================

def generate_dataset_signature(df):

    if df is None or df.empty:

        return None

    columns = [
        "date",
        "period",
        "account",
        "department",
        "amount",
        "category"
    ]

    missing = [
        column
        for column in columns
        if column not in df.columns
    ]

    if missing:

        raise ValueError(
            f"Missing signature columns: {missing}"
        )

    signature_data = (
        df[columns]
        .astype(str)
        .sort_values(columns)
        .reset_index(drop=True)
    )

    content = signature_data.to_csv(
        index=False
    ).encode("utf-8")

    return hashlib.sha256(
        content
    ).hexdigest()


# ==========================================
# INVALIDATE CONFIRMED BUDGET
# ==========================================

def invalidate_budget_confirmation():

    initialise_budget_session()

    st.session_state["budget_confirmed"] = False

    st.session_state["budget_classified_data"] = None

    st.session_state["budget_comparison"] = None

    st.session_state["budget_reconciliation"] = None


# ==========================================
# CLEAR BUDGET WORKSPACE
# ==========================================

def clear_budget_data():

    initialise_budget_session()

    fields = [
        "budget_raw_data",
        "budget_standardised_data",
        "budget_classified_data",
        "budget_account_mapping",
        "budget_department_mapping",
        "budget_comparison",
        "budget_reconciliation",
        "budget_filename",
        "budget_actual_signature",
        "budget_source_signature"
    ]

    for field in fields:

        st.session_state[field] = None

    st.session_state["budget_confirmed"] = False

    for key in list(st.session_state.keys()):

        if key.startswith("budget_saved_"):
            del st.session_state[key]

    st.session_state["budget_upload_version"] += 1


# ==========================================
# ACTUAL DATASET CONSISTENCY
# ==========================================

def synchronise_budget_workspace(actual_df):

    initialise_budget_session()

    current_signature = generate_dataset_signature(
        actual_df
    )

    previous_signature = st.session_state[
        "budget_actual_signature"
    ]

    if previous_signature != current_signature:

        clear_budget_data()

        st.session_state[
            "budget_actual_signature"
        ] = current_signature

        return False

    return True


# ==========================================
# SAVE RAW BUDGET DATA
# ==========================================

def save_budget_raw_data(
    df,
    filename,
    source_signature
):

    initialise_budget_session()

    if df is None or df.empty:

        raise ValueError(
            "Budget dataset cannot be empty."
        )

    if (
        source_signature
        != st.session_state[
            "budget_source_signature"
        ]
    ):

        invalidate_budget_confirmation()

        st.session_state[
            "budget_standardised_data"
        ] = None

        st.session_state[
            "budget_account_mapping"
        ] = None

        st.session_state[
            "budget_department_mapping"
        ] = None

    st.session_state[
        "budget_raw_data"
    ] = df.copy()

    st.session_state[
        "budget_filename"
    ] = filename

    st.session_state[
        "budget_source_signature"
    ] = source_signature


# ==========================================
# SAVE STANDARDISED BUDGET DATA
# ==========================================

def save_standardised_budget(df):

    initialise_budget_session()

    if df is None or df.empty:

        raise ValueError(
            "Standardised budget cannot be empty."
        )

    validation = validate_financial_data(df)

    if validation["invalid_records"] > 0:

        raise ValueError(
            "Budget contains invalid financial records."
        )

    previous = st.session_state[
        "budget_standardised_data"
    ]

    if previous is None or not previous.equals(df):

        invalidate_budget_confirmation()

        st.session_state[
            "budget_account_mapping"
        ] = None

        st.session_state[
            "budget_department_mapping"
        ] = None

    st.session_state[
        "budget_standardised_data"
    ] = df.copy()


# ==========================================
# NORMALISE ACCOUNT LABELS
# ==========================================

def normalise_label(value):

    return " ".join(
        str(value)
        .strip()
        .casefold()
        .split()
    )


# ==========================================
# GENERATE ACCOUNT ALIGNMENT
# ==========================================

def generate_budget_account_mapping(
    budget_df,
    actual_df
):

    actual_pnl = actual_df[
        actual_df["category"].isin(
            PNL_CATEGORIES
        )
    ].copy()

    if actual_pnl.empty:

        raise ValueError(
            "No approved actual P&L accounts available."
        )

    account_lookup = {}

    for account in actual_pnl["account"].unique():

        normalised = normalise_label(account)

        account_lookup.setdefault(
            normalised,
            []
        ).append(account)

    grouped = (
        budget_df.groupby("account")
        .agg(
            Records=("amount", "size"),
            Budget_Amount=("amount", "sum")
        )
        .reset_index()
    )

    results = []

    for _, row in grouped.iterrows():

        budget_account = row["account"]

        matches = account_lookup.get(
            normalise_label(budget_account),
            []
        )

        if len(matches) == 1:

            matched_account = matches[0]

            status = "Suggested Match"

        else:

            matched_account = None

            status = "Manual Mapping Required"

        results.append({

            "Budget Account": budget_account,

            "Records": int(row["Records"]),

            "Budget Amount": float(
                row["Budget_Amount"]
            ),

            "Actual Account": matched_account,

            "Match Status": status,

            "Approved": False
        })

    return pd.DataFrame(results)


# ==========================================
# GENERATE DEPARTMENT ALIGNMENT
# ==========================================

def generate_budget_department_mapping(
    budget_df,
    actual_df
):

    actual_pnl = actual_df[
        actual_df["category"].isin(
            PNL_CATEGORIES
        )
    ]

    lookup = {}

    for department in actual_pnl[
        "department"
    ].unique():

        lookup.setdefault(
            normalise_label(department),
            []
        ).append(department)

    results = []

    for department in sorted(
        budget_df["department"].unique()
    ):

        matches = lookup.get(
            normalise_label(department),
            []
        )

        matched_department = (
            matches[0]
            if len(matches) == 1
            else None
        )

        results.append({

            "Budget Department": department,

            "Actual Department": matched_department,

            "Match Status": (
                "Suggested Match"
                if matched_department is not None
                else "Manual Mapping Required"
            ),

            "Approved": False
        })

    return pd.DataFrame(results)


# ==========================================
# VALIDATE MAPPING TABLES
# ==========================================

def validate_mapping_table(
    mapping,
    source_column,
    target_column,
    expected_sources,
    allowed_targets
):

    required = [
        source_column,
        target_column,
        "Approved"
    ]

    if mapping is None or mapping.empty:

        raise ValueError(
            "Mapping table is empty."
        )

    if not set(required).issubset(
        mapping.columns
    ):

        raise ValueError(
            "Mapping table is missing required columns."
        )

    if mapping[source_column].duplicated().any():

        raise ValueError(
            "Duplicate source mappings detected."
        )

    if set(mapping[source_column]) != set(
        expected_sources
    ):

        raise ValueError(
            "Mapping does not cover every source label."
        )

    if not mapping[target_column].isin(
        allowed_targets
    ).all():

        raise ValueError(
            "One or more target mappings are invalid."
        )

    if not mapping["Approved"].eq(True).all():

        raise ValueError(
            "All mappings must be approved."
        )

    return True


# ==========================================
# APPLY APPROVED BUDGET MAPPINGS
# ==========================================

def apply_budget_mappings(
    budget_df,
    actual_df,
    account_mapping,
    department_mapping
):

    actual_pnl = actual_df[
        actual_df["category"].isin(
            PNL_CATEGORIES
        )
    ].copy()

    validate_mapping_table(
        mapping=account_mapping,
        source_column="Budget Account",
        target_column="Actual Account",
        expected_sources=budget_df[
            "account"
        ].unique(),
        allowed_targets=actual_pnl[
            "account"
        ].unique()
    )

    validate_mapping_table(
        mapping=department_mapping,
        source_column="Budget Department",
        target_column="Actual Department",
        expected_sources=budget_df[
            "department"
        ].unique(),
        allowed_targets=actual_pnl[
            "department"
        ].unique()
    )

    category_counts = (
        actual_pnl.groupby("account")
        ["category"]
        .nunique()
    )

    if category_counts.gt(1).any():

        raise ValueError(
            "Actual accounts have conflicting "
            "financial classifications."
        )

    category_lookup = (
        actual_pnl[
            ["account", "category"]
        ]
        .drop_duplicates()
        .set_index("account")
        ["category"]
        .to_dict()
    )

    account_lookup = (
        account_mapping.set_index(
            "Budget Account"
        )["Actual Account"].to_dict()
    )

    department_lookup = (
        department_mapping.set_index(
            "Budget Department"
        )["Actual Department"].to_dict()
    )

    classified = budget_df.copy()

    # Preserve original budget labels
    # for financial auditability.

    classified["source_account"] = (
        classified["account"]
    )

    classified["source_department"] = (
        classified["department"]
    )

    classified["account"] = (
        classified["account"]
        .map(account_lookup)
    )

    classified["department"] = (
        classified["department"]
        .map(department_lookup)
    )

    classified["category"] = (
        classified["account"]
        .map(category_lookup)
    )

    classified["statement"] = (
        classified["category"]
        .map(CATEGORY_GROUPS)
    )

    required = [
        "account",
        "department",
        "category",
        "statement"
    ]

    if classified[required].isna().any().any():

        raise ValueError(
            "Unresolved budget mappings detected."
        )

    return classified


# ==========================================
# PREVIEW BUDGET RECONCILIATION
# ==========================================

def preview_budget_reconciliation(
    actual_df,
    classified_budget
):

    comparison = reconcile_budget_accounts(
        actual_df,
        classified_budget
    )

    reconciliation = (
        generate_budget_reconciliation(
            comparison
        )
    )

    return comparison, reconciliation


# ==========================================
# CONFIRM BUDGET DATASET
# ==========================================

def confirm_budget_dataset(
    actual_df,
    budget_df,
    account_mapping,
    department_mapping
):

    initialise_budget_session()

    invalidate_budget_confirmation()

    validation = validate_financial_data(
        budget_df
    )

    if validation["invalid_records"] > 0:

        raise ValueError(
            "Budget data validation failed."
        )

    classified_budget = apply_budget_mappings(
        budget_df=budget_df,
        actual_df=actual_df,
        account_mapping=account_mapping,
        department_mapping=department_mapping
    )

    comparison, reconciliation = (
        preview_budget_reconciliation(
            actual_df,
            classified_budget
        )
    )

    st.session_state[
        "budget_comparison"
    ] = comparison.copy()

    st.session_state[
        "budget_reconciliation"
    ] = reconciliation

    if not reconciliation["Ready for Analysis"]:

        raise ValueError(
            "Budget reconciliation is incomplete. "
            "Resolve unmatched financial records "
            "before confirming the budget."
        )

    st.session_state[
        "budget_classified_data"
    ] = classified_budget.copy()

    st.session_state[
        "budget_account_mapping"
    ] = account_mapping.copy()

    st.session_state[
        "budget_department_mapping"
    ] = department_mapping.copy()

    st.session_state[
        "budget_actual_signature"
    ] = generate_dataset_signature(actual_df)

    st.session_state[
        "budget_confirmed"
    ] = True

    return classified_budget.copy()


# ==========================================
# RETRIEVE CONFIRMED BUDGET
# ==========================================

def get_confirmed_budget(actual_df):

    initialise_budget_session()

    synchronise_budget_workspace(
        actual_df
    )

    if not st.session_state[
        "budget_confirmed"
    ]:

        return None

    budget = st.session_state[
        "budget_classified_data"
    ]

    if budget is None:

        return None

    return budget.copy()


# ==========================================
# BUDGET WORKSPACE STATUS
# ==========================================

def get_budget_status():

    initialise_budget_session()

    raw = st.session_state[
        "budget_raw_data"
    ]

    standardised = st.session_state[
        "budget_standardised_data"
    ]

    classified = st.session_state[
        "budget_classified_data"
    ]

    return {

        "Loaded": raw is not None,

        "Validated": standardised is not None,

        "Confirmed": st.session_state[
            "budget_confirmed"
        ],

        "Filename": st.session_state[
            "budget_filename"
        ],

        "Raw Records": (
            len(raw)
            if raw is not None
            else 0
        ),

        "Classified Records": (
            len(classified)
            if classified is not None
            else 0
        ),

        "Reconciliation": st.session_state[
            "budget_reconciliation"
        ]
    }
