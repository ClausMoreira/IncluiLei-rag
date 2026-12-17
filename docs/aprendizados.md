# Aprendizados

Registramos aqui o que deu errado, o que nos surpreendeu e o que mudamos por causa disso. As escolhas do projeto ficam em [decisoes.md](decisoes.md).

## Pesquisa

### O melhor modelo do ranking geral não era o melhor em português

- **O que aconteceu:** nossa primeira escolha de modelo de busca veio de um ranking com vários idiomas. Em um teste só com português do Brasil, outro modelo, menor, foi melhor.
- **O que mudamos:** trocamos a escolha e vamos comparar os dois com as nossas próprias 60 perguntas.
- **O que levamos:** ranking serve para montar a lista de candidatos. Quem decide é o teste com os nossos dados.

### O notebook que serviria de comparação não mostrava a própria resposta

- **O que aconteceu:** ao reler um RAG que fizemos antes em LangChain, vimos que a última linha mostrava `resposta`, gerada sem RAG, no lugar de `response`, gerada com RAG. Ele também dependia de um modelo que o provedor já desligou.
- **O que mudamos:** ele continua como linha de base, mas só depois de corrigido e com o mesmo modelo de linguagem do IncluiLei.
- **O que levamos:** código que roda sem erro ainda pode estar mostrando o resultado errado.

## Passo 1: base do projeto

### Um repositório Git esquecido em uma pasta acima

- **O que aconteceu:** havia pastas `.git` antigas em níveis acima dos nossos projetos. Com isso, o Git pode tratar uma pasta nova como parte de outro repositório.
- **O que mudamos:** criamos o repositório dentro da pasta do projeto e conferimos com `git status` antes do primeiro commit.
- **O que levamos:** `git rev-parse --show-toplevel` mostra em qual repositório estamos de verdade.

## Passo 2: diagnóstico do computador

### Medir em partes mostrou onde estava a demora

- **O que aconteceu:** uma resposta levaria 158,4 s. Ao medir a leitura e a escrita separadas, vimos que 73% do tempo era o modelo lendo o contexto.
- **O que mudamos:** atacamos a leitura. Ligamos a placa de vídeo integrada, que o Ollama deixa desligada por padrão, e o tempo caiu para 42,8 s.
- **O que levamos:** em um RAG, o texto que enviamos ao modelo custa caro. Buscar poucos trechos e bons também deixa a resposta mais rápida.

### A velocidade custou memória

- **O que aconteceu:** com a placa integrada, a memória livre caiu de 3,5 GB para 1,0 GB, porque ela usa a mesma memória do computador.
- **O que mudamos:** vamos usar versões compactas dos modelos de busca e, se precisar, carregar um modelo por vez.
- **O que levamos:** toda medição de velocidade precisa vir com a de memória.

### O cache pode enganar a medição

- **O que aconteceu:** o Ollama guarda o que já leu. Se repetíssemos o mesmo texto, a segunda rodada pareceria muito mais rápida do que é.
- **O que mudamos:** o diagnóstico desconta o que veio do cache.
- **O que levamos:** antes de comemorar um número, vale perguntar o que ele deixou de medir.

## Passo 3: lista das normas

### Os testes passaram, e as 27 normas falharam

- **O que aconteceu:** os 35 testes passaram, mas no uso real todas as normas deram `Server disconnected without sending a response`. Os links estavam certos e abriam no navegador. O Planalto é que encerra a conexão de programas.
- **O que mudamos:** poderíamos fingir ser um navegador, mas isso seria contornar uma proteção do site. Passamos a usar o portal de normas do Congresso Nacional, que oferece os dados para programas. O link do Planalto continua aparecendo para quem usa o assistente.
- **O que levamos:** teste simulado confere a nossa lógica, não o comportamento do site. Toda integração precisa de pelo menos uma execução real antes de ser dada como pronta.

### Fonte oficial também pode estar desatualizada

- **O que aconteceu:** para os decretos, o portal do Congresso só tem o texto do dia da publicação. Cinco dos nossos nove decretos já foram alterados, e nada na resposta do portal avisa isso.
- **O que mudamos:** o programa recusa um texto original, a não ser que a gente tenha confirmado que a norma nunca mudou e anotado a data. Os cinco decretos alterados vêm da página do Planalto, salva pelo navegador.
- **O que levamos:** uma falha que aparece na tela é melhor do que um dado velho que passa em silêncio.

### O texto publicado não conta a história toda

- **O que aconteceu:** encontramos três armadilhas. O Planalto mantém o texto revogado na página, só riscado (56% da página da lei da meia-entrada). Decisões do STF não mudam o texto. E a isenção de IPI vale só até 31/12/2026.
- **O que mudamos:** a lista guarda prazos e alertas. Procuramos as indicações "Vide ADI" nas páginas e achamos uma que tinha escapado, sobre provas físicas em concursos.
- **O que levamos:** em direito, recuperar o trecho certo não basta. Também é preciso saber se ele ainda vale.

### Acentos quebrados em páginas antigas

- **O que aconteceu:** várias páginas do Planalto usam a codificação antiga do Windows (`windows-1252`) e não avisam.
- **O que mudamos:** tentamos ler como UTF-8 e, se não der, usamos a do Windows.
- **O que levamos:** um acento trocado atrapalha a busca por palavras, então vale resolver na entrada.
