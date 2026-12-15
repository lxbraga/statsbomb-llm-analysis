# StatsBomb LLM Analysis

Análise de partidas de futebol com os dados abertos da [StatsBomb](https://github.com/statsbomb/open-data)
e modelos de linguagem (LLM).

## Objetivo

Transformar os eventos brutos de uma partida (milhares de passes, finalizações, faltas...) em
informação útil: o perfil de um jogador, um resumo do jogo, uma narração no estilo escolhido e
respostas a perguntas em linguagem natural.

O projeto tem duas versões independentes, que cobrem as mesmas funcionalidades:

| Funcionalidade | API (FastAPI + LLM) | Interface (Streamlit + LangChain) |
|---|---|---|
| Dados brutos da partida | função `get_match_data` | escolha da partida por competição ou por ID |
| Eventos principais | dentro de `/match_summary` | aba "Eventos-chave", com linha do tempo |
| Resumo com LLM | `POST /match_summary` | aba "Resumo e narração" |
| Narração (formal, humorístico, técnico) | `POST /narration` | aba "Resumo e narração" |
| Perfil de jogador | `POST /player_profile` | aba "Jogador" |
| Perguntas em linguagem natural | — | aba "Perguntar ao agente" (agente ReAct com ferramentas) |
| Filtros de eventos e gráficos | — | abas "Explorar eventos" e "Estatísticas" |
| Comparação de dois jogadores | — | aba "Comparar jogadores" e ferramenta do agente |

## Como funciona

1. **Dados:** `get_match_data(match_id)` baixa os eventos e as escalações pela biblioteca
   `statsbombpy`. As partidas ficam em cache: na memória e em disco (`data/cache/`).
2. **Fatos:** o código extrai gols, assistências, cartões, substituições, pênaltis e as
   estatísticas de times e jogadores. Toda contagem é feita em Python, não pelo LLM.
3. **Texto:** o LLM (OpenAI `gpt-4o-mini`, via LangChain) recebe só esses fatos e os transforma
   em resumo ou narração. O prompt proíbe inventar lances ou números.
4. **Agente:** um agente ReAct (`langchain.agents.create_agent`) responde perguntas sobre a
   partida usando seis ferramentas:
   - visão geral da partida;
   - estatísticas dos times;
   - ranking de jogadores por estatística, período e time;
   - busca de eventos com filtros;
   - perfil de um jogador;
   - comparação de dois jogadores.

## Estrutura

```
app/
  core/               lógica compartilhada pelas duas versões
    data.py             get_match_data e cache
    catalog.py          competições e partidas disponíveis
    events.py           eventos principais (gols, cartões, substituições, pênaltis)
    stats.py            estatísticas dos times
    players.py          perfil de jogador
    queries.py          ranking, busca de eventos e comparação (sem LLM)
    llm.py              modelo da OpenAI
    summary.py          resumo com LLM
    narration.py        narração com LLM, em três estilos
    agent_tools.py      ferramentas do agente
    agent.py            agente ReAct
    config.py           configuração lida do .env
  api/                versão FastAPI (main.py, schemas.py com os modelos Pydantic)
  streamlit_app/      versão Streamlit (main.py e um módulo por aba)
docs/
  exemplos.md         exemplos completos de entrada e saída
tests/                testes automatizados (pytest)
```

## Configuração

Requer **Python 3.10 ou superior**. O enunciado pede 3.8+, mas o LangChain 1.x, usado no
agente, só funciona a partir do 3.10. O projeto foi desenvolvido e testado com o 3.10.14.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Depois, preencha `OPENAI_API_KEY` no `.env`. Sem a chave, o perfil de jogador, os eventos,
os filtros e os gráficos funcionam normalmente; só o resumo, a narração e o agente ficam
indisponíveis.

Variáveis opcionais do `.env`:
- `OPENAI_MODEL`: modelo da OpenAI (padrão `gpt-4o-mini`).
- `MATCH_CACHE_DIR`: pasta do cache em disco (padrão `data/cache`). Deixe vazio para
  desligar o cache em disco.

## Como rodar

**API.** A documentação interativa fica em http://localhost:8000/docs:

```bash
uvicorn app.api.main:app --reload
```

**Interface.** Rode a partir da raiz do projeto; o app abre em http://localhost:8501:

```bash
streamlit run app/streamlit_app/main.py
```

**Testes.** Não precisam de internet nem da chave da OpenAI:

```bash
pytest
```

## Exemplos de entrada e saída

Os exemplos usam a partida **3788741**, Turquia 0 x 3 Itália, a abertura da Euro 2020. As saídas
completas, com as três narrações e as respostas do agente, estão em
[docs/exemplos.md](docs/exemplos.md).

Outras partidas para testar: **3795506** (final da Euro 2020, Itália 1 x 1 Inglaterra, com
prorrogação e pênaltis). A interface lista todas as competições disponíveis.

### Dados brutos

```python
from app.core.data import get_match_data

data = get_match_data(3788741)
list(data)            # ['match_id', 'events', 'lineups']
len(data["events"])   # 3803
```

### Resumo da partida

```bash
curl -X POST http://localhost:8000/match_summary \
  -H "Content-Type: application/json" -d '{"match_id": 3788741}'
```

```json
{
  "match_id": 3788741,
  "score": "Turkey 0 x 3 Italy",
  "summary": "A Itália venceu a Turquia por 3 a 0 em uma partida realizada no tempo regulamentar. O primeiro gol foi marcado por Merih Demiral, que fez um gol contra aos 52 minutos do segundo tempo. Ciro Immobile ampliou a vantagem aos 65 minutos, seguido por Lorenzo Insigne, que fez o terceiro gol aos 78 minutos, com assistência de Immobile. ...",
  "key_events": {
    "goals": [
      {"clock": "52'", "team": "Italy", "player": "Merih Demiral", "kind": "gol contra", "...": "..."},
      {"clock": "65'", "team": "Italy", "player": "Ciro Immobile", "kind": "jogada", "...": "..."},
      {"clock": "78'", "team": "Italy", "player": "Lorenzo Insigne", "assist": "Ciro Immobile", "...": "..."}
    ],
    "cards": ["..."], "substitutions": ["..."], "extra_time": false, "penalty_shootout": null
  }
}
```

### Perfil de jogador

```bash
curl -X POST http://localhost:8000/player_profile \
  -H "Content-Type: application/json" -d '{"match_id": 3788741, "player_name": "Insigne"}'
```

```json
{
  "match_id": 3788741, "player_id": 7037, "name": "Lorenzo Insigne", "team": "Italy",
  "positions": ["Left Wing"], "started": true, "minutes_played": 81,
  "passes": {"total": 64, "completed": 44, "accuracy": 68.8},
  "shots": {"total": 5, "on_target": 2, "goals": 1},
  "tackles": {"total": 1, "won": 1},
  "assists": 0, "key_passes": 3, "interceptions": 0,
  "dribbles": {"total": 4, "completed": 1},
  "fouls_committed": 0, "fouls_won": 1, "cards": [],
  "...": "..."
}
```

A busca por nome ignora maiúsculas e acentos e aceita trechos do nome. Um nome ambíguo,
como `"Federico"`, devolve o status 409 com os candidatos (Federico Chiesa e Federico
Bernardeschi). Também dá para buscar por `player_id`.

### Narração

```bash
curl -X POST http://localhost:8000/narration \
  -H "Content-Type: application/json" -d '{"match_id": 3788741, "style": "humoristico"}'
```

Trecho da narração:

> No segundo tempo, Merih Demiral, o zagueirão turco, decidiu dar uma ajudinha para o time da
> bota e mandou a bola para o fundo da própria rede aos 52 minutos.

Os estilos aceitos são `formal`, `humoristico` e `tecnico`. O técnico usa também as
estatísticas dos times, como finalizações, posse estimada e acerto de passes.

### Agente

Na aba "Perguntar ao agente", com a mesma partida:

| Pergunta | Ferramenta usada | Resposta |
|---|---|---|
| Quem deu mais passes na partida? | `rank_players_by_stat` | Giorgio Chiellini, com 84 passes. |
| Qual jogador teve mais finalizações no primeiro tempo? | `rank_players_by_stat` | Ciro Immobile, com 4 finalizações. |
| Compare Insigne e Immobile | `player_stats` (duas vezes) | Os dois perfis lado a lado e um resumo de quem levou vantagem. |

A interface mostra, abaixo de cada resposta, as ferramentas que o agente chamou e o que cada
uma devolveu.

### Interface

Na barra lateral, escolha a partida pela competição ou pelo ID. As abas:
- **Eventos-chave:** placar, linha do tempo e tabelas de gols, cartões, substituições e pênaltis.
- **Explorar eventos:**
  - filtros por tipo, time, jogador, período e minuto, com os atalhos "Só gols" e "Só cartões";
  - mapa do campo com a posição de cada evento;
  - gráficos de eventos por tipo e ao longo do jogo;
  - tabela dos eventos.
- **Estatísticas:** comparação dos times e ranking de jogadores por estatística, período e time.
- **Jogador:** o perfil de um jogador.
- **Comparar jogadores:** dois jogadores quaisquer da partida, em gráfico e tabela.
- **Resumo e narração:** textos gerados pelo LLM sob demanda.
- **Perguntar ao agente:** chat com o agente ReAct.

## Decisões e limitações

- **Disputa de pênaltis:** fica fora das estatísticas de jogo, como no futebol oficial. Ela
  aparece à parte, nos eventos-chave.
- **Minutos jogados e cartões:** vêm dos eventos (substituições, expulsões, fim de cada
  período), porque as escalações da StatsBomb não são confiáveis para isso.
- **Posse de bola:** é estimada pela proporção de passes de cada time, porque a StatsBomb não
  informa a posse.
- **Erros do LLM:** o LLM recebe só fatos verificados, e os prompts proíbem inventar números,
  assistências, contexto e intenções. Mesmo assim, as narrações às vezes interpretam além dos
  dados (por exemplo, "desempenho abaixo do esperado"). Os trechos assim estão anotados em
  [docs/exemplos.md](docs/exemplos.md), onde todos os números foram conferidos com os dados.
  As abas de eventos e de estatísticas mostram os fatos, para conferência.
- **Respostas do agente:** podem variar entre execuções. A regra do prompt é que todo número
  venha de uma ferramenta, e a interface mostra cada consulta feita, para conferência.

## Testes

Os testes cobrem a lógica com regras próprias:
- extração de eventos e contagem de estatísticas;
- perfil de jogador e busca por nome;
- ranking, busca de eventos e comparação;
- cache;
- validação e códigos de erro da API;
- a ligação do agente com as ferramentas, testada com um modelo falso;
- a renderização da interface, com `streamlit.testing`.

As chamadas à StatsBomb e à OpenAI são substituídas por dados fixos. A qualidade dos textos do
LLM foi conferida manualmente, com chamadas reais.
