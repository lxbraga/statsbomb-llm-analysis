"""Mensagens para a tela quando a chamada à OpenAI falha."""

import openai


def openai_error_message(error: openai.APIError) -> str:
    if isinstance(error, openai.AuthenticationError):
        return "A OpenAI recusou a chave configurada no .env (OPENAI_API_KEY)."
    if isinstance(error, openai.RateLimitError):
        return "Limite de uso da OpenAI atingido. Espere um pouco e tente de novo."
    return "Falha ao falar com a OpenAI. Tente de novo em instantes."


MISSING_KEY = "Para usar o LLM, preencha OPENAI_API_KEY no arquivo .env e reinicie o app."
