"""Testes da configuração. Não leem o .env real, para dar o mesmo resultado em qualquer máquina."""

import pytest
from pydantic import ValidationError

from incluilei.config import PASTA_DADOS, Config


@pytest.fixture(autouse=True)
def ambiente_limpo(monkeypatch):
    monkeypatch.delenv("INCLUILEI_PROVEDOR", raising=False)
    monkeypatch.delenv("INCLUILEI_CHAVE_GEMINI", raising=False)


def test_padrao_usa_o_modelo_local():
    assert Config(_env_file=None).provedor == "ollama"


def test_gemini_sem_chave_da_erro_claro():
    with pytest.raises(ValidationError, match="INCLUILEI_CHAVE_GEMINI"):
        Config(_env_file=None, provedor="gemini")


def test_chave_nao_aparece_ao_imprimir():
    config = Config(_env_file=None, provedor="gemini", chave_gemini="chave-de-mentira")
    assert "chave-de-mentira" not in f"{config!r} {config}"
    assert config.chave_gemini.get_secret_value() == "chave-de-mentira"


def test_le_o_arquivo_env(tmp_path):
    arquivo = tmp_path / ".env"
    arquivo.write_text("INCLUILEI_PROVEDOR=gemini\nINCLUILEI_CHAVE_GEMINI=abc\n", encoding="utf-8")
    assert Config(_env_file=arquivo).provedor == "gemini"


def test_pasta_de_dados_existe():
    assert PASTA_DADOS.is_dir()
