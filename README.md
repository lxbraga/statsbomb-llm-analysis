# StatsBomb LLM Analysis

Aplicação de análise de partidas de futebol com dados abertos da StatsBomb e modelos de linguagem (LLM).

> Projeto em construção. Este README será completado ao longo do desenvolvimento.

## Estrutura

```
app/
  core/           # lógica compartilhada: dados, eventos, perfis, LLM
  api/            # versão FastAPI
  streamlit_app/  # versão Streamlit + agente LangChain
docs/             # documentação e exemplos
tests/            # testes automatizados
```

## Configuração rápida

Requer Python 3.8 ou superior.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Como rodar

API (FastAPI), com a documentação interativa em http://localhost:8000/docs:

```bash
uvicorn app.api.main:app --reload
```

Interface (Streamlit), a partir da raiz do projeto:

```bash
streamlit run app/streamlit_app/main.py
```
