"""Transforma os resultados do núcleo em tabelas e gráficos para a tela.

Funções puras (sem chamadas ao Streamlit), para poderem ser testadas.
"""

from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go

from app.core.events import PERIOD_NAMES

TEAM_COLORS = ["#1f77b4", "#d62728"]

GOAL_COLUMNS = ["Minuto", "Período", "Time", "Jogador", "Assistência", "Tipo", "Parte do corpo"]
CARD_COLUMNS = ["Minuto", "Período", "Time", "Jogador", "Cartão"]
SUBSTITUTION_COLUMNS = ["Minuto", "Período", "Time", "Sai", "Entra", "Motivo"]
SHOOTOUT_COLUMNS = ["Cobrança", "Time", "Jogador", "Resultado"]

BODY_PARTS = {
    "Right Foot": "pé direito",
    "Left Foot": "pé esquerdo",
    "Head": "cabeça",
    "Other": "outra",
}

STAT_LABELS = [
    ("shots", "Finalizações"),
    ("shots_on_target", "No alvo"),
    ("passes", "Passes"),
    ("passes_completed", "Passes certos"),
    ("pass_accuracy", "Acerto de passe (%)"),
    ("possession", "Posse estimada (%)"),
    ("corners", "Escanteios"),
    ("fouls", "Faltas"),
    ("offsides", "Impedimentos"),
]

# Estatísticas que vão para o gráfico: contagens na mesma escala.
CHART_STATS = ["shots", "shots_on_target", "corners", "fouls", "offsides"]


def score_line(key_events: Dict[str, Any]) -> str:
    """"Italy 1 x 1 England"."""
    home, away = key_events["teams"]
    return f"{home['name']} {home['goals']} x {away['goals']} {away['name']}"


def match_notes(key_events: Dict[str, Any]) -> List[str]:
    """Observações que mudam a leitura do placar: prorrogação e pênaltis."""
    notes = []
    if key_events.get("extra_time"):
        notes.append("Jogo com prorrogação")
    shootout = key_events.get("penalty_shootout")
    if shootout:
        home, away = key_events["teams"]
        score = shootout["score"]
        notes.append(
            f"Pênaltis: {home['name']} {score.get(home['name'], 0)} x "
            f"{score.get(away['name'], 0)} {away['name']}"
        )
    return notes


def _period(item: Dict[str, Any]) -> str:
    return PERIOD_NAMES.get(item.get("period"), "")


def goals_table(key_events: Dict[str, Any]) -> pd.DataFrame:
    rows = [
        [g["clock"], _period(g), g["team"], g["player"], g.get("assist") or "—",
         g.get("kind") or "—", BODY_PARTS.get(g.get("body_part"), g.get("body_part") or "—")]
        for g in key_events["goals"]
    ]
    return pd.DataFrame(rows, columns=GOAL_COLUMNS)


def cards_table(key_events: Dict[str, Any]) -> pd.DataFrame:
    rows = [[c["clock"], _period(c), c["team"], c["player"], c["card"]] for c in key_events["cards"]]
    return pd.DataFrame(rows, columns=CARD_COLUMNS)


def substitutions_table(key_events: Dict[str, Any]) -> pd.DataFrame:
    rows = [
        [s["clock"], _period(s), s["team"], s["player_out"], s["player_in"], s.get("reason") or "—"]
        for s in key_events["substitutions"]
    ]
    return pd.DataFrame(rows, columns=SUBSTITUTION_COLUMNS)


def shootout_table(key_events: Dict[str, Any]) -> Optional[pd.DataFrame]:
    shootout = key_events.get("penalty_shootout")
    if not shootout:
        return None
    rows = [
        [number, kick["team"], kick["player"], "convertido" if kick["scored"] else "perdido"]
        for number, kick in enumerate(shootout["kicks"], start=1)
    ]
    return pd.DataFrame(rows, columns=SHOOTOUT_COLUMNS)


def _stat_text(value: Any) -> str:
    if value is None:
        return "—"
    return f"{value:.1f}" if isinstance(value, float) else str(value)


def team_stats_table(stats: List[Dict[str, Any]]) -> pd.DataFrame:
    """Uma linha por estatística e uma coluna por time, já como texto.

    Tudo vira texto porque a coluna mistura contagens, porcentagens e "—".
    """
    data = {row["team"]: [_stat_text(row[key]) for key, _ in STAT_LABELS] for row in stats}
    return pd.DataFrame(data, index=[label for _, label in STAT_LABELS])


def team_stats_chart(stats: List[Dict[str, Any]]) -> go.Figure:
    """Barras lado a lado comparando os dois times."""
    labels = dict(STAT_LABELS)
    fig = go.Figure()
    for color, row in zip(TEAM_COLORS, stats):
        fig.add_bar(
            name=row["team"],
            x=[labels[key] for key in CHART_STATS],
            y=[row[key] for key in CHART_STATS],
            marker_color=color,
            text=[row[key] for key in CHART_STATS],
            textposition="outside",
        )
    fig.update_layout(barmode="group", height=360, margin=dict(t=30, b=10, l=10, r=10),
                      legend=dict(orientation="h", y=1.12))
    return fig


def timeline_chart(key_events: Dict[str, Any]) -> go.Figure:
    """Linha do tempo com gols, cartões e substituições, um time em cada faixa."""
    teams = [team["name"] for team in key_events["teams"]]
    markers = {
        "Gol": dict(symbol="circle", size=16, color="#2ca02c"),
        "Cartão amarelo": dict(symbol="square", size=12, color="#f2c80f"),
        "Cartão vermelho": dict(symbol="square", size=12, color="#d62728"),
        "Substituição": dict(symbol="triangle-up", size=10, color="#7f7f7f"),
    }
    points = {kind: {"x": [], "y": [], "text": []} for kind in markers}

    def add(kind, item, description):
        points[kind]["x"].append(item["minute"])
        points[kind]["y"].append(item["team"])
        points[kind]["text"].append(f"{item['clock']} ({_period(item)})<br>{description}")

    for goal in key_events["goals"]:
        assist = f" (assist.: {goal['assist']})" if goal.get("assist") else ""
        add("Gol", goal, f"{goal['player']}{assist}")
    for card in key_events["cards"]:
        kind = "Cartão amarelo" if card["card"] == "amarelo" else "Cartão vermelho"
        add(kind, card, f"{card['player']}: {card['card']}")
    for sub in key_events["substitutions"]:
        add("Substituição", sub, f"sai {sub['player_out']}, entra {sub['player_in']}")

    fig = go.Figure()
    for kind, style in markers.items():
        if points[kind]["x"]:
            fig.add_scatter(
                name=kind, mode="markers", x=points[kind]["x"], y=points[kind]["y"],
                text=points[kind]["text"], hovertemplate="%{text}<extra></extra>", marker=style,
            )
    end = 120 if key_events.get("extra_time") else 90
    for minute in (45, 90, 105) if end == 120 else (45,):
        fig.add_vline(x=minute, line_dash="dot", line_color="#bbbbbb")
    fig.update_layout(
        height=260, margin=dict(t=30, b=10, l=10, r=10),
        xaxis=dict(title="Minuto", range=[0, end + 5], dtick=15),
        yaxis=dict(categoryorder="array", categoryarray=list(reversed(teams))),
        legend=dict(orientation="h", y=1.2),
    )
    return fig


def player_option_label(player: Dict[str, Any]) -> str:
    """"Bonucci (#19) — não entrou" para a lista de jogadores."""
    number = f" (#{player['jersey_number']})" if player.get("jersey_number") is not None else ""
    suffix = "" if player.get("played", True) else " — não entrou"
    return f"{player['name']}{number}{suffix}"


def player_summary_line(profile: Dict[str, Any]) -> str:
    """Linha de apresentação: time, posições, titular ou reserva e minutos."""
    role = "titular" if profile["started"] else "reserva"
    parts = [profile["team"], role, f"{profile['minutes_played']} min"]
    if profile.get("positions"):
        parts.insert(1, ", ".join(profile["positions"]))
    return " · ".join(parts)


def player_metrics(profile: Dict[str, Any]) -> List[Dict[str, str]]:
    """Números do perfil já formatados para st.metric, na ordem de exibição."""
    passes, shots = profile["passes"], profile["shots"]
    tackles, dribbles = profile["tackles"], profile["dribbles"]
    accuracy = f"{passes['accuracy']}% de acerto" if passes.get("accuracy") is not None else None
    return [
        {"label": "Minutos jogados", "value": str(profile["minutes_played"])},
        {"label": "Passes (certos/total)", "value": f"{passes['completed']}/{passes['total']}",
         "help": accuracy},
        {"label": "Finalizações (no alvo)", "value": f"{shots['total']} ({shots['on_target']})"},
        {"label": "Gols", "value": str(shots["goals"])},
        {"label": "Desarmes (ganhos)", "value": f"{tackles['total']} ({tackles['won']})"},
        {"label": "Assistências", "value": str(profile["assists"])},
        {"label": "Passes decisivos", "value": str(profile["key_passes"])},
        {"label": "Interceptações", "value": str(profile["interceptions"])},
        {"label": "Dribles (certos/total)", "value": f"{dribbles['completed']}/{dribbles['total']}"},
        {"label": "Faltas cometidas / sofridas",
         "value": f"{profile['fouls_committed']} / {profile['fouls_won']}"},
    ]
