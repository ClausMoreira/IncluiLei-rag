from pathlib import Path
from typing import Literal, Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]
PASTA_DADOS = RAIZ / "dados"


class Config(BaseSettings):
    """Reúne em um só lugar tudo o que pode mudar sem alterar o código."""

    model_config = SettingsConfigDict(
        env_prefix="INCLUILEI_",
        env_file=RAIZ / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
    )

    # O padrão é o modelo local: se ninguém configurar nada, nenhuma pergunta sai do computador.
    provedor: Literal["ollama", "gemini"] = "ollama"

    # SecretStr esconde o valor em mensagens de erro e em prints.
    chave_gemini: SecretStr | None = None

    @model_validator(mode="after")
    def exigir_chave_do_gemini(self) -> Self:
        if self.provedor == "gemini" and self.chave_gemini is None:
            raise ValueError("Para usar o Gemini, preencha INCLUILEI_CHAVE_GEMINI no arquivo .env.")
        return self
