# Dados

## Lista de normas

O arquivo [normas.toml](normas.toml) diz quais normas federais entram na base, com o link oficial de cada uma. São 27, divididas em oito assuntos.

- Das normas muito longas, como a Constituição e o Regulamento da Previdência, entram só os artigos que tratam do tema.
- Leis que só alteram outras ficam de fora, porque a mudança já aparece na norma alterada.

## De onde vem o texto

| Fonte | Normas | Como chega |
| --- | --- | --- |
| [Portal de normas do Congresso](https://normas.leg.br), por artigo | 4 | Automático, com o histórico de cada artigo |
| Portal de normas do Congresso, texto compilado | 12 | Automático, já sem o texto revogado |
| Portal de normas do Congresso, texto original | 6 | Automático. Conferimos em 16/12/2026 que elas nunca foram alteradas |
| Página do Planalto | 5 | Salva pelo navegador |

Os cinco decretos da última linha já foram alterados, e o Congresso só tem a versão original deles. O Planalto tem o texto atual, mas não aceita acesso por programas.

### Como salvar os cinco decretos

1. Rode `uv run python -m incluilei.normas`. No fim, ele mostra os links e os nomes dos arquivos.
2. Abra cada link no navegador e aperte `Ctrl+S`.
3. Em "Tipo", escolha **Página da Web, somente HTML**.
4. Salve em `dados/originais/` com o nome indicado.
5. Rode o comando de novo. Ele confere se cada arquivo é mesmo do decreto certo.

## O que pode enganar

Conferimos as páginas em 16/12/2026 e encontramos três situações em que copiar o texto não basta:

1. **Texto revogado na mesma página.** O Planalto mantém o texto antigo, riscado. Ele ocupa 56% da página da lei da meia-entrada e 49% da página da lei do IPI. Sem separar o que está riscado, o assistente poderia responder com uma regra que não existe mais.
2. **Decisão do STF que não muda o texto.** Na Lei Complementar 214/2025, a página ainda traz a exigência de grau que o STF afastou, só com a indicação "Vide ADI". O mesmo acontece com as provas físicas em concursos, no Decreto 9.508/2018.
3. **Prazo de validade.** A isenção de IPI da Lei 8.989/1995 produz efeitos até 31/12/2026.

## O que não vai para o GitHub

O índice de busca (`dados/indice/`) e os textos baixados ou salvos (`dados/originais/`) ficam de fora, porque podem ser refeitos.
