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
from app.core.events import PERIOD_NAMES, SHOOTOUT_PERIOD, extract_key_events  # noqa: E402
from app.core.players import list_players, player_profile  # noqa: E402
from app.core.queries import STATS, QueryError, compare_players, event_table, rank_players  # noqa: E402
from app.core.stats import team_stats  # noqa: E402
from app.streamlit_app import explore  # noqa: E402
from app.streamlit_app import formatting as fmt  # noqa: E402
from app.streamlit_app.chat import show_chat  # noqa: E402
from app.streamlit_app.texts import show_texts  # noqa: E402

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
        "events": explore.events_frame(event_table(match_data)),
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
    st.subheader("Times")
    st.plotly_chart(fmt.team_stats_chart(stats))
    st.dataframe(fmt.team_stats_table(stats))
    st.caption("Posse estimada pela proporção de passes de cada time.")


def show_ranking(match_data, teams):
    """Quem fez mais de cada estatística, por período e por time."""
    st.subheader("Ranking de jogadores")
    left, middle, right = st.columns(3)
    stat = left.selectbox("Estatística", list(STATS), format_func=lambda k: STATS[k]["label"].capitalize())
    periods = sorted({e["period"] for e in match_data["events"]} - {SHOOTOUT_PERIOD})
    period = middle.selectbox("Período", [None, *periods],
                              format_func=lambda p: "Partida inteira" if p is None else PERIOD_NAMES[p])
    team = right.selectbox("Time", [None, *teams], format_func=lambda t: t or "Os dois times")

    ranking = rank_players(match_data, stat, period=period, team=team, top=10)
    if not ranking["ranking"]:
        st.write(f"Ninguém registrou {ranking['label']} nesse recorte.")
        return
    leaders = ranking["leaders"]
    best = ranking["ranking"][0]["value"]
    who = leaders[0] if len(leaders) == 1 else "empate entre " + ", ".join(leaders)
    st.write(f"Mais {ranking['label']}: **{who}** ({best}).")
    st.plotly_chart(explore.ranking_chart(ranking, teams))


def show_player(match_data, players, teams):
    team = st.radio("Time", teams, horizontal=True, key="player_team")
    include_bench = st.checkbox("Mostrar quem não entrou em campo")
    options = [p for p in players if p["team"] == team and (p["played"] or include_bench)]
    if not options:
        st.info("Nenhum jogador para mostrar.")
        return

    player = st.selectbox("Jogador", options, format_func=fmt.player_option_label, key="player")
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


def show_explorer(events, players, teams):
    """Todos os eventos da partida, com filtros, mapa do campo e gráficos."""
    types = sorted(events["type"].unique(), key=explore.type_label)
    default_types = [t for t in ("Shot",) if t in types]
    last_minute = int(events["minute"].max())
    periods = sorted(events["period_number"].unique())
    period_names = dict(zip(events["period_number"], events["period"]))
    played = [p for p in players if p["played"]]

    highlight = st.radio("Mostrar", [None, *explore.HIGHLIGHTS], horizontal=True,
                         format_func=lambda h: "Tipos escolhidos" if h is None
                         else explore.HIGHLIGHTS[h])
    left, right = st.columns(2)
    chosen_types = left.multiselect("Tipos de evento", types, default=default_types,
                                    format_func=explore.type_label,
                                    placeholder="Todos os tipos", disabled=highlight is not None)
    chosen_teams = right.multiselect("Times", teams, placeholder="Os dois times")
    left, middle, right = st.columns([2, 2, 3])
    player = left.selectbox("Jogador", [None] + played,
                            format_func=lambda p: "Todos" if p is None
                            else f"{p['name']} ({p['team']})")
    chosen_periods = middle.multiselect("Períodos", periods, format_func=period_names.get,
                                        placeholder="Todos os períodos")
    minutes = right.slider("Minutos", 0, last_minute, (0, last_minute))

    filtered = explore.filter_events(
        events, highlight=highlight, types=chosen_types, teams=chosen_teams,
        player_id=player["player_id"] if player else None,
        periods=chosen_periods, minutes=minutes,
    )
    st.write(f"**{len(filtered)}** eventos encontrados.")
    if filtered.empty:
        return

    st.plotly_chart(explore.pitch_map(filtered, teams))
    st.caption(f"{teams[0]} ataca para a direita e {teams[1]} para a esquerda. "
               "Estrelas são gols e quadrados, cartões. "
               "Eventos sem posição no campo não aparecem no mapa.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Eventos por tipo**")
        st.plotly_chart(explore.events_by_type_chart(filtered, teams))
    with right:
        st.markdown("**Eventos ao longo do jogo**")
        st.plotly_chart(explore.events_over_time_chart(filtered, teams))
    st.dataframe(explore.events_display_table(filtered), hide_index=True)


def show_comparison(match_data, players):
    """Dois jogadores quaisquer da partida, lado a lado."""
    played = [p for p in players if p["played"]]
    if len(played) < 2:
        st.info("A partida não tem jogadores suficientes para comparar.")
        return

    def label(p):
        return f"{p['name']} ({p['team']})"

    left, right = st.columns(2)
    first = left.selectbox("Primeiro jogador", played, format_func=label, key="compare_a")
    others = [p for p in played if p["player_id"] != first["player_id"]]
    second = right.selectbox("Segundo jogador", others, format_func=label, key="compare_b")

    try:
        comparison = compare_players(match_data, first["player_id"], second["player_id"])
    except QueryError as error:
        st.warning(str(error))
        return

    a, b = comparison["players"]
    for column, profile in zip((left, right), (a, b)):
        role = "titular" if profile["started"] else "reserva"
        column.caption(" · ".join([", ".join(profile["positions"]) or "posição não informada",
                                   role, f"{profile['minutes_played']} min"]))

    st.plotly_chart(explore.comparison_chart(comparison))
    st.caption("Cada barra divide a estatística entre os dois jogadores; o número é o valor real. "
               "Os totais dependem dos minutos jogados.")
    st.dataframe(explore.comparison_table(comparison), hide_index=True)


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

    teams = [team["name"] for team in key_events["teams"]]
    (events_tab, explore_tab, stats_tab, player_tab, compare_tab, texts_tab,
     agent_tab) = st.tabs([
        "Eventos-chave", "Explorar eventos", "Estatísticas", "Jogador",
        "Comparar jogadores", "Resumo e narração", "Perguntar ao agente",
    ])
    with events_tab:
        show_key_events(key_events)
    with explore_tab:
        show_explorer(match["events"], match["players"], teams)
    with stats_tab:
        show_team_stats(match["stats"])
        show_ranking(match["data"], teams)
    with player_tab:
        show_player(match["data"], match["players"], teams)
    with compare_tab:
        show_comparison(match["data"], match["players"])
    with texts_tab:
        show_texts(match_id, match["data"], key_events)
    with agent_tab:
        show_chat(match_id, match["data"])


main()
