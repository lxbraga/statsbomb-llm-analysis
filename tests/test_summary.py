import pytest
from langchain_core.language_models import FakeListChatModel

from app.core.config import Settings
from app.core.llm import LLMNotConfiguredError, get_llm
from app.core.summary import format_match_facts, summarize_match


def key_events(**overrides):
    base = {
        "match_id": 1,
        "teams": [
            {"id": 1, "name": "Time A", "goals": 3},
            {"id": 2, "name": "Time B", "goals": 1},
        ],
        "goals": [
            {"period": 1, "clock": "10'", "team": "Time A", "player": "João", "assist": "Ana", "kind": "jogada"},
            {"period": 2, "clock": "52'", "team": "Time A", "player": "Bruno", "assist": None, "kind": "gol contra"},
            {"period": 2, "clock": "70'", "team": "Time A", "player": "Lucas", "assist": None, "kind": "pênalti"},
        ],
        "cards": [{"period": 2, "clock": "90+2'", "team": "Time B", "player": "Diego", "card": "vermelho"}],
        "substitutions": [{"period": 2, "clock": "60'", "team": "Time B", "player_out": "Carlos",
                           "player_in": "Pedro", "reason": "tática"}],
        "penalty_shootout": None,
    }
    base.update(overrides)
    return base


def test_facts_describe_score_winner_and_events():
    facts = format_match_facts(key_events())

    assert "Placar: Time A 3 x 1 Time B" in facts
    assert "Resultado: vitória de Time A no tempo regulamentar" in facts
    assert "- 10' (1º tempo) Time A: João (jogada), assistência de Ana" in facts
    assert "- 52' (2º tempo) Time A: Bruno (gol contra)\n" in facts
    # Sem assistência escrito por extenso, para o LLM não inventar uma.
    assert "- 70' (2º tempo) Time A: Lucas (pênalti), sem assistência" in facts
    assert "- 90+2' (2º tempo) Time B: Diego (cartão vermelho)" in facts
    assert "Total de cartões: Time A 0 amarelos; Time B 0 amarelos e 1 vermelho" in facts
    assert "- 60' (2º tempo) Time B: sai Carlos, entra Pedro (tática)" in facts
    assert "pênaltis" not in facts


def test_facts_name_extra_time_periods():
    facts = format_match_facts(key_events(cards=[
        {"period": 3, "clock": "105'", "team": "Time A", "player": "João", "card": "amarelo"},
        {"period": 4, "clock": "112'", "team": "Time B", "player": "Diego", "card": "amarelo"},
    ]))

    assert "- 105' (1º tempo da prorrogação) Time A: João (cartão amarelo)" in facts
    assert "- 112' (2º tempo da prorrogação) Time B: Diego (cartão amarelo)" in facts


def test_facts_for_draw_with_penalty_shootout():
    facts = format_match_facts(key_events(
        teams=[{"id": 1, "name": "Time A", "goals": 1}, {"id": 2, "name": "Time B", "goals": 1}],
        extra_time=True,
        penalty_shootout={"score": {"Time A": 3, "Time B": 2}, "kicks": []},
    ))

    assert "Resultado: empate com prorrogação" in facts
    assert "Disputa de pênaltis: Time A 3 x Time B 2 (vencedor: Time A)" in facts


def test_facts_without_events():
    facts = format_match_facts(key_events(goals=[], cards=[], substitutions=[]))

    assert "Gols:\n- nenhum" in facts
    assert "Cartões:\n- nenhum" in facts
    assert "Substituições:\n- nenhuma" in facts
    assert "Total de cartões" not in facts


def test_card_totals_count_yellows_and_second_yellow_as_red():
    facts = format_match_facts(key_events(cards=[
        {"clock": "20'", "team": "Time A", "player": "João", "card": "amarelo"},
        {"clock": "30'", "team": "Time A", "player": "Ana", "card": "amarelo"},
        {"clock": "70'", "team": "Time A", "player": "Ana", "card": "segundo amarelo"},
        {"clock": "80'", "team": "Time B", "player": "Diego", "card": "amarelo"},
    ]))

    assert "Total de cartões: Time A 3 amarelos e 1 vermelho; Time B 1 amarelo" in facts


def test_summarize_match_returns_llm_text():
    llm = FakeListChatModel(responses=["  O Time A venceu o Time B por 3 a 1.  "])

    assert summarize_match(key_events(), llm=llm) == "O Time A venceu o Time B por 3 a 1."


def test_get_llm_without_key_raises():
    with pytest.raises(LLMNotConfiguredError):
        get_llm(settings=Settings(_env_file=None, openai_api_key=""))


def test_get_llm_uses_configured_model():
    llm = get_llm(settings=Settings(_env_file=None, openai_api_key="sk-test", openai_model="gpt-4o-mini"))

    assert llm.model_name == "gpt-4o-mini"
