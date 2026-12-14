"""Aba de chat com o agente ReAct (LangChain) sobre a partida escolhida."""

import json
from typing import Any, Dict, List

import openai
import streamlit as st
from langgraph.errors import GraphRecursionError

from app.core.agent import ask_agent, build_agent
from app.core.llm import LLMNotConfiguredError

EXAMPLE_QUESTIONS = [
    "Quem deu mais passes?",
    "Qual jogador teve mais finalizações no primeiro tempo?",
    "Quem levou cartão e em que minuto?",
]

TOOL_NAMES = {
    "match_overview": "Visão geral da partida",
    "team_statistics": "Estatísticas dos times",
    "rank_players_by_stat": "Ranking de jogadores",
    "search_events": "Busca de eventos",
    "player_stats": "Perfil do jogador",
    "compare_two_players": "Comparação de jogadores",
}


@st.cache_resource(show_spinner=False, max_entries=8)
def load_agent(match_id: int, _match_data: Dict[str, Any]):
    # O "_" no nome faz o Streamlit não calcular hash dos dados da partida;
    # o match_id já identifica o agente.
    return build_agent(_match_data)


def _pretty(result: str) -> str:
    """Resultado da ferramenta com indentação, quando é JSON."""
    try:
        return json.dumps(json.loads(result), ensure_ascii=False, indent=2)
    except ValueError:
        return result


def _show_steps(steps: List[Dict[str, Any]]) -> None:
    if not steps:
        return
    label = "1 consulta" if len(steps) == 1 else f"{len(steps)} consultas"
    with st.expander(f"Como o agente chegou à resposta ({label})"):
        for number, step in enumerate(steps, start=1):
            st.markdown(f"**{number}. {TOOL_NAMES.get(step['tool'], step['tool'])}** (`{step['tool']}`)")
            if step["args"]:
                st.caption("Parâmetros: " + json.dumps(step["args"], ensure_ascii=False))
            result = _pretty(step["result"] or "")
            st.code(result if len(result) <= 2000 else result[:2000] + "\n…", language="json")


def _ask(agent, question: str, history: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Chama o agente e transforma falhas em mensagens para a tela."""
    past = [{"role": item["role"], "content": item["content"]} for item in history]
    try:
        return ask_agent(agent, question, past)
    except GraphRecursionError:
        message = "O agente não chegou a uma resposta. Tente reformular a pergunta."
    except openai.AuthenticationError:
        message = "A OpenAI recusou a chave configurada no .env (OPENAI_API_KEY)."
    except openai.RateLimitError:
        message = "Limite de uso da OpenAI atingido. Espere um pouco e tente de novo."
    except openai.APIError:
        message = "Falha ao falar com a OpenAI. Tente de novo em instantes."
    return {"answer": None, "error": message, "steps": []}


def show_chat(match_id: int, match_data: Dict[str, Any]) -> None:
    st.write(
        "Pergunte sobre a partida em linguagem natural. O agente consulta os eventos "
        "com ferramentas próprias antes de responder."
    )
    try:
        agent = load_agent(match_id, match_data)
    except LLMNotConfiguredError:
        st.info("Para usar o agente, preencha OPENAI_API_KEY no arquivo .env e reinicie o app.")
        return

    # Uma conversa por partida: trocar de partida não mistura as perguntas.
    history: List[Dict[str, Any]] = st.session_state.setdefault(f"chat_{match_id}", [])

    clicked = None
    for column, question in zip(st.columns(len(EXAMPLE_QUESTIONS)), EXAMPLE_QUESTIONS):
        if column.button(question, key=f"example_{match_id}_{question}", width="stretch"):
            clicked = question

    # As mensagens ficam num container acima da caixa de texto, para a
    # pergunta nova aparecer junto das anteriores, e não abaixo da caixa.
    messages_area = st.container()
    for item in history:
        with messages_area.chat_message(item["role"]):
            st.markdown(item["content"])
            _show_steps(item.get("steps", []))

    question = st.chat_input("Ex.: compare Bonucci e Chiellini", key=f"chat_input_{match_id}") or clicked
    if question:
        with messages_area.chat_message("user"):
            st.markdown(question)
        with messages_area.chat_message("assistant"):
            with st.spinner("Consultando os dados da partida..."):
                result = _ask(agent, question, history)
            if result["answer"] is None:
                st.error(result["error"])
                return
            st.markdown(result["answer"])
            _show_steps(result["steps"])
        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": result["answer"], "steps": result["steps"]})

    if history and st.button("Limpar conversa", key=f"clear_{match_id}"):
        history.clear()
        st.rerun()
