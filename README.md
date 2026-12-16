# IncluiLei

Assistente que explica direitos da pessoa com deficiência e da pessoa com autismo em linguagem simples, citando a lei, o artigo e a data da última conferência.

> **Em construção.** Hoje o repositório tem a base do projeto. O assistente ainda não responde perguntas.

## O problema

As regras sobre BPC, passe livre, isenção de impostos e cotas estão espalhadas em várias normas federais, e elas mudam. Um assistente que consulta só o texto original de uma lei pode responder com uma regra que já foi alterada ou derrubada.

O IncluiLei usa RAG (geração aumentada por recuperação): primeiro busca os trechos nas normas, depois responde somente com base neles. Se não encontrar a resposta, diz que não encontrou.

## Como vai funcionar

1. Coletamos as normas nos portais oficiais.
2. Organizamos cada uma em OKF (Open Knowledge Format), com fonte, situação e data de conferência.
3. Indexamos os trechos por significado e por palavras.
4. Buscamos, reordenamos e entregamos os melhores trechos ao modelo de linguagem.
5. Mostramos a resposta com a citação e o link oficial.

## Andamento

- [x] Base do projeto
- [ ] Diagnóstico do computador
- [ ] Lista e coleta das normas
- [ ] Base em OKF
- [ ] Busca e perguntas de teste
- [ ] Respostas com citação
- [ ] Avaliação
- [ ] Página web acessível

## Como rodar

É preciso ter o [uv](https://docs.astral.sh/uv/) instalado. Ele baixa a versão certa do Python e das bibliotecas.

```bash
uv sync
uv run pytest
```

Para medir se o modelo local roda bem no seu computador, instale o [Ollama](https://ollama.com), baixe o modelo e rode o diagnóstico:

```bash
ollama pull qwen3.5:4b
uv run python -m incluilei.diagnostico
```

## Estrutura

| Pasta | Conteúdo |
| --- | --- |
| `src/incluilei/` | Código do assistente |
| `tests/` | Testes automáticos |
| `dados/` | Normas e base de conhecimento |
| `docs/` | Registro das decisões do projeto |

## Limites

O IncluiLei informa o que as normas dizem. Ele não dá diagnóstico, não analisa documentos e não decide quem tem direito a um benefício.

## Uso de IA no desenvolvimento

Desenvolvemos este projeto com apoio de IA na pesquisa e na escrita do código. Cada etapa é executada, testada e validada antes de entrar no repositório, e as escolhas estão em [docs/decisoes.md](docs/decisoes.md).
