# Dados

## Lista de normas

O arquivo [normas.toml](normas.toml) diz quais normas federais entram na base, com o link oficial de cada uma. São 27, divididas em oito assuntos.

- Das normas muito longas, como a Constituição e o Regulamento da Previdência, entram só os artigos que tratam do tema.
- Leis que só alteram outras ficam de fora, porque a mudança já aparece na norma alterada.

## De onde vem o texto

| Fonte | Normas | Como chega |
| --- | --- | --- |
| [Portal de normas do Congresso](https://normas.leg.br), por artigo | 4 | Automático, com o histórico de cada artigo |
| Portal de normas do Congresso, texto compilado | 10 | Automático, já sem o texto revogado |
| Portal de normas do Congresso, texto original | 6 | Automático. São normas que nunca foram alteradas |
| Página do Planalto | 7 | Salva pelo navegador |

Preferimos o portal do Congresso, que oferece os dados para programas. Só que ele não avisa quando um texto está atrasado. Por isso comparamos cada norma com a página do Planalto e anotamos a data em `conferida_em`. Sete estavam atrasadas: cinco decretos, a Lei 7.853/1989 e a Lei Brasileira de Inclusão. Essas vêm do Planalto, que tem o texto atual, mas não aceita acesso por programas.

### Como salvar as sete páginas

1. Rode `uv run python -m incluilei.coletor`. No fim, ele mostra os links que faltam.
2. Abra cada link no navegador e aperte `Ctrl+S`.
3. Em "Tipo", escolha **Página da Web, somente HTML**.
4. Salve em `dados/originais/`, com o nome que o navegador sugerir.
5. Rode o comando de novo. Ele reconhece cada página pelo título e arruma o nome.

## Registro da coleta

O arquivo `coleta.json` guarda, para cada norma, a origem, o endereço, a data em que obtivemos o texto e uma impressão digital (`sha256`). A cada coleta, o programa compara as impressões e diz se o texto é novo, igual ou se mudou.

## O que pode enganar

Conferimos as páginas em 16/12/2026 e encontramos três situações em que copiar o texto não basta:

1. **Texto revogado na mesma página.** O Planalto mantém o texto antigo, riscado. Ele ocupa 56% da página da lei da meia-entrada e 49% da página da lei do IPI. Sem separar o que está riscado, o assistente poderia responder com uma regra que não existe mais.
2. **Decisão do STF que não muda o texto.** Na Lei Complementar 214/2025, a página ainda traz a exigência de grau que o STF afastou, só com a indicação "Vide ADI". O mesmo acontece com as provas físicas em concursos, no Decreto 9.508/2018.
3. **Prazo de validade.** A isenção de IPI da Lei 8.989/1995 produz efeitos até 31/12/2026.

## O que não vai para o GitHub

O índice de busca (`dados/indice/`) e os textos baixados ou salvos (`dados/originais/`) ficam de fora, porque podem ser refeitos.
