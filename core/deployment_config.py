import os


def is_public_demo():

    return os.getenv(
        "TAMFINANCE_PUBLIC_DEMO",
        "true"
    ).strip().lower() not in {
        "false", "0", "no", "off"
    }


def external_ai_allowed():

    return not is_public_demo()


def get_deployment_mode():

    if is_public_demo():
        return "Public Demonstration"

    return "Local Workspace"


def get_privacy_notice():

    if is_public_demo():

        return (
            "Public portfolio demonstration. "
            "Use synthetic or authorised non-confidential data only. "
            "Do not upload confidential or personal information. External AI is disabled."
        )

    return (
        "Local financial workspace. "
        "Review data permissions before processing "
        "or transmitting financial information."
    )
