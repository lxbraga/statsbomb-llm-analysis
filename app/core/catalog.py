"""Catálogo dos dados abertos: competições, temporadas e partidas.

Serve para escolher uma partida sem precisar saber o ID de cor.
"""

import warnings
from typing import Any, Dict, List

from statsbombpy import sb


def list_competitions() -> List[Dict[str, Any]]:
    """Competições e temporadas disponíveis, por nome e da mais recente para a mais antiga."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = sb.competitions(fmt="dict")

    competitions = [
        {
            "competition_id": item["competition_id"],
            "season_id": item["season_id"],
            "competition_name": item["competition_name"],
            "season_name": item["season_name"],
            "country_name": item.get("country_name"),
            "gender": item.get("competition_gender"),
        }
        for item in raw.values()
    ]
    # Ordena por nome e, dentro da competição, da temporada mais nova à mais antiga.
    competitions.sort(key=lambda c: c["season_name"], reverse=True)
    competitions.sort(key=lambda c: (c["competition_name"], c["gender"] or ""))
    return competitions


def list_matches(competition_id: int, season_id: int) -> List[Dict[str, Any]]:
    """Partidas de uma competição e temporada, em ordem de data."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raw = sb.matches(competition_id=competition_id, season_id=season_id, fmt="dict")

    matches = [
        {
            "match_id": item["match_id"],
            "date": item.get("match_date"),
            "home_team": item["home_team"]["home_team_name"],
            "away_team": item["away_team"]["away_team_name"],
            "home_score": item.get("home_score"),
            "away_score": item.get("away_score"),
            "stage": (item.get("competition_stage") or {}).get("name"),
        }
        for item in raw.values()
    ]
    matches.sort(key=lambda m: (m["date"] or "", m["match_id"]))
    return matches


def match_label(match: Dict[str, Any]) -> str:
    """Texto curto para listar a partida: "2021-07-11 · Italy 1 x 1 England (Final)"."""
    label = f"{match['home_team']} {match['home_score']} x {match['away_score']} {match['away_team']}"
    if match.get("date"):
        label = f"{match['date']} · {label}"
    if match.get("stage"):
        label = f"{label} ({match['stage']})"
    return label
