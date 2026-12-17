
from pathlib import Path
from html import escape

import streamlit as st


APP_NAME = "TamFinance Intelligence"
APP_VERSION = "1.0.0-beta"

APP_TAGLINE = (
    "Upload. Analyse. Forecast. Decide."
)


def load_css():

    css_path = (
        Path(__file__).resolve().parent.parent
        / "assets"
        / "style.css"
    )

    if css_path.exists():

        css = css_path.read_text(
            encoding="utf-8"
        )

        st.markdown(
            f"<style>{css}</style>",
            unsafe_allow_html=True
        )


def render_brand():

    content = (
        '<div class="tf-brand">'
        '<div class="tf-logo">TF</div>'
        '<div>'
        '<div class="tf-brand-name">'
        'TamFinance Intelligence'
        '</div>'
        '<div class="tf-brand-subtitle">'
        'Financial Decision Support'
        '</div>'
        '</div>'
        '</div>'
    )

    st.markdown(
        content,
        unsafe_allow_html=True
    )


def render_header(
    eyebrow,
    title,
    description
):

    content = (
        '<div class="tf-hero">'
        '<div class="tf-eyebrow">'
        f'{escape(str(eyebrow))}'
        '</div>'
        '<div class="tf-hero-title">'
        f'{escape(str(title))}'
        '</div>'
        '<div class="tf-hero-description">'
        f'{escape(str(description))}'
        '</div>'
        '</div>'
    )

    st.markdown(
        content,
        unsafe_allow_html=True
    )


def render_section(
    title,
    description=""
):

    content = (
        '<div class="tf-section">'
        '<div class="tf-section-title">'
        f'{escape(str(title))}'
        '</div>'
        '<div class="tf-section-description">'
        f'{escape(str(description))}'
        '</div>'
        '</div>'
    )

    st.markdown(
        content,
        unsafe_allow_html=True
    )


def render_footer():

    content = (
        '<div class="tf-footer">'
        'TAMFINANCE INTELLIGENCE'
        ' &nbsp; | &nbsp; '
        f'VERSION {APP_VERSION}'
        ' &nbsp; | &nbsp; '
        'FINANCIAL DECISION SUPPORT'
        '<br>'
        'Upload. Analyse. Forecast. Decide.'
        '</div>'
    )

    st.markdown(
        content,
        unsafe_allow_html=True
    )
