"""One-click workspace for bundled synthetic data only."""
from pathlib import Path
import hashlib
import pandas as pd
import streamlit as st
from core.data_mapper import standardise_financial_data, validate_financial_data
from core.account_classifier import generate_account_mapping, apply_account_mapping, CATEGORY_GROUPS
from core.session_manager import save_company_configuration, save_raw_data, save_validated_data
from core.budget_manager import (synchronise_budget_workspace, save_budget_raw_data, save_standardised_budget, generate_budget_account_mapping, generate_budget_department_mapping, apply_budget_mappings, preview_budget_reconciliation, confirm_budget_dataset)

CATEGORIES = {"Product Sales":"Revenue", "Service Revenue":"Revenue", "Direct Costs":"Cost of Goods Sold", "Staff Salaries":"Operating Expenses", "Marketing Expenses":"Operating Expenses", "Technology Costs":"Operating Expenses", "Office Rent":"Operating Expenses", "Depreciation":"Depreciation & Amortisation", "Interest Expense":"Finance Costs", "Tax Expense":"Income Tax"}

def prepare_demo():
    import io
    def read(name):
        content = (Path(__file__).resolve().parent.parent / "data" / name).read_bytes()
        raw = pd.read_csv(io.BytesIO(content))
        df = standardise_financial_data(raw, "Transaction Date", "Account Name", "Amount", "Department")
        validation = validate_financial_data(df)
        if df.empty or validation["invalid_records"]:
            raise ValueError("Invalid bundled demonstration data")
        return name, content, raw, df, validation
    actual = read("sample_financial_data.csv")
    budget = read("sample_budget_data.csv")
    mapping = generate_account_mapping(actual[3])
    if set(mapping["Account"]) != set(CATEGORIES):
        raise ValueError("Unexpected sample accounts")
    mapping["Final Category"] = mapping["Account"].map(CATEGORIES)
    mapping["Statement"] = mapping["Final Category"].map(CATEGORY_GROUPS)
    mapping["Approved"] = True
    classified = apply_account_mapping(actual[3], mapping)
    am = generate_budget_account_mapping(budget[3], classified)
    dm = generate_budget_department_mapping(budget[3], classified)
    am["Approved"] = True
    dm["Approved"] = True
    bc = apply_budget_mappings(budget[3], classified, am, dm)
    _, reconciliation = preview_budget_reconciliation(classified, bc)
    if not reconciliation["Ready for Analysis"]:
        raise ValueError("Sample budget does not reconcile")
    return actual, budget, mapping, classified, am, dm

def install_demo(prepared):
    actual, budget, mapping, classified, am, dm = prepared
    name, content, raw, df, validation = actual
    signature = (name, hashlib.sha256(content).hexdigest())
    fields = {"date":"Transaction Date", "account":"Account Name", "amount":"Amount", "department":"Department", "date_format":"YYYY-MM-DD"}
    ms = (signature, 0, *fields.values())
    save_company_configuration("NovaPay Technologies", "General Corporate", "EUR")
    save_raw_data(raw, name)
    save_validated_data(df, validation)
    st.session_state.update(source_bytes=content, source_filename=name, source_signature=signature, source_sheet=0, saved_column_mapping=fields, mapping_signature=ms, account_mapping=mapping, classified_data=classified, classification_signature=hashlib.sha256(repr(ms).encode()).hexdigest())
    synchronise_budget_workspace(classified)
    bn, content, raw, df, _ = budget
    digest = hashlib.sha256(content).hexdigest()
    save_budget_raw_data(raw, bn, (bn, digest, 0))
    save_standardised_budget(df)
    confirm_budget_dataset(classified, df, am, dm)
    st.session_state.update(budget_source_bytes=content, budget_source_filename=bn, budget_file_digest=digest)
