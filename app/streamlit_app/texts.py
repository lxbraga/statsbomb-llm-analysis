"""Aba de textos gerados pelo LLM: resumo da partida e narração em três estilos."""

from typing import Any, Callable, Dict

import openai
import streamlit as st

from app.core.config import get_settings
from app.core.narration import NarrationStyle, narrate_match
from app.core.summary import summarize_match
from app.streamlit_app.llm_errors import MISSING_KEY, openai_error_message

STYLE_LABELS = {
    NarrationStyle.FORMAL: "Formal",
    NarrationStyle.HUMORISTICO: "Humorístico",
    NarrationStyle.TECNICO: "Técnico",
}


def _generate(store: Dict[str, str], key: str, label: str, make: Callable[[], str]) -> None:
    """Botão que gera o texto uma vez e guarda na sessão (o LLM custa a cada chamada)."""
    button = f"Gerar {label} de novo" if key in store else f"Gerar {label}"
    if st.button(button, key=f"button_{key}"):
        with st.spinner("Escrevendo..."):
            try:
                store[key] = make()
            except openai.APIError as error:
                st.error(openai_error_message(error))
            else:
                st.rerun()  # redesenha o botão já como "de novo"
    if key in store:
        st.markdown(store[key])


def show_texts(match_id: int, match_data: Dict[str, Any], key_events: Dict[str, Any]) -> None:
    if not get_settings().openai_api_key:
        st.info(MISSING_KEY)
        return

    # Textos por partida, para não aparecer o resumo de outro jogo.
    store: Dict[str, str] = st.session_state.setdefault(f"texts_{match_id}", {})

    st.subheader("Resumo da partida")
    st.caption("Escrito pelo LLM a partir dos gols, cartões e substituições.")
    _generate(store, "summary", "resumo", lambda: summarize_match(key_events))

    st.subheader("Narração")
    style = st.radio("Estilo", list(STYLE_LABELS), format_func=STYLE_LABELS.get, horizontal=True)
    _generate(store, f"narration_{style.value}", "narração",
              lambda: narrate_match(match_data, style))
