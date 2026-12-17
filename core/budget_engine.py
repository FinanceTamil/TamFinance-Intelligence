
import numpy as np
import pandas as pd

from core.financial_engine import (
    PNL_CATEGORIES,
    validate_engine_input,
    calculate_income_statement
)

from core.reporting_engine import STATEMENT_ROWS


# ==========================================
# BUDGET ENGINE CONFIGURATION
# ==========================================

MATCHING_KEYS = [
    "period",
    "account",
    "department",
    "category"
]

VARIANCE_TOLERANCE = 0.01


# ==========================================
# VALIDATE FINANCIAL DATASETS
# ==========================================

def validate_budget_inputs(actual_df, budget_df):

    for name, df in [
        ("Actual", actual_df),
        ("Budget", budget_df)
    ]:

        validate_engine_input(df)

        missing = [
            column
            for column in MATCHING_KEYS
            if column not in df.columns
        ]

        if missing:

            raise ValueError(
                f"{name} dataset missing columns: "
                f"{missing}"
            )

        pnl = df[
            df["category"].isin(PNL_CATEGORIES)
        ]

        for column in MATCHING_KEYS:

            if pnl[column].isna().any():

                raise ValueError(
                    f"{name} dataset contains missing "
                    f"values in {column}."
                )

            if pnl[column].astype(str).str.strip().eq(
                ""
            ).any():

                raise ValueError(
                    f"{name} dataset contains empty "
                    f"values in {column}."
                )

        try:

            pd.PeriodIndex(
                pnl["period"].astype(str),
                freq="M"
            )

        except Exception as error:

            raise ValueError(
                f"{name} dataset contains invalid "
                "reporting months."
            ) from error

    return True


# ==========================================
# PREPARE COMPARABLE FINANCIAL RECORDS
# ==========================================

def prepare_budget_records(df):

    pnl = df[
        df["category"].isin(PNL_CATEGORIES)
    ].copy()

    pnl["period"] = pd.PeriodIndex(
        pnl["period"].astype(str),
        freq="M"
    ).astype(str)

    pnl["account"] = (
        pnl["account"]
        .astype(str)
        .str.strip()
    )

    pnl["department"] = (
        pnl["department"]
        .astype(str)
        .str.strip()
    )

    grouped = (
        pnl.groupby(
            MATCHING_KEYS,
            dropna=False
        )
        .agg(
            Amount=("amount", "sum"),
            Records=("amount", "size")
        )
        .reset_index()
    )

    return grouped


# ==========================================
# CALCULATE VARIANCE METRICS
# ==========================================

def add_variance_metrics(table):

    result = table.copy()

    comparable = (
        result["Actual"].notna()
        & result["Budget"].notna()
    )

    result["Variance"] = (
        result["Actual"]
        - result["Budget"]
    )

    denominator = (
        result["Budget"]
        .abs()
        .replace(0, np.nan)
    )

    result["Variance %"] = (
        result["Variance"]
        .div(denominator)
        .mul(100)
    )

    result["Budget Utilisation %"] = np.nan

    same_direction = (
        (
            result["Actual"].ge(0)
            & result["Budget"].gt(0)
        )
        |
        (
            result["Actual"].le(0)
            & result["Budget"].lt(0)
        )
    )

    valid_utilisation = (
        comparable
        & same_direction
    )

    result.loc[
        valid_utilisation,
        "Budget Utilisation %"
    ] = (
        result.loc[
            valid_utilisation,
            "Actual"
        ]
        .div(
            result.loc[
                valid_utilisation,
                "Budget"
            ]
        )
        .mul(100)
    )

    result["Impact"] = "Review Required"

    result.loc[
        comparable
        & result["Variance"].abs().le(
            VARIANCE_TOLERANCE
        ),
        "Impact"
    ] = "On Budget"

    result.loc[
        comparable
        & result["Variance"].gt(
            VARIANCE_TOLERANCE
        ),
        "Impact"
    ] = "Favourable"

    result.loc[
        comparable
        & result["Variance"].lt(
            -VARIANCE_TOLERANCE
        ),
        "Impact"
    ] = "Unfavourable"

    return result


# ==========================================
# ACCOUNT-LEVEL BUDGET RECONCILIATION
# ==========================================

def reconcile_budget_accounts(
    actual_df,
    budget_df
):

    validate_budget_inputs(
        actual_df,
        budget_df
    )

    actual = prepare_budget_records(
        actual_df
    ).rename(
        columns={
            "Amount": "Actual",
            "Records": "Actual Records"
        }
    )

    budget = prepare_budget_records(
        budget_df
    ).rename(
        columns={
            "Amount": "Budget",
            "Records": "Budget Records"
        }
    )

    comparison = actual.merge(
        budget,
        on=MATCHING_KEYS,
        how="outer",
        indicator=True,
        validate="one_to_one"
    )

    comparison["Match Status"] = (
        comparison["_merge"]
        .map({
            "both": "Matched",
            "left_only": "Missing Budget",
            "right_only": "Missing Actual"
        })
        .astype(str)
    )

    comparison = comparison.drop(
        columns="_merge"
    )

    comparison = add_variance_metrics(
        comparison
    )

    return comparison.sort_values(
        MATCHING_KEYS
    ).reset_index(drop=True)


# ==========================================
# BUDGET RECONCILIATION SUMMARY
# ==========================================

def generate_budget_reconciliation(
    comparison
):

    matched = comparison[
        comparison["Match Status"]
        == "Matched"
    ]

    missing_budget = comparison[
        comparison["Match Status"]
        == "Missing Budget"
    ]

    missing_actual = comparison[
        comparison["Match Status"]
        == "Missing Actual"
    ]

    total = len(comparison)

    return {

        "Total Comparison Records": total,

        "Matched Records": len(matched),

        "Missing Budget Records":
            len(missing_budget),

        "Missing Actual Records":
            len(missing_actual),

        "Match Rate": (
            len(matched) / total * 100
            if total > 0
            else 0
        ),

        "Unmatched Actual Amount":
            float(
                missing_budget["Actual"].sum()
            ),

        "Unmatched Budget Amount":
            float(
                missing_actual["Budget"].sum()
            ),

        "Ready for Analysis": (
            total > 0
            and len(missing_budget) == 0
            and len(missing_actual) == 0
        )
    }


# ==========================================
# REQUIRE RECONCILED FINANCIAL DATA
# ==========================================

def require_reconciled_budget(
    actual_df,
    budget_df
):

    comparison = reconcile_budget_accounts(
        actual_df,
        budget_df
    )

    reconciliation = (
        generate_budget_reconciliation(
            comparison
        )
    )

    if not reconciliation["Ready for Analysis"]:

        raise ValueError(
            "Budget reconciliation is incomplete. "
            "Resolve unmatched actual and budget "
            "records before generating consolidated "
            "variance analysis."
        )

    return comparison


# ==========================================
# CONSOLIDATED FINANCIAL VARIANCES
# ==========================================

def calculate_budget_variances(
    actual_df,
    budget_df
):

    require_reconciled_budget(
        actual_df,
        budget_df
    )

    actual = calculate_income_statement(
        actual_df
    )

    budget = calculate_income_statement(
        budget_df
    )

    comparison = pd.DataFrame({

        "Financial Item": STATEMENT_ROWS,

        "Actual": [
            actual[item]
            for item in STATEMENT_ROWS
        ],

        "Budget": [
            budget[item]
            for item in STATEMENT_ROWS
        ]
    })

    return add_variance_metrics(
        comparison
    )


# ==========================================
# MONTHLY BUDGET PERFORMANCE
# ==========================================

def calculate_monthly_budget_performance(
    actual_df,
    budget_df
):

    require_reconciled_budget(
        actual_df,
        budget_df
    )

    actual_pnl = actual_df[
        actual_df["category"].isin(
            PNL_CATEGORIES
        )
    ].copy()

    budget_pnl = budget_df[
        budget_df["category"].isin(
            PNL_CATEGORIES
        )
    ].copy()

    periods = sorted(
        actual_pnl["period"]
        .astype(str)
        .unique()
    )

    metrics = [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "EBIT",
        "EBT",
        "Net Profit"
    ]

    results = []

    for period in periods:

        actual_month = actual_pnl[
            actual_pnl["period"]
            .astype(str)
            .eq(period)
        ]

        budget_month = budget_pnl[
            budget_pnl["period"]
            .astype(str)
            .eq(period)
        ]

        actual_summary = (
            calculate_income_statement(
                actual_month
            )
        )

        budget_summary = (
            calculate_income_statement(
                budget_month
            )
        )

        for metric in metrics:

            results.append({

                "Period": period,

                "Financial Item": metric,

                "Actual":
                    actual_summary[metric],

                "Budget":
                    budget_summary[metric]
            })

    return add_variance_metrics(
        pd.DataFrame(results)
    )


# ==========================================
# DEPARTMENT BUDGET ANALYSIS
# ==========================================

def calculate_department_variances(
    actual_df,
    budget_df
):

    comparison = require_reconciled_budget(
        actual_df,
        budget_df
    )

    department_summary = (
        comparison.groupby(
            ["department", "category"],
            dropna=False
        )[["Actual", "Budget"]]
        .sum()
        .reset_index()
    )

    department_summary = (
        department_summary.rename(
            columns={
                "department": "Department",
                "category": "Financial Category"
            }
        )
    )

    return add_variance_metrics(
        department_summary
    )


# ==========================================
# MATERIAL VARIANCE DETECTION
# ==========================================

def detect_material_variances(
    comparison,
    amount_threshold=1000,
    percentage_threshold=5
):

    if (
        amount_threshold < 0
        or percentage_threshold < 0
    ):

        raise ValueError(
            "Variance thresholds must be non-negative."
        )

    matched = comparison[
        comparison["Match Status"]
        == "Matched"
    ].copy()

    material_amount = (
        matched["Variance"]
        .abs()
        .ge(amount_threshold)
    )

    material_percentage = (
        matched["Variance %"]
        .abs()
        .ge(percentage_threshold)
    )

    zero_budget_variance = (
        matched["Budget"].eq(0)
        & matched["Variance"].abs().gt(
            VARIANCE_TOLERANCE
        )
    )

    material = matched[
        (
            material_amount
            | material_percentage
            | zero_budget_variance
        )
        & matched["Variance"].abs().gt(
            VARIANCE_TOLERANCE
        )
    ].copy()

    material["Absolute Variance"] = (
        material["Variance"].abs()
    )

    return material.sort_values(
        "Absolute Variance",
        ascending=False
    ).reset_index(drop=True)


# ==========================================
# NET PROFIT VARIANCE BRIDGE
# ==========================================

def calculate_profit_variance_bridge(
    actual_df,
    budget_df
):

    require_reconciled_budget(
        actual_df,
        budget_df
    )

    actual = calculate_income_statement(
        actual_df
    )

    budget = calculate_income_statement(
        budget_df
    )

    bridge = []

    bridge.append({

        "Financial Driver": "Budgeted Net Profit",

        "Amount": budget["Net Profit"],

        "Type": "absolute"
    })

    for category in PNL_CATEGORIES:

        difference = (
            actual[category]
            - budget[category]
        )

        bridge.append({

            "Financial Driver": category,

            "Amount": difference,

            "Type": "relative"
        })

    bridge.append({

        "Financial Driver": "Actual Net Profit",

        "Amount": actual["Net Profit"],

        "Type": "total"
    })

    return pd.DataFrame(bridge)


# ==========================================
# EXECUTIVE BUDGET SUMMARY
# ==========================================

def calculate_budget_summary(
    actual_df,
    budget_df
):

    comparison = calculate_budget_variances(
        actual_df,
        budget_df
    )

    metrics = [
        "Revenue",
        "Gross Profit",
        "EBITDA",
        "EBIT",
        "Net Profit"
    ]

    summary = {}

    for metric in metrics:

        row = comparison.loc[
            comparison["Financial Item"]
            == metric
        ].iloc[0]

        summary[metric] = {

            "Actual": float(row["Actual"]),

            "Budget": float(row["Budget"]),

            "Variance": float(row["Variance"]),

            "Variance %": float(
                row["Variance %"]
            ),

            "Impact": row["Impact"]
        }

    return summary


# ==========================================
# BUDGET CONTROL REPORT
# ==========================================

def generate_budget_controls(
    actual_df,
    budget_df
):

    comparison = reconcile_budget_accounts(
        actual_df,
        budget_df
    )

    reconciliation = (
        generate_budget_reconciliation(
            comparison
        )
    )

    controls = []

    controls.append({

        "Control": "Account Reconciliation",

        "Status": (
            "PASS"
            if reconciliation["Ready for Analysis"]
            else "REVIEW"
        ),

        "Details": (
            f"{reconciliation['Matched Records']} "
            "matched comparison records."
        )
    })

    controls.append({

        "Control": "Missing Budget Records",

        "Status": (
            "PASS"
            if reconciliation[
                "Missing Budget Records"
            ] == 0
            else "REVIEW"
        ),

        "Details": (
            f"{reconciliation['Missing Budget Records']} "
            "actual records without matching budgets."
        )
    })

    controls.append({

        "Control": "Missing Actual Records",

        "Status": (
            "PASS"
            if reconciliation[
                "Missing Actual Records"
            ] == 0
            else "REVIEW"
        ),

        "Details": (
            f"{reconciliation['Missing Actual Records']} "
            "budget records without matching actuals."
        )
    })

    zero_budget = comparison[
        comparison["Budget"].eq(0)
        & comparison["Actual"].notna()
        & comparison["Actual"].abs().gt(
            VARIANCE_TOLERANCE
        )
    ]

    controls.append({

        "Control": "Unbudgeted Activity",

        "Status": (
            "PASS"
            if zero_budget.empty
            else "REVIEW"
        ),

        "Details": (
            f"{len(zero_budget)} records with "
            "explicit zero budget and non-zero actuals."
        )
    })

    if reconciliation["Ready for Analysis"]:

        actual = calculate_income_statement(
            actual_df
        )

        budget = calculate_income_statement(
            budget_df
        )

        expected_variance = (
            actual["Net Profit"]
            - budget["Net Profit"]
        )

        account_variance = float(
            comparison["Variance"].sum()
        )

        difference = (
            expected_variance
            - account_variance
        )

        controls.append({

            "Control": "Profit Variance Reconciliation",

            "Status": (
                "PASS"
                if abs(difference)
                <= VARIANCE_TOLERANCE
                else "FAIL"
            ),

            "Details":
                f"Reconciliation difference: "
                f"{difference:.2f}"
        })

    else:

        controls.append({

            "Control": "Profit Variance Reconciliation",

            "Status": "REVIEW",

            "Details": (
                "Pending complete account reconciliation."
            )
        })

    return pd.DataFrame(controls)
