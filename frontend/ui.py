"""Small HTML helpers. Every piece of text from the server or the user goes through esc(),
so a task name or alert message can never inject markup (same rule as dom.mjs in the old frontend)."""
import html

import streamlit as st

from .styles import BASE_CSS


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def md(markup: str) -> None:
    # Single-line markup only: blank lines or indentation would turn into Markdown code blocks.
    st.markdown(markup.replace("\n", ""), unsafe_allow_html=True)


def css(rules: str) -> None:
    md(f"<style>{rules}</style>")


def inject_base_css() -> None:
    css(BASE_CSS)


def chip(text) -> str:
    return f'<span class="chip">{esc(text)}</span>'


def banner(text, red: bool = False) -> str:
    return f'<div class="banner{" red" if red else ""}" role="alert">{esc(text)}</div>'


def errors_html(messages) -> str:
    return "".join(f'<p class="err" role="alert">{esc(m)}</p>' for m in messages)
