
import pandas as pd
import re
import unicodedata


# ==========================================
# UNIVERSAL FINANCIAL CATEGORIES
# ==========================================

FINANCIAL_CATEGORIES = [
    "Revenue",
    "Cost of Goods Sold",
    "Operating Expenses",
    "Depreciation & Amortisation",
    "Other Operating Income",
    "Other Operating Expenses",
    "Finance Income",
    "Finance Costs",
    "Income Tax",
    "Other Non-Operating Income",
    "Other Non-Operating Expenses",
    "Current Assets",
    "Non-Current Assets",
    "Current Liabilities",
    "Non-Current Liabilities",
    "Equity",
    "Unclassified",
    "Excluded"
]


# ==========================================
# FINANCIAL STATEMENT GROUPS
# ==========================================

CATEGORY_GROUPS = {

    "Revenue": "Income Statement",
    "Cost of Goods Sold": "Income Statement",
    "Operating Expenses": "Income Statement",

    "Depreciation & Amortisation":
        "Income Statement",

    "Other Operating Income":
        "Income Statement",

    "Other Operating Expenses":
        "Income Statement",

    "Finance Income": "Income Statement",
    "Finance Costs": "Income Statement",
    "Income Tax": "Income Statement",

    "Other Non-Operating Income":
        "Income Statement",

    "Other Non-Operating Expenses":
        "Income Statement",

    "Current Assets": "Balance Sheet",
    "Non-Current Assets": "Balance Sheet",
    "Current Liabilities": "Balance Sheet",
    "Non-Current Liabilities": "Balance Sheet",
    "Equity": "Balance Sheet",

    "Unclassified": "Review Required",
    "Excluded": "Excluded"
}


# ==========================================
# ACCOUNT CLASSIFICATION RULES
# ==========================================

CLASSIFICATION_RULES = {

    "Revenue": [
        "product sales",
        "service revenue",
        "sales revenue",
        "sales income",
        "net sales",
        "turnover",
        "subscription revenue",
        "consulting revenue",
        "licensing revenue",
        "commission revenue",
        "operating revenue"
    ],

    "Cost of Goods Sold": [
        "cost of goods sold",
        "cost of sales",
        "cost of revenue",
        "direct costs",
        "direct materials",
        "direct labour",
        "direct labor",
        "production costs",
        "manufacturing costs",
        "cogs"
    ],

    "Operating Expenses": [
        "staff salaries",
        "employee salaries",
        "administrative salaries",
        "payroll",
        "employee benefits",
        "marketing expenses",
        "advertising expenses",
        "technology costs",
        "software expenses",
        "office rent",
        "office expenses",
        "administrative expenses",
        "professional fees",
        "consulting expenses",
        "insurance expenses",
        "travel expenses",
        "utility expenses",
        "research and development",
        "operating expenses"
    ],

    "Depreciation & Amortisation": [
        "depreciation expense",
        "amortisation expense",
        "amortization expense",
        "depreciation and amortisation",
        "depreciation and amortization"
    ],

    "Other Operating Income": [
        "other operating income",
        "other operating revenue"
    ],

    "Other Operating Expenses": [
        "other operating expenses",
        "other operating costs"
    ],

    "Finance Income": [
        "interest income",
        "interest received",
        "finance income"
    ],

    "Finance Costs": [
        "interest expense",
        "interest paid",
        "loan interest",
        "borrowing costs",
        "finance costs",
        "financing costs"
    ],

    "Income Tax": [
        "income tax expense",
        "corporation tax",
        "corporate income tax",
        "current income tax expense",
        "deferred tax expense"
    ],

    "Other Non-Operating Income": [
        "other non operating income",
        "gain on disposal"
    ],

    "Other Non-Operating Expenses": [
        "other non operating expenses",
        "loss on disposal"
    ],

    "Current Assets": [
        "cash and cash equivalents",
        "trade receivables",
        "accounts receivable",
        "inventory",
        "prepaid expenses",
        "short term investments"
    ],

    "Non-Current Assets": [
        "property plant and equipment",
        "fixed assets",
        "intangible assets",
        "goodwill",
        "long term investments",
        "accumulated depreciation",
        "accumulated amortisation",
        "accumulated amortization"
    ],

    "Current Liabilities": [
        "accounts payable",
        "trade payables",
        "accrued expenses",
        "short term debt",
        "income tax payable"
    ],

    "Non-Current Liabilities": [
        "long term debt",
        "long term borrowings",
        "non current liabilities"
    ],

    "Equity": [
        "share capital",
        "retained earnings",
        "share premium",
        "shareholders equity",
        "owners equity"
    ]
}


# ==========================================
# EXACT ACCOUNT ALIASES
# ==========================================

EXACT_ALIASES = {

    "revenue": "Revenue",
    "sales": "Revenue",
    "cogs": "Cost of Goods Sold",
    "opex": "Operating Expenses",

    "depreciation":
        "Depreciation & Amortisation",

    "amortisation":
        "Depreciation & Amortisation",

    "amortization":
        "Depreciation & Amortisation",

    "cash": "Current Assets",
    "equity": "Equity"
}


# ==========================================
# NORMALISE ACCOUNT NAMES
# ==========================================

def normalise_account_name(account):

    text = str(account).lower().strip()

    text = unicodedata.normalize("NFKD", text)

    text = "".join(
        character
        for character in text
        if not unicodedata.combining(character)
    )

    text = text.replace("&", " and ")

    text = re.sub(
        r"[^a-z0-9\s]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return text


# ==========================================
# SUGGEST ACCOUNT CLASSIFICATION
# ==========================================

def suggest_account_category(account):

    normalised = normalise_account_name(account)

    # Exact alias matching

    if normalised in EXACT_ALIASES:

        return {
            "category": EXACT_ALIASES[normalised],
            "match_strength": "Exact alias",
            "matched_rule": normalised
        }

    # Exact phrase matching

    exact_matches = []

    for category, keywords in CLASSIFICATION_RULES.items():

        for keyword in keywords:

            if normalised == keyword:

                exact_matches.append(
                    (category, keyword)
                )

    if exact_matches:

        categories = {
            match[0]
            for match in exact_matches
        }

        if len(categories) == 1:

            return {
                "category": exact_matches[0][0],
                "match_strength": "Exact rule",
                "matched_rule": exact_matches[0][1]
            }

    # Keyword phrase matching

    matches = []

    for category, keywords in CLASSIFICATION_RULES.items():

        for keyword in keywords:

            pattern = (
                r"\b"
                + re.escape(keyword)
                + r"\b"
            )

            if re.search(pattern, normalised):

                matches.append({
                    "category": category,
                    "keyword": keyword
                })

    # No recognised account

    if not matches:

        return {
            "category": "Unclassified",
            "match_strength": "Review required",
            "matched_rule": "No matching rule"
        }

    # Detect conflicting classifications

    categories = {
        match["category"]
        for match in matches
    }

    if len(categories) > 1:

        return {
            "category": "Unclassified",
            "match_strength": "Ambiguous",
            "matched_rule": "Conflicting rules: "
                + ", ".join(sorted(categories))
        }

    # Select the most specific matching phrase

    best_match = max(
        matches,
        key=lambda match: len(match["keyword"])
    )

    return {
        "category": best_match["category"],
        "match_strength": "Phrase match",
        "matched_rule": best_match["keyword"]
    }


# ==========================================
# GENERATE ACCOUNT CLASSIFICATION TABLE
# ==========================================

def generate_account_mapping(df):

    required_columns = [
        "account",
        "amount"
    ]

    for column in required_columns:

        if column not in df.columns:

            raise ValueError(
                f"Required column missing: {column}"
            )

    if df.empty:

        raise ValueError(
            "Cannot classify an empty dataset."
        )

    account_summary = (
        df.groupby("account", dropna=False)
        .agg(
            Records=("amount", "size"),
            Total_Amount=("amount", "sum")
        )
        .reset_index()
    )

    results = []

    for _, row in account_summary.iterrows():

        suggestion = suggest_account_category(
            row["account"]
        )

        category = suggestion["category"]

        results.append({

            "Account": row["account"],

            "Records": int(row["Records"]),

            "Total Amount": float(
                row["Total_Amount"]
            ),

            "Suggested Category": category,

            "Match Strength":
                suggestion["match_strength"],

            "Matched Rule":
                suggestion["matched_rule"],

            "Final Category": category,

            "Statement":
                CATEGORY_GROUPS[category],

            "Approved": False
        })

    return pd.DataFrame(results)


# ==========================================
# VALIDATE USER ACCOUNT MAPPING
# ==========================================

def validate_account_mapping(mapping_df):

    required_columns = [
        "Account",
        "Final Category",
        "Approved"
    ]

    for column in required_columns:

        if column not in mapping_df.columns:

            raise ValueError(
                f"Mapping column missing: {column}"
            )

    if mapping_df.empty:

        raise ValueError(
            "Account mapping is empty."
        )

    invalid_categories = (
        ~mapping_df["Final Category"].isin(
            FINANCIAL_CATEGORIES
        )
    )

    unclassified = (
        mapping_df["Final Category"]
        == "Unclassified"
    )

    unapproved = (
        ~mapping_df["Approved"]
        .fillna(False)
        .eq(True)
    )

    duplicate_accounts = (
        mapping_df["Account"]
        .duplicated(keep=False)
    )

    invalid_accounts = (
        mapping_df["Account"].isna()
        | mapping_df["Account"]
        .astype("string")
        .str.strip()
        .eq("")
        .fillna(False)
    )

    unresolved = (
        invalid_categories
        | unclassified
        | unapproved
        | duplicate_accounts
        | invalid_accounts
    )

    total_accounts = len(mapping_df)

    approved_accounts = int(
        (~unresolved).sum()
    )

    return {

        "total_accounts": total_accounts,

        "approved_accounts": approved_accounts,

        "unclassified_accounts":
            int(unclassified.sum()),

        "unapproved_accounts":
            int(unapproved.sum()),

        "invalid_categories":
            int(invalid_categories.sum()),

        "duplicate_accounts":
            int(duplicate_accounts.sum()),

        "invalid_accounts":
            int(invalid_accounts.sum()),

        "classification_rate":
            approved_accounts
            / total_accounts
            * 100,

        "ready_for_analysis":
            not bool(unresolved.any()),

        "unresolved_accounts":
            mapping_df.loc[unresolved].copy()
    }


# ==========================================
# APPLY APPROVED CLASSIFICATIONS
# ==========================================

def apply_account_mapping(df, mapping_df):

    validation = validate_account_mapping(
        mapping_df
    )

    if not validation["ready_for_analysis"]:

        raise ValueError(
            "All accounts must be classified "
            "and approved before analysis."
        )

    account_mapping = dict(zip(
        mapping_df["Account"],
        mapping_df["Final Category"]
    ))

    classified = df.copy()

    classified["category"] = (
        classified["account"]
        .map(account_mapping)
    )

    if classified["category"].isna().any():

        raise ValueError(
            "Some financial accounts are missing "
            "from the approved mapping."
        )

    classified["statement"] = (
        classified["category"]
        .map(CATEGORY_GROUPS)
    )

    return classified
