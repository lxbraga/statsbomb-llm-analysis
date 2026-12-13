"""Acesso aos dados abertos da StatsBomb via StatsBombPy.

Os dados de uma partida encerrada não mudam, então ficam em cache em
dois níveis:
  - memória: as últimas partidas usadas pelo processo (API ou Streamlit);
  - disco: um JSON por partida em data/cache/, que sobrevive a reinícios.
    A pasta pode ser trocada pela variável MATCH_CACHE_DIR do .env;
    deixá-la vazia desliga o cache em disco.
"""

import json
import logging
import os
import tempfile
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

import requests
from statsbombpy import sb

from app.core.config import get_settings

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MEMORY_CACHE_SIZE = 32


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

    O resultado vem do cache quando possível e deve ser tratado como
    somente leitura, porque o mesmo objeto é devolvido a cada chamada.

    Levanta ValueError se o ID não for um inteiro positivo e
    MatchNotFoundError se a partida não existir nos dados abertos.
    """
    if isinstance(match_id, bool) or not isinstance(match_id, int) or match_id <= 0:
        raise ValueError(f"match_id deve ser um inteiro positivo, recebido: {match_id!r}")
    return _load_match(match_id)


def clear_cache() -> None:
    """Esvazia o cache em memória (o cache em disco é mantido)."""
    _load_match.cache_clear()


@lru_cache(maxsize=MEMORY_CACHE_SIZE)
def _load_match(match_id: int) -> Dict[str, Any]:
    # Erros não entram no lru_cache: uma falha de rede é tentada de novo
    # na próxima chamada.
    path = _cache_path(match_id)
    cached = _read_cache_file(path) if path else None
    if cached is not None:
        return cached

    match_data = _fetch_match(match_id)
    if path:
        _write_cache_file(path, match_data)
    return match_data


def _fetch_match(match_id: int) -> Dict[str, Any]:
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


def _cache_path(match_id: int) -> Optional[Path]:
    """Caminho do JSON da partida, ou None se o cache em disco está desligado."""
    cache_dir = get_settings().match_cache_dir.strip()
    if not cache_dir:
        return None
    directory = Path(cache_dir)
    if not directory.is_absolute():
        directory = PROJECT_ROOT / directory
    return directory / f"match_{match_id}.json"


def _read_cache_file(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError) as exc:
        # Arquivo corrompido ou ilegível: busca de novo na StatsBomb.
        logger.warning("Cache inválido em %s, ignorando: %s", path, exc)
        return None
    if not isinstance(data, dict) or not {"match_id", "events", "lineups"} <= data.keys():
        logger.warning("Cache com formato inesperado em %s, ignorando", path)
        return None
    return data


def _write_cache_file(path: Path, match_data: Dict[str, Any]) -> None:
    # Escreve num arquivo temporário e renomeia, para que outro processo
    # nunca leia um JSON pela metade. Falhar aqui não impede a resposta.
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(match_data, file, ensure_ascii=False)
            os.replace(tmp_name, path)
        except BaseException:
            os.unlink(tmp_name)
            raise
    except OSError as exc:
        logger.warning("Não foi possível gravar o cache em %s: %s", path, exc)
