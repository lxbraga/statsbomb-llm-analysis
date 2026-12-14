"""Tabelas e gráficos da exploração de eventos e da comparação de jogadores.

Funções puras (sem chamadas ao Streamlit), como em formatting.py.
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd
import plotly.graph_objects as go

from app.core.queries import STATS
from app.streamlit_app.formatting import TEAM_COLORS

PITCH_LENGTH, PITCH_WIDTH = 120, 80

# Tipos de evento mais comuns traduzidos; os outros aparecem em inglês.
EVENT_TYPES = {
    "Pass": "Passe",
    "Ball Receipt*": "Recepção",
    "Carry": "Condução",
    "Pressure": "Pressão",
    "Shot": "Finalização",
    "Duel": "Duelo",
    "Dribble": "Drible",
    "Dribbled Past": "Driblado",
    "Interception": "Interceptação",
    "Clearance": "Corte",
    "Block": "Bloqueio",
    "Ball Recovery": "Recuperação de bola",
    "Foul Committed": "Falta cometida",
    "Foul Won": "Falta sofrida",
    "Goal Keeper": "Goleiro",
    "Miscontrol": "Domínio errado",
    "Dispossessed": "Perda da posse",
    "Substitution": "Substituição",
    "Offside": "Impedimento",
    "Own Goal For": "Gol contra (a favor)",
    "Own Goal Against": "Gol contra",
    "Bad Behaviour": "Indisciplina",
    "Injury Stoppage": "Parada por lesão",
    "Half Start": "Início do período",
    "Half End": "Fim do período",
    "Starting XI": "Escalação",
    "Tactical Shift": "Mudança tática",
    "Referee Ball-Drop": "Bola ao chão",
    "Shield": "Proteção da bola",
    "50/50": "Dividida",
    "Error": "Erro",
    "Player On": "Jogador volta",
    "Player Off": "Jogador sai",
}

EVENT_COLUMNS = {
    "clock": "Minuto",
    "period": "Período",
    "type_label": "Tipo",
    "team": "Time",
    "player": "Jogador",
    "detail": "Detalhe",
}


def type_label(event_type: str) -> str:
    return EVENT_TYPES.get(event_type, event_type)


def events_frame(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    """Linhas de queries.event_table como DataFrame, com o tipo traduzido."""
    frame = pd.DataFrame(rows)
    frame["type_label"] = frame["type"].map(type_label)
    return frame


def filter_events(
    frame: pd.DataFrame,
    types: Sequence[str] = (),
    teams: Sequence[str] = (),
    player_id: Optional[int] = None,
    periods: Sequence[int] = (),
    minutes: Optional[Tuple[int, int]] = None,
) -> pd.DataFrame:
    """Aplica os filtros da tela. Uma lista vazia significa "sem filtro"."""
    mask = pd.Series(True, index=frame.index)
    if types:
        mask &= frame["type"].isin(types)
    if teams:
        mask &= frame["team"].isin(teams)
    if player_id is not None:
        mask &= frame["player_id"] == player_id
    if periods:
        mask &= frame["period_number"].isin(periods)
    if minutes is not None:
        mask &= frame["minute"].between(*minutes)
    return frame[mask]


def events_display_table(frame: pd.DataFrame) -> pd.DataFrame:
    table = frame[list(EVENT_COLUMNS)].rename(columns=EVENT_COLUMNS)
    return table.fillna("—").replace("", "—")


def events_by_type_chart(frame: pd.DataFrame, teams: List[str], top: int = 10) -> go.Figure:
    """Quantidade de eventos por tipo, com uma barra para cada time."""
    counts = frame.groupby(["type_label", "team"]).size().unstack(fill_value=0)
    counts = counts.reindex(columns=teams, fill_value=0)
    counts = counts.loc[counts.sum(axis=1).sort_values().index[-top:]]
    fig = go.Figure()
    for color, team in zip(TEAM_COLORS, teams):
        fig.add_bar(name=team, y=counts.index, x=counts[team], orientation="h",
                    marker_color=color, text=counts[team], textposition="outside",
                    cliponaxis=False)
    fig.update_layout(barmode="group", height=max(260, 40 * len(counts) + 80),
                      margin=dict(t=30, b=10, l=10, r=10), legend=dict(orientation="h", y=1.1))
    return fig


def events_over_time_chart(frame: pd.DataFrame, teams: List[str]) -> go.Figure:
    """Eventos a cada 5 minutos de jogo, por time."""
    fig = go.Figure()
    for color, team in zip(TEAM_COLORS, teams):
        minutes = frame.loc[frame["team"] == team, "minute"]
        fig.add_histogram(name=team, x=minutes, xbins=dict(start=0, size=5), marker_color=color)
    fig.update_layout(barmode="group", height=280, margin=dict(t=30, b=10, l=10, r=10),
                      xaxis=dict(title="Minuto", dtick=15), yaxis=dict(title="Eventos"),
                      legend=dict(orientation="h", y=1.15))
    return fig


def pitch_coordinates(frame: pd.DataFrame, home_team: str) -> pd.DataFrame:
    """Posições para o mapa: o mandante ataca para a direita e o visitante para a esquerda.

    Nos dados da StatsBomb, cada time tem as próprias coordenadas, sempre
    atacando para a direita. Para os dois times caberem no mesmo campo,
    as posições do visitante são espelhadas.
    """
    placed = frame.dropna(subset=["x", "y"]).copy()
    away = placed["team"] != home_team
    placed.loc[away, "x"] = PITCH_LENGTH - placed.loc[away, "x"]
    placed.loc[away, "y"] = PITCH_WIDTH - placed.loc[away, "y"]
    return placed


def _pitch_shapes() -> List[Dict[str, Any]]:
    line = dict(color="#9e9e9e", width=1.5)

    def rect(x0, y0, x1, y1):
        return dict(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=line, layer="below")

    middle = PITCH_WIDTH / 2
    shapes = [
        rect(0, 0, PITCH_LENGTH, PITCH_WIDTH),
        dict(type="line", x0=60, y0=0, x1=60, y1=PITCH_WIDTH, line=line, layer="below"),
        dict(type="circle", x0=50, y0=middle - 10, x1=70, y1=middle + 10, line=line, layer="below"),
    ]
    for goal_line, inward in ((0, 1), (PITCH_LENGTH, -1)):
        shapes += [
            rect(goal_line, middle - 22, goal_line + inward * 18, middle + 22),  # grande área
            rect(goal_line, middle - 10, goal_line + inward * 6, middle + 10),   # pequena área
            rect(goal_line, middle - 4, goal_line - inward * 2, middle + 4),     # gol
        ]
    return shapes


def pitch_map(frame: pd.DataFrame, teams: List[str], max_points: int = 1500) -> go.Figure:
    """Mapa do campo com os eventos filtrados; gols aparecem como estrelas."""
    placed = pitch_coordinates(frame, teams[0])
    if len(placed) > max_points:
        placed = placed.sample(max_points, random_state=0)
    fig = go.Figure()
    for color, team in zip(TEAM_COLORS, teams):
        # Gols num traço à parte, para a legenda mostrar o símbolo comum do time.
        for goal in (False, True):
            rows = placed[(placed["team"] == team) & (placed["goal"] == goal)]
            hover = (rows["clock"] + " (" + rows["period"] + ")<br>" + rows["type_label"] + ": "
                     + rows["player"].fillna("—") + "<br>" + rows["detail"].fillna(""))
            fig.add_scatter(
                name=team, legendgroup=team, showlegend=not goal, mode="markers",
                x=rows["x"], y=rows["y"], text=hover, hovertemplate="%{text}<extra></extra>",
                marker=dict(color=color, size=18 if goal else 8,
                            symbol="star" if goal else "circle", opacity=0.9 if goal else 0.7,
                            line=dict(width=0.5, color="white")),
            )
    fig.update_layout(
        shapes=_pitch_shapes(), height=460, plot_bgcolor="#f3f8f1",
        margin=dict(t=30, b=10, l=10, r=10), legend=dict(orientation="h", y=1.08),
        xaxis=dict(range=[-4, PITCH_LENGTH + 4], visible=False),
        # y cresce para baixo nos dados da StatsBomb.
        yaxis=dict(range=[PITCH_WIDTH + 4, -4], visible=False, scaleanchor="x"),
    )
    return fig


# --- comparação de jogadores ------------------------------------------------

COMPARISON_LABELS = {
    "minutes_played": "Minutos jogados",
    "pass_accuracy": "Acerto de passe (%)",
    **{key: value["label"].capitalize() for key, value in STATS.items()},
}


def comparison_table(comparison: Dict[str, Any]) -> pd.DataFrame:
    """Uma linha por estatística: valor de cada jogador e quem leva vantagem."""
    a, b = comparison["players"]
    rows = []
    for stat, winner in comparison["advantage"].items():
        rows.append({
            "Estatística": COMPARISON_LABELS.get(stat, stat),
            a["name"]: "—" if a[stat] is None else str(a[stat]),
            b["name"]: "—" if b[stat] is None else str(b[stat]),
            "Vantagem": winner,
        })
    return pd.DataFrame(rows)


def comparison_shares(value_a: Optional[float], value_b: Optional[float]) -> Tuple[float, float]:
    """Parte de cada jogador no total da estatística, de 0 a 1.

    Serve para comparar estatísticas de escalas diferentes (130 passes e
    2 finalizações) no mesmo gráfico. Sem dado ou zero dos dois lados, a
    barra fica vazia.
    """
    if value_a is None or value_b is None or value_a + value_b == 0:
        return 0.0, 0.0
    total = value_a + value_b
    return value_a / total, value_b / total


def comparison_chart(comparison: Dict[str, Any]) -> go.Figure:
    """Barras opostas: cada linha divide a estatística entre os dois jogadores."""
    a, b = comparison["players"]
    stats = [stat for stat in comparison["advantage"] if stat != "minutes_played"]
    labels = [COMPARISON_LABELS.get(stat, stat) for stat in reversed(stats)]
    shares = [comparison_shares(a[stat], b[stat]) for stat in reversed(stats)]

    def text(player, stat):
        return "—" if player[stat] is None else str(player[stat])

    fig = go.Figure()
    fig.add_bar(name=a["name"], y=labels, x=[-share for share, _ in shares], orientation="h",
                marker_color=TEAM_COLORS[0], text=[text(a, s) for s in reversed(stats)],
                textposition="inside", insidetextanchor="start", hoverinfo="skip")
    fig.add_bar(name=b["name"], y=labels, x=[share for _, share in shares], orientation="h",
                marker_color=TEAM_COLORS[1], text=[text(b, s) for s in reversed(stats)],
                textposition="inside", insidetextanchor="start", hoverinfo="skip")
    # Sem barra (zero dos dois lados ou sem dado), o valor vai no centro da linha.
    for label, (share_a, share_b), stat in zip(labels, shares, reversed(stats)):
        if share_a == share_b == 0:
            fig.add_annotation(x=0, y=label, text=f"{text(a, stat)} x {text(b, stat)}",
                               showarrow=False, font=dict(color="#9e9e9e"))
    fig.update_layout(
        barmode="relative", height=40 * len(stats) + 90, margin=dict(t=30, b=10, l=10, r=10),
        xaxis=dict(range=[-1, 1], tickvals=[-1, -0.5, 0, 0.5, 1],
                   ticktext=["100%", "50%", "0", "50%", "100%"], zeroline=True),
        legend=dict(orientation="h", y=1.08),
    )
    return fig
