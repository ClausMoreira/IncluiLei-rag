# IncluiLei

Assistente que explica direitos da pessoa com deficiência e da pessoa com autismo em linguagem simples, citando a lei, o artigo e a data da última conferência.

> **Em construção.** O assistente ainda não responde perguntas. Veja o [andamento](#andamento).

## O problema

As regras sobre BPC, passe livre, isenção de impostos e cotas estão espalhadas em várias normas federais, e elas mudam. Um assistente que consulta só o texto original de uma lei pode responder com uma regra que já foi alterada ou derrubada.

O IncluiLei usa RAG (geração aumentada por recuperação): primeiro busca os trechos nas normas, depois responde somente com base neles. Se não encontrar a resposta, diz que não encontrou.

## Como vai funcionar

1. Coletamos as normas no portal do Congresso Nacional e no Planalto.
2. Organizamos cada uma em OKF (Open Knowledge Format), com fonte, situação e data de conferência.
3. Indexamos os trechos por significado e por palavras.
4. Buscamos, reordenamos e entregamos os melhores trechos ao modelo de linguagem.
5. Mostramos a resposta com a citação e o link oficial.

## Andamento

- [x] Base do projeto
- [x] Diagnóstico do computador
- [x] Lista das normas
- [x] Coleta das normas
- [x] Normas em OKF
- [x] Fichas por assunto em OKF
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

Para baixar o texto oficial das normas:

```bash
uv run python -m incluilei.coletor
```

Catorze normas precisam ser salvas pelo navegador. O comando mostra quais são, e o passo a passo está em [dados/README.md](dados/README.md). Rodar de novo mostra o que mudou desde a última coleta.

Para transformar os textos na base em OKF:

```bash
uv run python -m incluilei.conversor
```

O resultado fica em [dados/okf/](dados/okf/index.md), com um arquivo por norma.

Para montar as fichas por assunto e conferir cada regra com o texto da lei:

```bash
uv run python -m incluilei.fichas
```

## Resultados até aqui

Todo o projeto roda em um notebook comum, com Windows 11, 16 GB de memória e sem placa de vídeo dedicada. Medimos quanto o modelo local (Qwen3.5 4B) levaria para responder uma pergunta típica do RAG:

| | Processador | Placa de vídeo integrada |
| --- | --- | --- |
| Leitura do contexto | 21,6 tokens/s | 132,3 tokens/s |
| Escrita da resposta | 6,0 tokens/s | 10,5 tokens/s |
| **Tempo estimado por resposta** | **158,4 s** | **42,8 s** |
| Memória livre durante o uso | 3,5 GB | 1,0 GB |

A leitura do contexto tomava 73% do tempo. O Ollama deixa a placa integrada desligada por padrão, e ativá-la com `OLLAMA_IGPU_ENABLE=1` deixou a resposta 3,7 vezes mais rápida. O custo foi ter menos memória livre. Os relatórios completos são o do [processador](docs/diagnostico-cpu.md) e o da [placa integrada](docs/diagnostico-gpu.md).

## Estrutura

| Pasta | Conteúdo |
| --- | --- |
| `src/incluilei/` | Código do assistente |
| `tests/` | Testes automáticos |
| `dados/` | Normas e base de conhecimento |
| `docs/` | [Decisões](docs/decisoes.md), [aprendizados](docs/aprendizados.md) e medições |

## Limites

O IncluiLei informa o que as normas dizem. Ele não dá diagnóstico, não analisa documentos e não decide quem tem direito a um benefício.

## Uso de IA no desenvolvimento

Desenvolvemos este projeto com apoio de IA na pesquisa e na escrita do código. Cada etapa é executada, testada e validada antes de entrar no repositório, e as escolhas estão em [docs/decisoes.md](docs/decisoes.md).
