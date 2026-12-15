# Exemplos de entrada e saída

Saídas reais, geradas com a partida **3788741** (Turquia 0 x 3 Itália, abertura da Euro 2020)
e o modelo `gpt-4o-mini`. Os textos do LLM variam a cada chamada; os números e os eventos
vêm dos dados e não mudam.

O README traz versões curtas destes exemplos.

## Dados brutos: `get_match_data`

```python
from app.core.data import get_match_data

data = get_match_data(3788741)

list(data)                              # ['match_id', 'events', 'lineups']
len(data["events"])                     # 3803
[t["team_name"] for t in data["lineups"]]  # ['Italy', 'Turkey']
```

Cada evento é um dicionário da StatsBomb com dezenas de campos. Trecho de `data["events"][4]`,
o primeiro passe da partida:

```json
{
  "type": {
    "id": 30,
    "name": "Pass"
  },
  "period": 1,
  "minute": 0,
  "second": 0,
  "team": {
    "id": 909,
    "name": "Turkey"
  },
  "player": {
    "id": 11086,
    "name": "Burak Yılmaz"
  },
  "location": [
    60.0,
    40.0
  ],
  "pass": {
    "recipient": {
      "id": 8963,
      "name": "Caglar Söyüncü"
    },
    "length": 29.693266,
    "end_location": [
      32.5,
      28.8
    ]
  }
}
```

## `POST /match_summary`

Entrada:

```json
{
  "match_id": 3788741
}
```

Saída (status 200; `substitutions` encurtado):

```json
{
  "match_id": 3788741,
  "score": "Turkey 0 x 3 Italy",
  "summary": "A Itália venceu a Turquia por 3 a 0 em uma partida convincente. O primeiro gol veio aos 52 minutos, com um gol contra de Merih Demiral. Ciro Immobile ampliou a vantagem aos 65 minutos, e Lorenzo Insigne fechou o placar aos 78 minutos, com assistência de Immobile.\n\nA Turquia recebeu dois cartões amarelos, um para Caglar Söyüncü aos 87 minutos e outro para Halil Dervişoğlu aos 89 minutos. A partida teve várias substituições, mas a Itália se destacou com uma atuação sólida, garantindo a vitória no tempo regulamentar.",
  "key_events": {
    "teams": [
      {
        "id": 909,
        "name": "Turkey",
        "goals": 0
      },
      {
        "id": 914,
        "name": "Italy",
        "goals": 3
      }
    ],
    "goals": [
      {
        "period": 2,
        "minute": 52,
        "clock": "52'",
        "team": "Italy",
        "player": "Merih Demiral",
        "assist": null,
        "kind": "gol contra",
        "body_part": null
      },
      {
        "period": 2,
        "minute": 65,
        "clock": "65'",
        "team": "Italy",
        "player": "Ciro Immobile",
        "assist": null,
        "kind": "jogada",
        "body_part": "Right Foot"
      },
      {
        "period": 2,
        "minute": 78,
        "clock": "78'",
        "team": "Italy",
        "player": "Lorenzo Insigne",
        "assist": "Ciro Immobile",
        "kind": "jogada",
        "body_part": "Right Foot"
      }
    ],
    "cards": [
      {
        "period": 2,
        "minute": 87,
        "clock": "87'",
        "team": "Turkey",
        "player": "Caglar Söyüncü",
        "card": "amarelo"
      },
      {
        "period": 2,
        "minute": 89,
        "clock": "89'",
        "team": "Turkey",
        "player": "Halil Dervişoğlu",
        "card": "amarelo"
      }
    ],
    "substitutions": [
      {
        "period": 2,
        "minute": 45,
        "clock": "45'",
        "team": "Turkey",
        "player_out": "Yusuf Yazıcı",
        "player_in": "Cengiz Ünder",
        "reason": "tática"
      },
      "..."
    ],
    "extra_time": false,
    "penalty_shootout": null
  }
}
```

## `POST /player_profile`

Entrada (também aceita `player_id` no lugar de `player_name`):

```json
{
  "match_id": 3788741,
  "player_name": "Insigne"
}
```

Saída (status 200):

```json
{
  "match_id": 3788741,
  "player_id": 7037,
  "name": "Lorenzo Insigne",
  "full_name": "Lorenzo Insigne",
  "team": "Italy",
  "jersey_number": 10,
  "positions": [
    "Left Wing"
  ],
  "started": true,
  "minutes_played": 81,
  "passes": {
    "total": 64,
    "completed": 44,
    "accuracy": 68.8
  },
  "shots": {
    "total": 5,
    "on_target": 2,
    "goals": 1
  },
  "tackles": {
    "total": 1,
    "won": 1
  },
  "assists": 0,
  "key_passes": 3,
  "interceptions": 0,
  "dribbles": {
    "total": 4,
    "completed": 1
  },
  "fouls_committed": 0,
  "fouls_won": 1,
  "cards": []
}
```

## `POST /narration`

Entrada (`style`: `formal`, `humoristico` ou `tecnico`):

```json
{
  "match_id": 3788741,
  "style": "humoristico"
}
```

O campo `narration` da saída, em cada estilo:

### Formal

> A partida entre Turquia e Itália, realizada em um ambiente de expectativa, culminou em uma vitória convincente para a equipe italiana, que venceu por 3 a 0 no tempo regulamentar. O jogo foi marcado por um domínio claro da Itália, que apresentou um desempenho superior em termos de posse de bola e finalizações.
>
> O primeiro gol da partida ocorreu aos 52 minutos, quando Merih Demiral, jogador da Turquia, acabou marcando um gol contra, colocando a Itália em vantagem. A partir desse momento, a equipe italiana consolidou seu controle sobre o jogo. Aos 65 minutos, Ciro Immobile ampliou a vantagem, anotando o segundo gol para a Itália. A assistência foi crucial, pois Immobile conseguiu finalizar com precisão, demonstrando a força do ataque italiano.
>
> O terceiro gol veio aos 78 minutos, novamente com a participação de Ciro Immobile, que forneceu a assistência para Lorenzo Insigne, que não hesitou em marcar e selar o placar em 3 a 0. A Turquia, apesar de suas tentativas, não conseguiu finalizar com eficácia, registrando apenas três finalizações, todas sem direção ao gol.
>
> No que diz respeito aos cartões, a Turquia recebeu dois cartões amarelos nos minutos finais da partida, com Caglar Söyüncü e Halil Dervişoğlu sendo advertidos. A Itália, por sua vez, não recebeu nenhum cartão, evidenciando a disciplina da equipe durante o confronto. Com um total de 24 finalizações e 669 passes, a Itália demonstrou um controle notável do jogo, enquanto a Turquia, com apenas 390 passes e 36,8% de posse de bola, lutou para se impor em campo.

*Erro do LLM neste exemplo: diz que o gol de Immobile aos 65' teve assistência, mas os dados não trazem assistência nesse gol.*

### Humorístico

> E a partida começou com a Turquia tentando mostrar serviço, mas a Itália, ah, essa estava no modo "chegar de mansinho, mas com garra". No final, não teve jeito: com um placar de 3 a 0, parecia mais um passeio de domingo na praça do que um jogo de futebol!
>
> O primeiro gol veio com uma ajuda inusitada: Merih Demiral, o "pianista" da defesa turca, decidiu dar uma de maestro e fez um gol contra aos 52 minutos. Se tivesse um prêmio para "gol mais altruísta", ele ganharia fácil! E não parou por aí. Ciro Immobile, que nem precisa de microfone, fez questão de aparecer no show e, aos 65 minutos, mandou um para as redes. Para a alegria da torcida italiana, ele deixou claro que não estava de brincadeira.
>
> E para fechar com chave de ouro, Lorenzo Insigne, o "pequeno grande" da Itália, aos 78 minutos, fez um gol com assistência de Immobile. O que foi isso? Um verdadeiro "toma lá, dá cá" de quem estava se divertindo em campo! Já a Turquia, coitada, só conseguiu fazer duas faltas em cima do orgulho e levou dois cartões amarelos, como quem tenta arrumar a casa depois da festa. No final, a posse de bola foi quase um "te peguei, te perdi" – 36% para a Turquia e 63% para a Itália. 
>
> E assim, meus amigos, a Azzurra saiu com a vitória sem nem suar a camisa, enquanto a Turquia saiu com a sensação de que o jogo foi uma verdadeira "goleada" de humor. E quem sabe no próximo jogo eles não tragam um pouco mais de emoção e menos cartões?

### Técnico

> A partida entre Turquia e Itália terminou com uma vitória convincente da seleção italiana por 3 a 0, evidenciando a superioridade técnica e tática do time europeu. A Itália dominou a posse de bola, com 63,2% contra apenas 36,8% da Turquia, o que reflete um controle efetivo do jogo. Além disso, os italianos foram muito mais eficientes em suas finalizações, com 24 tentativas, sendo 8 delas no alvo, enquanto a Turquia não conseguiu acertar nenhuma das suas 3 finalizações.
>
> O primeiro gol da partida veio aos 52 minutos, quando Merih Demiral, da Turquia, marcou um gol contra, colocando a Itália em vantagem. Esse momento foi crucial, pois desestabilizou a equipe turca, que já enfrentava dificuldades em criar jogadas ofensivas. A partir desse ponto, a Itália se aproveitou do nervosismo do adversário e ampliou a vantagem com um gol de Ciro Immobile aos 65 minutos, que foi resultado de uma jogada bem construída. O terceiro gol, marcado por Lorenzo Insigne aos 78 minutos, teve a assistência de Immobile, mostrando a boa conexão entre os atacantes italianos.
>
> As substituições realizadas por ambas as equipes no segundo tempo foram táticas e visavam ajustar o desempenho em campo. A Turquia fez quatro mudanças, mas não conseguiu alterar o rumo da partida, continuando a sofrer com a pressão italiana. Já a Itália, ao fazer suas substituições, manteve o controle do jogo e conseguiu preservar a vantagem, sem sofrer riscos. A equipe turca, por sua vez, acumulou 14 faltas e recebeu dois cartões amarelos nos minutos finais, evidenciando a frustração e a falta de controle emocional diante da pressão adversária.
>
> Em termos de passes, a Itália também se destacou, completando 669 passes com um acerto de 86,2%, enquanto a Turquia teve 390 passes e 78,7% de acerto. Essa diferença na precisão dos passes contribuiu para a fluidez do jogo italiano e a dificuldade da Turquia em se organizar defensivamente. O resultado final reflete não apenas a eficiência ofensiva da Itália, mas também a fragilidade da Turquia em lidar com a pressão e a intensidade do jogo.

*Erro do LLM neste exemplo: chama o gol de Immobile de "jogada bem construída", embora o prompt proíba descrever jogadas que não estão nos dados.*

## Erros da API

Nome que corresponde a mais de um jogador (status 409):

```json
{
  "match_id": 3788741,
  "player_name": "Federico"
}
```
```json
{
  "detail": "'Federico' corresponde a mais de um jogador: Federico Chiesa, Federico Bernardeschi",
  "candidates": [
    "Federico Chiesa",
    "Federico Bernardeschi"
  ]
}
```

Partida inexistente (status 404):

```json
{
  "detail": "Partida 999999999 não encontrada nos dados abertos da StatsBomb"
}
```

Entrada inválida, sem jogador (status 422, validação do Pydantic):

```json
{
  "detail": [
    {
      "type": "value_error",
      "loc": [
        "body"
      ],
      "msg": "Value error, Informe exatamente um entre player_id e player_name",
      "input": {
        "match_id": 3788741
      },
      "ctx": {
        "error": {}
      }
    }
  ]
}
```

Outros códigos: 404 também para jogador inexistente, 503 (`OPENAI_API_KEY` não
configurada), 502 (falha na StatsBomb ou na OpenAI, inclusive chave recusada),
429 (limite de uso da OpenAI) e 504 (OpenAI demorou demais).

## Agente ReAct (aba "Perguntar ao agente" do Streamlit)

Perguntas feitas em sequência, na mesma conversa. Entre parênteses, as ferramentas que
o agente chamou antes de responder.

**Pergunta:** Quem deu mais passes na partida?  
*(ferramentas: `rank_players_by_stat`)*

> O jogador que deu mais passes na partida foi Giorgio Chiellini, com 84 passes.

**Pergunta:** Qual jogador teve mais finalizações no primeiro tempo?  
*(ferramentas: `rank_players_by_stat`)*

> O jogador que teve mais finalizações no primeiro tempo foi Ciro Immobile, com 4 finalizações.

**Pergunta:** Compare Insigne e Immobile  
*(ferramentas: `compare_two_players`)*

> Aqui está a comparação entre Lorenzo Insigne e Ciro Immobile:
>
> ### Lorenzo Insigne
> - **Posição:** Ponta Esquerda
> - **Minutos Jogados:** 81
> - **Passes:** 64
> - **Passes Certos:** 44
> - **Precisão de Passes:** 68.8%
> - **Finalizações:** 5
> - **Finalizações no Alvo:** 2
> - **Gols:** 1
> - **Assistências:** 0
> - **Passes Decisivos:** 3
> - **Desarmes:** 1
> - **Desarmes Ganhos:** 1
> - **Dribles:** 4
> - **Dribles Certos:** 1
> - **Faltas Cometidas:** 0
> - **Faltas Sofridas:** 1
>
> ### Ciro Immobile
> - **Posição:** Centroavante
> - **Minutos Jogados:** 81
> - **Passes:** 22
> - **Passes Certos:** 18
> - **Precisão de Passes:** 81.8%
> - **Finalizações:** 6
> - **Finalizações no Alvo:** 2
> - **Gols:** 1
> - **Assistências:** 1
> - **Passes Decisivos:** 2
> - **Desarmes:** 0
> - **Desarmes Ganhos:** 0
> - **Intercepções:** 1
> - **Dribles:** 1
> - **Dribles Certos:** 1
> - **Faltas Cometidas:** 0
> - **Faltas Sofridas:** 1
>
> ### Vantagens
> - **Passes:** Insigne
> - **Passes Certos:** Insigne
> - **Precisão de Passes:** Immobile
> - **Finalizações:** Immobile
> - **Gols:** Empate
> - **Assistências:** Immobile
> - **Passes Decisivos:** Insigne
> - **Desarmes:** Insigne
> - **Desarmes Ganhos:** Insigne
> - **Intercepções:** Immobile
> - **Dribles:** Insigne
>
> Ambos os jogadores tiveram um desempenho sólido, com Insigne se destacando em passes e desarmes, enquanto Immobile teve mais finalizações e uma assistência.
