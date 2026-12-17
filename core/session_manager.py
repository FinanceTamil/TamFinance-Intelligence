
import streamlit as st


# ==========================================
# INITIALISE APPLICATION SESSION
# ==========================================

def initialise_session():

    defaults = {
        "raw_data": None,
        "standardised_data": None,
        "classified_data": None,
        "validation_results": None,
        "dataset_name": None,
        "dataset_loaded": False,
        "dataset_validated": False,
        "account_mapping": {},
        "company_name": "",
        "company_industry": "General Corporate",
        "reporting_currency": "EUR"
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = value


# ==========================================
# SAVE COMPANY CONFIGURATION
# ==========================================

def save_company_configuration(
    company,
    industry,
    currency
):

    st.session_state["company_name"] = company

    st.session_state["company_industry"] = industry

    st.session_state["reporting_currency"] = currency


# ==========================================
# SAVE RAW FINANCIAL DATA
# ==========================================

def save_raw_data(df, filename):

    clear_financial_data()

    st.session_state["raw_data"] = df.copy()

    st.session_state["dataset_name"] = filename

    st.session_state["dataset_loaded"] = True


# ==========================================
# SAVE VALIDATED FINANCIAL DATA
# ==========================================

def save_validated_data(df, validation):

    if validation["invalid_records"] > 0:

        raise ValueError(
            "Invalid financial data cannot be saved."
        )

    if df.empty:

        raise ValueError(
            "An empty dataset cannot be saved."
        )

    st.session_state["standardised_data"] = df.copy()

    st.session_state["validation_results"] = validation

    st.session_state["dataset_validated"] = True

    # Reset downstream classification

    st.session_state["classified_data"] = None

    st.session_state["account_mapping"] = {}


# ==========================================
# RETRIEVE VALIDATED FINANCIAL DATA
# ==========================================

def get_validated_data():

    if not st.session_state.get(
        "dataset_validated", False
    ):

        return None

    df = st.session_state.get(
        "standardised_data"
    )

    if df is None:

        return None

    return df.copy()


# ==========================================
# CHECK DATASET STATUS
# ==========================================

def get_dataset_status():

    df = st.session_state.get(
        "standardised_data"
    )

    return {

        "loaded": st.session_state.get(
            "dataset_loaded", False
        ),

        "validated": st.session_state.get(
            "dataset_validated", False
        ),

        "filename": st.session_state.get(
            "dataset_name"
        ),

        "records": len(df) if df is not None else 0,

        "company": st.session_state.get(
            "company_name", ""
        ),

        "industry": st.session_state.get(
            "company_industry", "General Corporate"
        ),

        "currency": st.session_state.get(
            "reporting_currency", "EUR"
        )

    }


# ==========================================
# CLEAR FINANCIAL DATA
# ==========================================

def clear_financial_data():

    st.session_state["raw_data"] = None

    st.session_state["standardised_data"] = None

    st.session_state["classified_data"] = None

    st.session_state["validation_results"] = None

    st.session_state["dataset_name"] = None

    st.session_state["dataset_loaded"] = False

    st.session_state["dataset_validated"] = False

    st.session_state["account_mapping"] = {}
