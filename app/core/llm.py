"""Criação do modelo de linguagem (OpenAI via LangChain)."""

from typing import Optional

from langchain_openai import ChatOpenAI

from app.core.config import Settings, get_settings


class LLMNotConfiguredError(Exception):
    """A chave da OpenAI não foi configurada no .env."""


def get_llm(temperature: float = 0.3, settings: Optional[Settings] = None) -> ChatOpenAI:
    """Devolve o modelo de chat configurado no .env.

    Levanta LLMNotConfiguredError se OPENAI_API_KEY estiver vazia, para
    que a API e o Streamlit mostrem uma mensagem clara em vez de um erro
    de autenticação da OpenAI.
    """
    settings = settings or get_settings()
    if not settings.openai_api_key:
        raise LLMNotConfiguredError(
            "OPENAI_API_KEY não configurada. Copie .env.example para .env e preencha a chave."
        )
    return ChatOpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
        temperature=temperature,
    )
