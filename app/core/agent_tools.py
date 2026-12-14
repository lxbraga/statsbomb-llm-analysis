"""Ferramentas LangChain que o agente usa para consultar uma partida.

As ferramentas ficam presas à partida escolhida (closure sobre match_data):
o LLM nunca precisa saber ou repetir o ID, e não consegue consultar outra
partida por engano.

Erros previsíveis (jogador não encontrado, nome ambíguo, estatística
inválida) voltam como texto para o agente, que pode corrigir a chamada ou
pedir esclarecimento, em vez de derrubar a conversa.
"""

import inspect
from functools import wraps
from typing import Any, Callable, Dict, List, Optional

from langchain_core.tools import BaseTool, tool

from app.core.events import extract_key_events
from app.core.players import AmbiguousPlayerError, PlayerNotFoundError, player_profile
from app.core.queries import STATS, QueryError, compare_players, find_events, flat_profile, rank_players
from app.core.stats import team_stats

STAT_HELP = ", ".join(f"{key} ({info['label']})" for key, info in STATS.items())

EVENT_TYPES_HELP = (
    "Pass (passe), Shot (finalização), Foul Committed (falta cometida), Foul Won (falta sofrida), "
    "Duel (duelo/desarme), Dribble (drible), Interception (interceptação), Ball Recovery "
    "(recuperação de bola), Clearance (corte), Block (bloqueio), Offside (impedimento), "
    "Substitution (substituição), Bad Behaviour (cartão sem falta), Goal Keeper (ação do goleiro)"
)

PERIOD_HELP = "1 = 1º tempo, 2 = 2º tempo, 3 = 1º tempo da prorrogação, 4 = 2º tempo da prorrogação"


def _friendly_errors(func: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except AmbiguousPlayerError as exc:
            return {"erro": str(exc), "candidatos": exc.candidates}
        except (PlayerNotFoundError, QueryError) as exc:
            return {"erro": str(exc)}
    return wrapper


def build_match_tools(match_data: Dict[str, Any]) -> List[BaseTool]:
    """Ferramentas do agente para a partida em match_data."""

    @tool
    @_friendly_errors
    def match_overview() -> Dict[str, Any]:
        """Placar e a lista COMPLETA de gols (autor, assistência, minuto), cartões,
        substituições, prorrogação e disputa de pênaltis. Use para se situar na partida, saber os
        nomes dos times e responder perguntas sobre gols, cartões e substituições."""
        return extract_key_events(match_data)

    @tool
    @_friendly_errors
    def team_statistics() -> List[Dict[str, Any]]:
        """Totais de cada TIME (não de jogadores) na partida inteira: finalizações, no alvo,
        passes, passes certos, acerto de passe, posse estimada, escanteios, faltas e impedimentos.
        Para perguntas sobre jogadores ("quem deu mais passes?"), use rank_players_by_stat."""
        return team_stats(match_data)

    @tool
    @_friendly_errors
    def rank_players_by_stat(
        stat: str,
        period: Optional[int] = None,
        team: Optional[str] = None,
        top: int = 5,
        players: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Ranking de JOGADORES numa estatística. É a ferramenta para perguntas "quem ... mais?",
        como "quem deu mais passes?" ou "qual jogador finalizou mais no primeiro tempo?".
        "leaders" lista todos os empatados em primeiro.

        stat: uma destas chaves: {stats}.
        period: opcional; {periods}. Sem período = partida inteira (sem a disputa de pênaltis).
        team: opcional; nome do time como aparece em match_overview (ex.: "Italy").
        top: quantos jogadores listar.
        players: opcional; restringe o ranking a jogadores específicos (nomes ou partes), para
        perguntas como "qual dos dois fez mais desarmes no 2º tempo?". Todos aparecem, mesmo com zero.
        """
        return rank_players(match_data, stat, period=period, team=team, top=top, players=players)

    @tool
    @_friendly_errors
    def search_events(
        event_type: Optional[str] = None,
        team: Optional[str] = None,
        player: Optional[str] = None,
        period: Optional[int] = None,
        minute_from: Optional[int] = None,
        minute_to: Optional[int] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """Busca eventos da partida com filtros, em ordem cronológica. "total" é o número de
        eventos encontrados; "events" traz no máximo "limit" deles.

        event_type: tipo em inglês, como na StatsBomb: {event_types}.
        team: nome do time como aparece em match_overview.
        player: nome ou parte do nome do jogador.
        period: {periods}.
        minute_from / minute_to: faixa de minutos (o 2º tempo começa no minuto 45).
        """
        return find_events(match_data, event_type=event_type, team=team, player=player,
                           period=period, minute_from=minute_from, minute_to=minute_to, limit=limit)

    @tool
    @_friendly_errors
    def player_stats(player: str) -> Dict[str, Any]:
        """Perfil de um jogador na partida: time, posições, titular ou reserva, minutos jogados,
        passes, finalizações, gols, assistências, desarmes, interceptações, dribles, faltas e
        cartões. player: nome ou parte do nome."""
        return flat_profile(player_profile(match_data, player))

    @tool
    @_friendly_errors
    def compare_two_players(player_a: str, player_b: str) -> Dict[str, Any]:
        """Compara dois jogadores da partida lado a lado. "advantage" diz, para cada estatística,
        quem tem o número maior (ou "empate"). Faltas cometidas e cartões não entram em
        "advantage". player_a / player_b: nome ou parte do nome."""
        return compare_players(match_data, player_a, player_b)

    tools = [match_overview, team_statistics, rank_players_by_stat, search_events,
             player_stats, compare_two_players]
    for item in tools:
        item.description = inspect.cleandoc(item.description).format(
            stats=STAT_HELP, periods=PERIOD_HELP, event_types=EVENT_TYPES_HELP
        )
    return tools
