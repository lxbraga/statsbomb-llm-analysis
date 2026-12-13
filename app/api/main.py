"""API de análise de partidas com FastAPI.

Rodar com:  uvicorn app.api.main:app --reload
Documentação interativa em http://127.0.0.1:8000/docs
"""

import logging
from typing import Callable

import openai
import requests
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from langchain_core.language_models import BaseChatModel

from app.api.schemas import (
    ErrorResponse,
    MatchSummaryRequest,
    MatchSummaryResponse,
    NarrationRequest,
    NarrationResponse,
    PlayerProfileRequest,
    PlayerProfileResponse,
)
from app.core.data import MatchNotFoundError, get_match_data
from app.core.events import extract_key_events
from app.core.llm import LLMNotConfiguredError, get_llm
from app.core.narration import STYLES, narrate_match
from app.core.players import AmbiguousPlayerError, PlayerNotFoundError, player_profile
from app.core.summary import summarize_match

logger = logging.getLogger("uvicorn.error")

app = FastAPI(
    title="StatsBomb LLM Analysis",
    description=(
        "Análise de partidas de futebol com dados abertos da StatsBomb: "
        "sumarização e narração com LLM e perfil de jogadores."
    ),
    version="1.0.0",
)


# --- Dependências (substituídas nos testes) ---------------------------------

def get_summary_llm() -> BaseChatModel:
    return get_llm(temperature=0.2)


def get_llm_factory() -> Callable[[float], BaseChatModel]:
    """Fábrica de LLM: a narração só sabe a temperatura depois de ler o estilo."""
    return lambda temperature: get_llm(temperature=temperature)


# --- Erros do domínio viram respostas HTTP claras ---------------------------

def _error(status_code: int, detail: str, exc: Exception = None, **extra) -> JSONResponse:
    # Falhas de serviços externos (5xx) vão para o log do servidor com a
    # causa original; o cliente recebe só a mensagem amigável.
    if exc is not None and status_code >= 500:
        logger.warning("%s: %s", detail, repr(exc))
    return JSONResponse(status_code=status_code, content={"detail": detail, **extra})


@app.exception_handler(MatchNotFoundError)
def match_not_found(_: Request, exc: MatchNotFoundError):
    return _error(404, str(exc))


@app.exception_handler(PlayerNotFoundError)
def player_not_found(_: Request, exc: PlayerNotFoundError):
    return _error(404, str(exc))


@app.exception_handler(AmbiguousPlayerError)
def ambiguous_player(_: Request, exc: AmbiguousPlayerError):
    return _error(409, str(exc), candidates=exc.candidates)


@app.exception_handler(LLMNotConfiguredError)
def llm_not_configured(_: Request, exc: LLMNotConfiguredError):
    return _error(503, str(exc))


@app.exception_handler(requests.RequestException)
def statsbomb_unavailable(_: Request, exc: requests.RequestException):
    return _error(502, "Falha ao buscar os dados na StatsBomb. Tente novamente.", exc)


@app.exception_handler(openai.RateLimitError)
def openai_rate_limit(_: Request, exc: openai.RateLimitError):
    return _error(429, "Limite de uso da OpenAI atingido.")


@app.exception_handler(openai.APITimeoutError)
def openai_timeout(_: Request, exc: openai.APITimeoutError):
    return _error(504, "A OpenAI demorou demais para responder.", exc)


@app.exception_handler(openai.AuthenticationError)
def openai_auth(_: Request, exc: openai.AuthenticationError):
    return _error(502, "A chave da OpenAI foi recusada (inválida ou expirada).", exc)


@app.exception_handler(openai.APIError)
def openai_error(_: Request, exc: openai.APIError):
    return _error(502, "Erro ao chamar a API da OpenAI.", exc)


ERROR_RESPONSES = {
    404: {"model": ErrorResponse, "description": "Partida ou jogador não encontrado"},
    502: {"model": ErrorResponse, "description": "Falha na StatsBomb ou na OpenAI"},
}


# --- Endpoints --------------------------------------------------------------

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/match_summary", response_model=MatchSummaryResponse, responses=ERROR_RESPONSES)
def match_summary(
    payload: MatchSummaryRequest,
    llm: BaseChatModel = Depends(get_summary_llm),
) -> MatchSummaryResponse:
    """Resumo textual da partida, gerado pelo LLM, e os eventos principais."""
    key_events = extract_key_events(get_match_data(payload.match_id))
    home, away = key_events["teams"]
    return MatchSummaryResponse(
        match_id=payload.match_id,
        score=f"{home['name']} {home['goals']} x {away['goals']} {away['name']}",
        summary=summarize_match(key_events, llm=llm),
        key_events=key_events,
    )


@app.post("/narration", response_model=NarrationResponse, responses=ERROR_RESPONSES)
def narration(
    payload: NarrationRequest,
    llm_factory: Callable[[float], BaseChatModel] = Depends(get_llm_factory),
) -> NarrationResponse:
    """Narração da partida no estilo escolhido: formal, humoristico ou tecnico."""
    match_data = get_match_data(payload.match_id)
    home, away = extract_key_events(match_data)["teams"]
    llm = llm_factory(STYLES[payload.style]["temperature"])
    return NarrationResponse(
        match_id=payload.match_id,
        style=payload.style,
        score=f"{home['name']} {home['goals']} x {away['goals']} {away['name']}",
        narration=narrate_match(match_data, payload.style, llm=llm),
    )


@app.post(
    "/player_profile",
    response_model=PlayerProfileResponse,
    responses={**ERROR_RESPONSES, 409: {"model": ErrorResponse, "description": "Nome corresponde a mais de um jogador"}},
)
def player_profile_endpoint(payload: PlayerProfileRequest) -> PlayerProfileResponse:
    """Perfil detalhado de um jogador na partida (busca por ID ou nome)."""
    match_data = get_match_data(payload.match_id)
    query = payload.player_id if payload.player_id is not None else payload.player_name
    return PlayerProfileResponse(match_id=payload.match_id, **player_profile(match_data, query))
