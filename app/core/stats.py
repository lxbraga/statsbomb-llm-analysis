"""Estatísticas coletivas de cada time na partida (sem LLM)."""

from typing import Any, Dict, List

from app.core.events import SHOOTOUT_PERIOD, teams_in_order
from app.core.players import SHOT_ON_TARGET


def team_stats(match_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Números de cada time, na mesma ordem de extract_key_events.

    A posse de bola é estimada pela proporção de passes de cada time,
    porque a StatsBomb não traz a posse pronta. Lances da disputa de
    pênaltis ficam de fora.
    """
    events = [e for e in match_data["events"] if e["period"] != SHOOTOUT_PERIOD]
    teams = teams_in_order(events, match_data["lineups"])

    rows = []
    for team in teams:
        own = [e for e in events if e["team"]["id"] == team["id"]]
        passes = [e for e in own if e["type"]["name"] == "Pass"]
        shots = [e for e in own if e["type"]["name"] == "Shot"]
        rows.append({
            "team": team["name"],
            "shots": len(shots),
            "shots_on_target": sum(s["shot"]["outcome"]["name"] in SHOT_ON_TARGET for s in shots),
            "passes": len(passes),
            "passes_completed": sum("outcome" not in p["pass"] for p in passes),
            "corners": sum(p["pass"].get("type", {}).get("name") == "Corner" for p in passes),
            "fouls": sum(e["type"]["name"] == "Foul Committed" for e in own),
            "offsides": sum(e["type"]["name"] == "Offside" for e in own),
        })

    total_passes = sum(row["passes"] for row in rows)
    for row in rows:
        row["pass_accuracy"] = round(100 * row["passes_completed"] / row["passes"], 1) if row["passes"] else None
        row["possession"] = round(100 * row["passes"] / total_passes, 1) if total_passes else None
    return rows
