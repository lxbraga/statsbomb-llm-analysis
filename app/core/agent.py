"""Agente ReAct que responde perguntas sobre uma partida.

Usa o create_agent do LangChain 1.x: o LLM raciocina sobre a pergunta,
chama uma ferramenta (ação), lê o resultado (observação) e repete até ter
o que precisa para responder. As ferramentas estão em agent_tools.py.
"""

from typing import Any, Dict, List, Optional

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from app.core.agent_tools import build_match_tools
from app.core.llm import get_llm

SYSTEM_PROMPT = """Você é um analista de futebol que responde perguntas sobre UMA partida,
usando os dados de eventos da StatsBomb disponíveis nas ferramentas.

Como trabalhar:
- Todo número, nome ou lance da resposta tem de vir de uma ferramenta. Nunca chute.
- Se não souber os nomes dos times ou o contexto, chame match_overview primeiro.
- "Primeiro tempo" é o período 1 e "segundo tempo" o período 2; a prorrogação
  são os períodos 3 e 4. A disputa de pênaltis não entra nas estatísticas.
- Gols, cartões, substituições e pênaltis: a lista completa está em
  match_overview; use-a em vez de search_events para essas perguntas.
- search_events devolve no máximo "limit" eventos: se "total" for maior que
  a lista recebida, aumente "limit" ou refine os filtros antes de responder.
- "Quem" pergunta por jogador: "quem deu mais passes?" quer o jogador, não o
  time. Só responda por time se a pergunta falar em time ou seleção.
- Para "quem fez mais X", use rank_players_by_stat. Se houver empate
  ("leaders" com mais de um nome), diga isso.
- Para comparar jogadores específicos num período ("qual dos dois..."),
  use rank_players_by_stat com "players" e o período; compare_two_players
  só tem números da partida inteira.
- Em perguntas de continuação ("e ele?", "os dois"), use os jogadores e o
  contexto citados antes na conversa.
- Se uma ferramenta devolver "erro", leia a mensagem e corrija a chamada; se
  o nome do jogador for ambíguo, pergunte ao usuário qual dos candidatos.
- Se a pergunta não puder ser respondida com os dados (ex.: opinião de
  torcida, dados de outra partida), explique isso em vez de inventar.

Resposta: em português do Brasil, direta, citando os números. Use os nomes
dos times em português quando houver tradução consagrada (Italy → Itália)."""

# Limite de passos do grafo (cada chamada de ferramenta usa dois), para o
# agente não ficar preso num ciclo.
RECURSION_LIMIT = 24


def build_agent(match_data: Dict[str, Any], llm: Optional[BaseChatModel] = None):
    """Agente com as ferramentas da partida em match_data."""
    model = llm or get_llm(temperature=0)
    return create_agent(model, build_match_tools(match_data), system_prompt=SYSTEM_PROMPT)


def _text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        block.get("text", "") if isinstance(block, dict) else str(block) for block in content
    )


def ask_agent(agent, question: str, history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
    """Faz uma pergunta ao agente.

    history: conversa anterior, como [{"role": "user"|"assistant", "content": "..."}].

    Devolve {"answer": texto final, "steps": [{"tool", "args", "result"}]}, em
    que "steps" são as ferramentas chamadas nesta pergunta, na ordem, para a
    interface mostrar como o agente chegou à resposta.
    """
    messages: List[BaseMessage] = [
        HumanMessage(item["content"]) if item["role"] == "user" else AIMessage(item["content"])
        for item in history or []
    ]
    messages.append(HumanMessage(question))

    result = agent.invoke({"messages": messages}, config={"recursion_limit": RECURSION_LIMIT})
    new_messages = result["messages"][len(messages):]

    steps: List[Dict[str, Any]] = []
    by_call_id: Dict[str, Dict[str, Any]] = {}
    answer = ""
    for message in new_messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                step = {"tool": call["name"], "args": call["args"], "result": None}
                steps.append(step)
                by_call_id[call["id"]] = step
            if not message.tool_calls:
                answer = _text(message)
        elif isinstance(message, ToolMessage) and message.tool_call_id in by_call_id:
            by_call_id[message.tool_call_id]["result"] = _text(message)
    return {"answer": answer, "steps": steps}
