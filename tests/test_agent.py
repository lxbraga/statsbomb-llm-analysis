"""Ligação do agente com as ferramentas, sem OpenAI.

Um modelo falso pede uma ferramenta e depois responde. O teste confere a
parte que é nossa: a ferramenta roda de verdade sobre a partida, os passos
são extraídos na ordem e a conversa anterior chega ao modelo.
"""

import json

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from app.core.agent import ask_agent, build_agent
from tests.sample_match import MATCH


class FakeToolModel(FakeMessagesListChatModel):
    """Devolve as respostas da lista em ordem e guarda o que recebeu."""

    received: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.received.append(messages)
        return super()._generate(messages, *args, **kwargs)


def test_agent_runs_tool_and_returns_steps():
    model = FakeToolModel(responses=[
        AIMessage("", tool_calls=[{"id": "c1", "name": "rank_players_by_stat",
                                   "args": {"stat": "shots", "period": 1}}]),
        AIMessage("João teve mais finalizações no primeiro tempo: 1."),
    ], received=[])
    agent = build_agent(MATCH, llm=model)

    result = ask_agent(agent, "Quem finalizou mais no 1º tempo?",
                       history=[{"role": "user", "content": "Oi"},
                                {"role": "assistant", "content": "Olá!"}])

    assert result["answer"] == "João teve mais finalizações no primeiro tempo: 1."
    [step] = result["steps"]
    assert step["tool"] == "rank_players_by_stat"
    assert step["args"] == {"stat": "shots", "period": 1}
    assert json.loads(step["result"])["leaders"] == ["João"]

    first_call = [m.content for m in model.received[0]]
    assert first_call[-3:] == ["Oi", "Olá!", "Quem finalizou mais no 1º tempo?"]
