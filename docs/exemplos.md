# Exemplos de entrada e saída

Saídas reais, geradas com a partida **3788741** (Turquia 0 x 3 Itália, abertura da Euro 2020)
e o modelo `gpt-4o-mini`. Os textos do LLM variam a cada chamada; os números e os eventos
vêm dos dados e não mudam.

Todos os números e nomes citados nos textos abaixo foram conferidos com os dados. Trechos em
que o LLM interpreta além dos dados estão anotados logo depois de cada texto.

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
  "summary": "A Itália venceu a Turquia por 3 a 0 em uma partida realizada no tempo regulamentar. O primeiro gol foi marcado por Merih Demiral, que fez um gol contra aos 52 minutos do segundo tempo. Ciro Immobile ampliou a vantagem aos 65 minutos, seguido por Lorenzo Insigne, que fez o terceiro gol aos 78 minutos, com assistência de Immobile. \n\nDurante a partida, a Turquia recebeu dois cartões amarelos, um para Caglar Söyüncü aos 87 minutos e outro para Halil Dervişoğlu aos 89 minutos. As equipes realizaram várias substituições ao longo do jogo, mas não houve cartões vermelhos ou disputa de pênaltis.",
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

> A partida entre Turquia e Itália, realizada no tempo regulamentar, terminou com uma vitória convincente da seleção italiana pelo placar de 3 a 0. O jogo teve um domínio claro da Itália, que se destacou em termos de posse de bola e finalizações.
>
> O primeiro gol da partida ocorreu aos 52 minutos do segundo tempo, quando Merih Demiral, da Turquia, marcou um gol contra, colocando a Itália em vantagem. A partir desse momento, a equipe italiana continuou a pressionar e ampliou a diferença aos 65 minutos com Ciro Immobile, que anotou o segundo gol sem assistência. A Itália não se contentou e, aos 78 minutos, Lorenzo Insigne marcou o terceiro gol, com assistência de Ciro Immobile.
>
> No que diz respeito às estatísticas, a Turquia teve um desempenho abaixo do esperado, com apenas 3 finalizações, nenhuma delas no alvo. A equipe turca tentou 390 passes, acertando 307, o que representa uma taxa de acerto de 78,7%. Em contraste, a Itália foi mais eficiente, com 24 finalizações, sendo 8 no alvo, e uma taxa de acerto de passes de 86,2%, ao completar 577 de 669 tentativas.
>
> O jogo também teve momentos de indisciplina, com a Turquia recebendo dois cartões amarelos, um para Caglar Söyüncü aos 87 minutos e outro para Halil Dervişoğlu aos 89 minutos. A Itália, por sua vez, não recebeu cartões durante a partida. As substituições realizadas por ambas as equipes ao longo do jogo foram táticas, visando melhorar o desempenho em campo. A vitória da Itália reflete seu controle e eficiência durante toda a partida.

*Interpretação do LLM, não dos dados: "desempenho abaixo do esperado" (os dados não trazem expectativa) e "visando melhorar o desempenho em campo" (nem a intenção das substituições).*

### Humorístico

> Eita, que jogo, meus amigos! A Itália foi para o campo e fez bonito, como um chef que sabe preparar um prato de massa ao ponto perfeito. O placar? Turkey 0 x 3 Italy! E vamos lá, porque essa história do “gol contra” já começou com uma bela trapalhada! No segundo tempo, Merih Demiral, o zagueirão turco, decidiu dar uma ajudinha para o time da bota e mandou a bola para o fundo da própria rede aos 52 minutos. O que é um gol contra para quem já comeu um quilo de macarrão, não é mesmo?
>
> Mas a Itália não se contentou com a ajudinha do adversário e, como quem diz “pode vir mais”, Ciro Immobile resolveu fazer seu nome aos 65 minutos, numa jogada que nem precisa de assistência, porque o cara é fera! E para fechar com chave de ouro, Lorenzo Insigne fez a festa da torcida italiana aos 78, com uma assistência de ninguém menos que Immobile, que já estava pensando em fazer uma dupla de comédia com o amigo.
>
> Agora, olhem só para a Turquia, que tentou, tentou, mas só conseguiu fazer 3 finalizações, todas erradas – é, nem a reza ajudou! Enquanto isso, a Itália bombardearam o gol turco com 24 finalizações, sendo 8 no alvo. É como tentar acertar um pênalti na baliza com uma venda nos olhos, mas o goleiro italiano estava mais seguro que cofre de banco. E no quesito passes, os turcos até tentaram se aproximar, mas a Itália ficou com a posse de bola como um amante que não quer soltar o braço da amada: 63,2% para os azuis e 36,8% para os vermelhos.
>
> Ah, e não podemos esquecer dos cartões! A Turquia levou dois amarelos, o que é sempre a cereja do bolo numa partida assim. Caglar Söyüncü e Halil Dervişoğlu fizeram a festa dos árbitros com cartões no finalzinho, enquanto os italianos, com a calma de quem sabe que está na roda da fortuna, não viram nenhum cartão. No fim, a Itália mostrou que é a verdadeira chefona na cozinha do futebol e deixou a Turquia sonhando com um tempero mais forte para a próxima vez!

### Técnico

> A partida entre Turquia e Itália terminou com uma vitória convincente da seleção italiana por 3 a 0. A Itália dominou o jogo em termos de posse de bola e finalizações, refletindo sua superioridade em campo. Com 63,2% de posse estimada, os italianos foram mais eficazes na construção de jogadas, registrando 24 finalizações, sendo 8 delas no alvo. Em contraste, a Turquia teve dificuldades ofensivas, com apenas 3 finalizações e nenhuma delas acertando o gol.
>
> O primeiro gol da partida ocorreu aos 52 minutos, quando Merih Demiral, da Turquia, marcou um gol contra, colocando a Itália em vantagem. A partir daí, a equipe italiana continuou a pressionar e ampliou a vantagem aos 65 minutos, com Ciro Immobile anotando o segundo gol, sem assistência. O terceiro gol veio aos 78 minutos, quando Lorenzo Insigne, após uma jogada, recebeu a assistência de Immobile e finalizou para o fundo da rede.
>
> Em termos de passes, a Itália também se destacou, completando 577 de 669 tentativas, resultando em um acerto de 86,2%. A Turquia, por sua vez, teve um desempenho razoável nos passes, com 307 de 390 tentativas certas, alcançando 78,7% de acerto. No entanto, a equipe turca não conseguiu converter esse controle de bola em oportunidades de gol efetivas.
>
> Defensivamente, a Turquia cometeu 14 faltas e recebeu 2 cartões amarelos, um para Caglar Söyüncü aos 87 minutos e outro para Halil Dervişoğlu aos 89 minutos. A Itália, por outro lado, não recebeu cartões durante a partida, o que demonstra uma abordagem mais disciplinada. As substituições realizadas por ambas as equipes, todas táticas, ocorreram ao longo do segundo tempo, mas não alteraram o curso do jogo, que foi amplamente dominado pela seleção italiana.

*Interpretação do LLM, não dos dados: "mais eficazes na construção de jogadas" e "não alteraram o curso do jogo" (os dados não mostram causa e efeito).*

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
*(ferramentas: `player_stats`, `player_stats`)*

> Aqui está a comparação entre Lorenzo Insigne e Ciro Immobile na partida:
>
> ### Lorenzo Insigne
> - **Posição:** Ponta Esquerda
> - **Minutos Jogados:** 81
> - **Passes:** 64
> - **Passes Certos:** 44
> - **Precisão de Passe:** 68.8%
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
> - **Precisão de Passe:** 81.8%
> - **Finalizações:** 6
> - **Finalizações no Alvo:** 2
> - **Gols:** 1
> - **Assistências:** 1
> - **Passes Decisivos:** 2
> - **Desarmes:** 0
> - **Desarmes Ganhos:** 0
> - **Dribles:** 1
> - **Dribles Certos:** 1
> - **Faltas Cometidas:** 0
> - **Faltas Sofridas:** 1
>
> ### Resumo
> - **Finalizações:** Immobile (6) teve mais que Insigne (5).
> - **Gols:** Ambos marcaram 1 gol.
> - **Assistências:** Immobile (1) teve uma assistência, enquanto Insigne não teve.
> - **Passes:** Insigne (64) deu significativamente mais passes que Immobile (22), mas Immobile teve uma precisão de passe maior (81.8% contra 68.8%).
>
> Se precisar de mais informações, é só avisar!
