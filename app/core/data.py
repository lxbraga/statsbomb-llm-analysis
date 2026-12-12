"""Acesso aos dados abertos da StatsBomb via StatsBombPy."""

import warnings
from typing import Any, Dict

import requests
from statsbombpy import sb


class MatchNotFoundError(Exception):
    """A partida pedida não existe nos dados abertos da StatsBomb."""


def get_match_data(match_id: int) -> Dict[str, Any]:
    """Busca os dados brutos de uma partida pelo ID.

    Retorna um dicionário com:
      - "match_id": o ID pedido;
      - "events": lista de eventos no formato original da StatsBomb,
        em ordem cronológica (campo "index");
      - "lineups": lista com a escalação de cada time
        (team_id, team_name e lineup com os jogadores).

    Levanta ValueError se o ID não for um inteiro positivo e
    MatchNotFoundError se a partida não existir nos dados abertos.
    """
    if isinstance(match_id, bool) or not isinstance(match_id, int) or match_id <= 0:
        raise ValueError(f"match_id deve ser um inteiro positivo, recebido: {match_id!r}")

    try:
        with warnings.catch_warnings():
            # O StatsBombPy avisa a cada chamada que está usando os dados
            # abertos sem credenciais; o aviso não é útil aqui.
            warnings.simplefilter("ignore")
            events = sb.events(match_id=match_id, fmt="dict")
            lineups = sb.lineups(match_id=match_id, fmt="dict")
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            raise MatchNotFoundError(
                f"Partida {match_id} não encontrada nos dados abertos da StatsBomb"
            ) from exc
        raise

    return {
        "match_id": match_id,
        "events": sorted(events.values(), key=lambda e: e["index"]),
        "lineups": list(lineups.values()),
    }
