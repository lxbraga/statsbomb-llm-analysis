"""Modelos Pydantic de entrada e saída da API."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field, PositiveInt, model_validator

from app.core.narration import NarrationStyle


# --- Entradas ---------------------------------------------------------------

class MatchSummaryRequest(BaseModel):
    match_id: PositiveInt = Field(description="ID da partida nos dados abertos da StatsBomb", examples=[3788741])


class PlayerProfileRequest(BaseModel):
    match_id: PositiveInt = Field(description="ID da partida nos dados abertos da StatsBomb", examples=[3788741])
    player_id: Optional[PositiveInt] = Field(default=None, description="ID do jogador na StatsBomb")
    player_name: Optional[str] = Field(
        default=None,
        description="Nome, apelido ou trecho do nome (ignora maiúsculas e acentos)",
        examples=["Insigne"],
    )

    @model_validator(mode="after")
    def exactly_one_player_field(self):
        has_id = self.player_id is not None
        has_name = bool(self.player_name and self.player_name.strip())
        if has_id == has_name:
            raise ValueError("Informe exatamente um entre player_id e player_name")
        return self


class NarrationRequest(BaseModel):
    match_id: PositiveInt = Field(description="ID da partida nos dados abertos da StatsBomb", examples=[3788741])
    style: NarrationStyle = Field(
        default=NarrationStyle.FORMAL,
        description="formal (técnico e objetivo), humoristico (descontraído) ou tecnico (análise detalhada)",
    )


# --- Saída de /match_summary ------------------------------------------------

class TeamScore(BaseModel):
    id: int
    name: str
    goals: int


class Goal(BaseModel):
    period: int
    minute: int
    clock: str
    team: str
    player: Optional[str]
    assist: Optional[str]
    kind: str
    body_part: Optional[str]


class Card(BaseModel):
    period: int
    minute: int
    clock: str
    team: str
    player: Optional[str]
    card: str


class Substitution(BaseModel):
    period: int
    minute: int
    clock: str
    team: str
    player_out: Optional[str]
    player_in: Optional[str]
    reason: Optional[str]


class PenaltyKick(BaseModel):
    team: str
    player: Optional[str]
    scored: bool


class PenaltyShootout(BaseModel):
    score: Dict[str, int]
    kicks: List[PenaltyKick]


class KeyEvents(BaseModel):
    teams: List[TeamScore]
    goals: List[Goal]
    cards: List[Card]
    substitutions: List[Substitution]
    extra_time: bool
    penalty_shootout: Optional[PenaltyShootout]


class MatchSummaryResponse(BaseModel):
    match_id: int
    score: str = Field(description='Placar em texto, ex.: "Turkey 0 x 3 Italy"')
    summary: str = Field(description="Resumo da partida gerado pelo LLM")
    key_events: KeyEvents


# --- Saída de /narration ----------------------------------------------------

class NarrationResponse(BaseModel):
    match_id: int
    style: NarrationStyle
    score: str = Field(description='Placar em texto, ex.: "Turkey 0 x 3 Italy"')
    narration: str = Field(description="Narração gerada pelo LLM no estilo escolhido")


# --- Saída de /player_profile -----------------------------------------------

class PassStats(BaseModel):
    total: int
    completed: int
    accuracy: Optional[float] = Field(description="Percentual de acerto; nulo se não houve passes")


class ShotStats(BaseModel):
    total: int
    on_target: int
    goals: int


class TackleStats(BaseModel):
    total: int
    won: int


class DribbleStats(BaseModel):
    total: int
    completed: int


class PlayerCard(BaseModel):
    clock: str
    card: str


class PlayerProfileResponse(BaseModel):
    match_id: int
    player_id: int
    name: str
    full_name: str
    team: str
    jersey_number: Optional[int]
    positions: List[str]
    started: bool
    minutes_played: int
    passes: PassStats
    shots: ShotStats
    tackles: TackleStats
    assists: int
    key_passes: int
    interceptions: int
    dribbles: DribbleStats
    fouls_committed: int
    fouls_won: int
    cards: List[PlayerCard]


class ErrorResponse(BaseModel):
    detail: str
    candidates: Optional[List[str]] = None
