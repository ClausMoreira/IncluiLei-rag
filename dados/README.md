# Dados

## Lista de normas

O arquivo [normas.toml](normas.toml) diz quais normas federais entram na base, com o link oficial de cada uma. São 34, divididas em oito assuntos.

- Das normas muito longas, como a Constituição e o Regulamento da Previdência, entram só os artigos que tratam do tema.
- Leis que só alteram outras ficam de fora, porque a mudança já aparece na norma alterada.

## De onde vem o texto

| Fonte | Normas | Como chega |
| --- | --- | --- |
| [Portal de normas do Congresso](https://normas.leg.br), por artigo | 4 | Automático, com o histórico de cada artigo |
| Portal de normas do Congresso, texto compilado | 10 | Automático, já sem o texto revogado |
| Portal de normas do Congresso, texto original | 6 | Automático. São normas que nunca foram alteradas |
| Página do Planalto | 14 | Salva pelo navegador |

Preferimos o portal do Congresso, que oferece os dados para programas. Só que ele não avisa quando um texto está atrasado. Por isso comparamos cada norma com a página do Planalto e anotamos a data em `conferida_em`. Sete estavam atrasadas: cinco decretos, a Lei 7.853/1989 e a Lei Brasileira de Inclusão. Essas vêm do Planalto, que tem o texto atual, mas não aceita acesso por programas. As sete normas que entraram nas revisões das fichas também vêm de lá.

### Como salvar as páginas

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

Desde 18/12/2026, registramos também outros três tipos de aviso em `alertas`:

- **Definição antiga.** Os Decretos 3.298/1999 e 5.296/2004 ainda definem deficiência auditiva só como perda nos dois ouvidos. A Lei 14.768/2023 inclui a perda total em um ouvido.
- **Entendimento do TST.** O § 1º do art. 93 da Lei 8.213/1991 exige contratar um substituto, mas o tribunal tem aceitado a dispensa quando a cota continua cumprida.
- **Instrução do governo.** O INSS pode refazer a conta da renda do BPC sem o Bolsa Família, e isso não aparece no decreto.

Um alerta pode valer só para um parágrafo (`paragrafo`) ou só para uma parte da norma (`parte`), como o anexo de um decreto.

## A base em OKF

A pasta `okf/` guarda as normas em Markdown, no formato aberto [OKF](https://github.com/open-knowledge-format/open-knowledge-format) 0.3. Cada arquivo tem um cabeçalho com a fonte, a situação e a data em que precisa ser conferido de novo. O texto é o oficial, sem resumo.

O conversor faz o seguinte:

- **Tira o que está riscado.** De um artigo revogado, fica só o número e a nota, como "Art. 37. (Revogado pelo Decreto nº 9.508, de 2018)".
- **Separa por artigo.** Artigos de outras leis, que aparecem entre aspas, ficam dentro do artigo que os cita.
- **Mantém as tabelas.** Cada número continua ligado à sua linha e à sua coluna.
- **Mostra as decisões do STF** logo abaixo do artigo afetado.
- **Recusa norma incompleta.** Se faltar um número na sequência de artigos, a conversão falha.

Pequenos ajustes de escrita, como trocar "1o" por "1º" ou uma linha pontilhada por "(...)", não mudam palavras. Erros de digitação da fonte só são corrigidos quando estão registrados em `normas.toml`, com motivo e fonte, e a correção aparece no cabeçalho do arquivo.

### Revisão

Toda norma começa como `draft`. Depois de comparar o arquivo inteiro com a página oficial, registramos a revisão:

```bash
uv run python -m incluilei.conversor --revisei lei-8899-1994
```

A norma passa a `stable`. Se o texto mudar em uma coleta futura, ela volta a `draft`, porque ninguém revisou o texto novo.

## Fichas por assunto

Uma pergunta simples pode depender de várias normas. A ficha do BPC, por exemplo, junta a Lei Orgânica da Assistência Social e o Decreto 6.214/2007. As fichas são escritas em `fichas.toml` e viram arquivos em `okf/fichas/`.

Os rascunhos são escritos com apoio de IA, então o programa confere cada um:

- **Toda regra tem prova.** Ela traz um trecho copiado da norma. O programa procura esse trecho e monta a citação com artigo, parágrafo e inciso.
- **Todo número precisa estar na lei.** Um prazo, uma idade ou uma porcentagem que não aparece no trecho derruba a ficha.
- **Decisão e alerta não podem ser esquecidos.** Se um artigo citado tem decisão do STF ou alerta, a ficha precisa citar.
- **A data de início não pode faltar.** Se a norma começa a valer depois de publicada, a ficha precisa dizer quando.
- **A ficha diz o que não responde**, para o assistente não completar com invenção.

O programa garante que o trecho existe. Só uma pessoa garante que a frase simples diz a mesma coisa que ele. Por isso, a ficha nasce como `draft` e só entra na busca depois da revisão:

```bash
uv run python -m incluilei.fichas --revisei bpc passe-livre
```

Se a lei mudar e o trecho sumir, a ficha é recusada. Se o texto da ficha mudar, ela volta a `draft`.

## O que não vai para o GitHub

O índice de busca (`dados/indice/`) e os textos baixados ou salvos (`dados/originais/`) ficam de fora, porque podem ser refeitos.
