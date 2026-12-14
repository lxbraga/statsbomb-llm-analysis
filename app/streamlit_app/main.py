"""Interface Streamlit para analisar uma partida da StatsBomb.

Rode a partir da raiz do projeto:
    streamlit run app/streamlit_app/main.py
"""

import sys
from pathlib import Path

# O Streamlit põe a pasta deste arquivo no sys.path, não a raiz do projeto.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import requests  # noqa: E402
import streamlit as st  # noqa: E402

from app.core.catalog import list_competitions, list_matches, match_label  # noqa: E402
from app.core.data import MatchNotFoundError, get_match_data  # noqa: E402
from app.core.events import extract_key_events  # noqa: E402
from app.core.players import list_players, player_profile  # noqa: E402
from app.core.stats import team_stats  # noqa: E402
from app.streamlit_app import formatting as fmt  # noqa: E402
from app.streamlit_app.chat import show_chat  # noqa: E402

DEFAULT_MATCH_ID = 3795506  # final da Euro 2020: Itália x Inglaterra
DEFAULT_COMPETITION = ("UEFA Euro", "2020")


# --- carregamento (com cache do Streamlit) ----------------------------------

@st.cache_data(show_spinner="Buscando competições...", ttl=24 * 3600)
def load_competitions():
    return list_competitions()


@st.cache_data(show_spinner="Buscando partidas...", ttl=24 * 3600)
def load_matches(competition_id: int, season_id: int):
    return list_matches(competition_id, season_id)


@st.cache_resource(show_spinner="Baixando os eventos da partida...", max_entries=16)
def load_match(match_id: int):
    """Dados da partida e tudo que é calculado uma vez só a partir deles.

    cache_resource devolve o mesmo objeto sem copiar: trate como somente leitura.
    """
    match_data = get_match_data(match_id)
    return {
        "data": match_data,
        "key_events": extract_key_events(match_data),
        "stats": team_stats(match_data),
        "players": list_players(match_data),
    }


# --- escolha da partida -----------------------------------------------------

def pick_from_catalog():
    """Competição → partida. Devolve o ID escolhido, ou None se o catálogo falhar."""
    try:
        competitions = load_competitions()
    except requests.RequestException:
        st.sidebar.warning("Não foi possível carregar o catálogo. Use a busca por ID.")
        return None

    default = next(
        (i for i, c in enumerate(competitions)
         if (c["competition_name"], c["season_name"]) == DEFAULT_COMPETITION),
        0,
    )
    competition = st.sidebar.selectbox(
        "Competição", competitions, index=default,
        format_func=lambda c: f"{c['competition_name']} {c['season_name']}"
        + (" (feminino)" if c.get("gender") == "female" else ""),
    )

    try:
        matches = load_matches(competition["competition_id"], competition["season_id"])
    except requests.RequestException:
        st.sidebar.warning("Não foi possível carregar as partidas. Use a busca por ID.")
        return None
    if not matches:
        st.sidebar.info("Nenhuma partida disponível nessa competição.")
        return None

    default_match = next(
        (i for i, m in enumerate(matches) if m["match_id"] == DEFAULT_MATCH_ID), len(matches) - 1
    )
    match = st.sidebar.selectbox("Partida", matches, index=default_match, format_func=match_label)
    return match["match_id"]


def pick_match_id():
    st.sidebar.header("Partida")
    mode = st.sidebar.radio("Escolher por", ["Competição", "ID"], horizontal=True)
    match_id = pick_from_catalog() if mode == "Competição" else None
    if match_id is None:
        match_id = int(st.sidebar.number_input(
            "ID da partida", min_value=1, value=DEFAULT_MATCH_ID, step=1,
            help="ID da partida nos dados abertos da StatsBomb.",
        ))
    st.sidebar.caption(f"ID selecionado: {match_id}")
    return match_id


# --- seções -----------------------------------------------------------------

def show_header(key_events):
    st.title(fmt.score_line(key_events))
    notes = fmt.match_notes(key_events)
    if notes:
        st.caption(" · ".join(notes))


def show_key_events(key_events):
    st.plotly_chart(fmt.timeline_chart(key_events))

    sections = [
        ("Gols", fmt.goals_table(key_events), "Nenhum gol."),
        ("Cartões", fmt.cards_table(key_events), "Nenhum cartão."),
        ("Substituições", fmt.substitutions_table(key_events), "Nenhuma substituição."),
    ]
    for title, table, empty in sections:
        st.subheader(title)
        if table.empty:
            st.write(empty)
        else:
            st.dataframe(table, hide_index=True)

    shootout = fmt.shootout_table(key_events)
    if shootout is not None:
        st.subheader("Disputa de pênaltis")
        st.dataframe(shootout, hide_index=True)


def show_team_stats(stats):
    st.plotly_chart(fmt.team_stats_chart(stats))
    st.dataframe(fmt.team_stats_table(stats))
    st.caption("Posse estimada pela proporção de passes de cada time.")


def show_player(match_data, players, teams):
    team = st.radio("Time", teams, horizontal=True)
    include_bench = st.checkbox("Mostrar quem não entrou em campo")
    options = [p for p in players if p["team"] == team and (p["played"] or include_bench)]
    if not options:
        st.info("Nenhum jogador para mostrar.")
        return

    player = st.selectbox("Jogador", options, format_func=fmt.player_option_label)
    profile = player_profile(match_data, player["player_id"])

    st.subheader(profile["name"])
    if profile["full_name"] != profile["name"]:
        st.caption(profile["full_name"])
    st.write(fmt.player_summary_line(profile))

    metrics = fmt.player_metrics(profile)
    for start in range(0, len(metrics), 5):
        for column, metric in zip(st.columns(5), metrics[start:start + 5]):
            column.metric(metric["label"], metric["value"], help=metric.get("help"))

    if profile["cards"]:
        st.write("Cartões: " + ", ".join(f"{c['card']} ({c['clock']})" for c in profile["cards"]))


# --- página -----------------------------------------------------------------

def main():
    st.set_page_config(page_title="Análise de partidas StatsBomb", page_icon="⚽", layout="wide")
    match_id = pick_match_id()

    try:
        match = load_match(match_id)
    except MatchNotFoundError:
        st.error(f"A partida {match_id} não existe nos dados abertos da StatsBomb.")
        return
    except requests.RequestException:
        st.error("Não foi possível falar com a StatsBomb agora. Tente de novo em instantes.")
        return

    key_events = match["key_events"]
    show_header(key_events)

    events_tab, stats_tab, player_tab, agent_tab = st.tabs(
        ["Eventos-chave", "Estatísticas dos times", "Jogador", "Perguntar ao agente"]
    )
    with events_tab:
        show_key_events(key_events)
    with stats_tab:
        show_team_stats(match["stats"])
    with player_tab:
        teams = [team["name"] for team in key_events["teams"]]
        show_player(match["data"], match["players"], teams)
    with agent_tab:
        show_chat(match_id, match["data"])


main()
