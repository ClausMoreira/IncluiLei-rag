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

## Passo 4: coleta das normas

### O texto "atual" do portal estava atrasado em duas leis

- **O que aconteceu:** o portal do Congresso marca o texto compilado como atual (`Current`). Ao comparar com o Planalto, vimos que o da Lei 7.853/1989 era de 2019, sem as mudanças da Lei 15.155/2025. O da Lei Brasileira de Inclusão não tinha a mudança que a Lei 15.280/2025 fez no art. 18.
- **O que mudamos:** as duas passaram a vir do Planalto. Nenhuma norma entra na lista sem a data em que comparamos as duas fontes, e o programa avisa quando essa comparação passa de 90 dias.
- **O que levamos:** o nome de um campo é uma promessa de quem publicou, não uma garantia. Dado importante merece uma segunda fonte.

### O programa dizia que faltava um arquivo que estava lá

- **O que aconteceu:** salvamos os cinco decretos, mas o programa continuou dizendo "falta salvar a página". Os arquivos tinham os nomes que escolhemos na hora, como `9508.html`.
- **O que mudamos:** o coletor reconhece cada página pelo título e arruma o nome. Se não reconhecer um arquivo, ele avisa.
- **O que levamos:** é melhor o programa se adaptar à pessoa do que exigir que ela digite um nome exato. E mensagem de erro precisa dizer o que foi encontrado, não só o que faltou.

### A própria documentação dos dados trazia um endereço quebrado

- **O que aconteceu:** a ficha de cada norma informa onde está o texto, mas o endereço devolve erro 404. O que funciona é o que a página do portal usa por dentro, com `public` no caminho.
- **O que mudamos:** o coletor corrige o endereço, e os testes imitam esse erro para que ninguém desfaça a correção sem perceber.
- **O que levamos:** quando a fonte tem um defeito conhecido, o teste deve reproduzir o defeito.

### Nem toda mudança no arquivo é mudança na lei

- **O que aconteceu:** as fichas por artigo trazem a data do dia. Comparar o arquivo inteiro acusaria uma mudança na Constituição todos os dias.
- **O que mudamos:** nesses casos, a impressão digital usa só a parte dos artigos.
- **O que levamos:** um alarme que toca sempre deixa de ser ouvido.

### Parágrafos grudados escondiam artigos

- **O que aconteceu:** ao tirar as marcações da página, dois parágrafos podem grudar, como em `1991Art. 93`. Nossa busca por "Art. 93" não encontrava esse caso, e os testes mostraram isso antes da primeira coleta real.
- **O que mudamos:** ajustamos a busca e deixamos o caso nos testes.
- **O que levamos:** separar bem os parágrafos vai ser essencial na próxima fase, quando dividirmos as normas em trechos.

## Passo 5: normas em OKF

### Para saber se algo se perdeu, contamos as palavras

- **O que aconteceu:** ler o resultado não garante que nada sumiu. São mais de 600 mil caracteres.
- **O que mudamos:** comparamos, palavra por palavra, a página oficial com a nossa base, usando outro leitor de HTML. Nas 19 normas que entram inteiras, nenhuma palavra em vigor se perdeu. As que sobraram são os números dos itens revogados, que mantivemos de propósito.
- **O que levamos:** a conferência precisa usar um caminho diferente do que gerou o resultado. Se os dois usam o mesmo código, erram juntos.

### Uma lei pode trazer artigos de outra

- **O que aconteceu:** a Lei Brasileira de Inclusão altera o Código Civil e reproduz o art. 1.783-A entre aspas. Um leitor ingênuo criaria um "art. 1.783-A da LBI", que não existe.
- **O que mudamos:** o texto entre aspas fica dentro do artigo que o cita.
- **O que levamos:** em um RAG, a citação errada é pior do que a falta de citação, porque parece confiável.

### O número do artigo não basta para identificá-lo

- **O que aconteceu:** o decreto que promulga a Convenção da ONU tem três artigos 1: o do decreto, o da Convenção e o do Protocolo.
- **O que mudamos:** cada artigo guarda a posição dele na norma.
- **O que levamos:** a citação da resposta vai precisar dizer de que parte veio.

### Tabela sem estrutura vira uma lista de números

- **O que aconteceu:** as regras de conversão do tempo de contribuição (arts. 70-E e 70-F do Decreto 3.048/1999) estão em tabelas com células mescladas. Como texto corrido, "1,20" não diria nada.
- **O que mudamos:** convertemos para tabelas em Markdown e repetimos o título das células mescladas em cada coluna.
- **O que levamos:** vale procurar tabelas antes de confiar em um extrator de texto.

### A fonte oficial também tem erro de digitação

- **O que aconteceu:** ao procurar itens repetidos, vimos que a compilação do Congresso traz dois incisos II no art. 3º-A da Lei 12.764/2012. O segundo é o III, como está na lei publicada.
- **O que mudamos:** criamos um registro de correções, com o texto original, o motivo e a fonte. Se o Congresso arrumar o erro, o programa avisa que a correção não serve mais.
- **O que levamos:** corrigir às claras protege mais do que corrigir em silêncio.

## Passo 6: fichas por assunto

### Um programa pode conferir o que a IA escreveu

- **O que aconteceu:** os rascunhos das fichas foram escritos com IA. Pedir para a mesma IA dizer se estão certos não seria uma conferência.
- **O que mudamos:** cada regra traz um trecho literal da lei, e o programa procura o trecho na norma. A citação também sai do programa: ele acha o parágrafo e o inciso, e ninguém digita isso à mão.
- **O que levamos:** quando a IA gera, a conferência precisa ser feita por algo que não dependa dela. E o que o programa não consegue conferir, o sentido da frase, fica com uma pessoa.

### Nossa conferência do passo 5 tinha um ponto cego

- **O que aconteceu:** contamos as palavras e nada havia se perdido. Ao ler os artigos para escrever as fichas, vimos "§ 2 Por ocasião", sem o "º". O Planalto riscou por engano só o símbolo em 16 lugares do Decreto 6.214/2007, e a nossa contagem ignorava símbolos.
- **O que mudamos:** o leitor mantém o "º" riscado quando o número ao lado continua valendo.
- **O que levamos:** toda verificação ignora alguma coisa. Vale anotar o que ela não vê e olhar uma amostra com os próprios olhos.

### Dizer o que não sabemos também é conteúdo

- **O que aconteceu:** ao escrever a ficha do passe livre, percebemos que a lei e o decreto não dizem qual renda é considerada carente. Isso está em normas do ministério, fora da nossa base.
- **O que mudamos:** toda ficha tem uma parte com o que ela não responde.
- **O que levamos:** em um RAG, a lacuna declarada evita que o modelo preencha o espaço com um palpite.

### Frase certa, ficha errada: o erro estava no que faltava

- **O que aconteceu:** todas as fichas passaram na conferência automática. Em uma segunda leitura, regra por regra, achamos problemas em 8 das 12. Quase nenhuma frase contrariava a lei. O que faltava era uma condição: a isenção de IOF, por exemplo, exige também habilitação para dirigir carro adaptado.
- **O que mudamos:** completamos as regras e passamos a comparar cada uma com o artigo inteiro, e não só com o trecho citado.
- **O que levamos:** um trecho verdadeiro não prova que a regra está completa. Em direito, a exceção pesa tanto quanto a regra.

### Nosso próprio resumo não pode servir de prova

- **O que aconteceu:** a regra sobre provas físicas citava como prova um alerta escrito por nós, com o rótulo de "decisão do STF". Era a nossa palavra sustentando a nossa palavra.
- **O que mudamos:** a regra agora cita também o texto do decreto, e o alerta aparece como "nosso resumo da decisão do STF".
- **O que levamos:** quem lê precisa saber o que é fonte oficial e o que é explicação nossa.

### A segunda revisão só funcionou quando mudamos o método

- **O que aconteceu:** depois da primeira correção, demos as fichas como boas. Em uma nova revisão, ainda faltavam condições em 6 das 12, como o registro biométrico do BPC e o imposto cobrado de quem vende o carro antes do prazo.
- **O que mudamos:** antes, partíamos da frase e víamos se o trecho a sustentava. Agora partimos do artigo: listamos cada parágrafo que a ficha não cita e perguntamos se a falta dele prejudica alguém. O programa também passou a mostrar a frase que introduz cada inciso.
- **O que levamos:** conferir o que está escrito não revela o que não está. Repetir o mesmo método repete o mesmo ponto cego.

### A terceira revisão achou o que estava fora da base

- **O que aconteceu:** as duas primeiras revisões compararam as fichas com a nossa própria base. Na terceira, partimos de situações reais e de buscas por leis e decisões recentes. Achamos problemas em 10 das 12 fichas. A do BPC esquecia o benefício do idoso na conta da renda. A do serviço público ignorava uma decisão do STF de 2022. E uma emenda à Constituição, publicada três dias antes, mudava o BPC.
- **O que mudamos:** a base passou de 27 para 31 normas, ganhou dois artigos e três alertas de decisões do STF, e as fichas passaram de 96 para 110 regras.
- **O que levamos:** uma ficha pode estar fiel à base e mesmo assim errada, se a base estiver incompleta. Em um RAG, atualizar o acervo faz parte da qualidade da resposta.

### O texto já estava no computador, mas não na base

- **O que aconteceu:** o arquivo da Constituição que coletamos já trazia a Emenda 143. Ela não aparecia porque o art. 195 não estava na lista de artigos que entram.
- **O que mudamos:** incluímos o art. 195 da Constituição e o art. 420 da Lei Complementar 214/2025.
- **O que levamos:** todo recorte é uma decisão que envelhece. Vale rever a lista de artigos junto com a das normas.

### Uma decisão citada escondia a falta de outra

- **O que aconteceu:** o programa exigia a decisão do STF por norma. Se a ficha citasse uma decisão sobre um artigo, ele não percebia que faltava a de outro artigo da mesma lei.
- **O que mudamos:** a conferência agora é feita artigo por artigo.
- **O que levamos:** uma verificação ampla demais passa a impressão de segurança sem dar segurança.

### A quarta revisão achou erro em uma ficha que tínhamos dado como certa

- **O que aconteceu:** antes de dividir os textos, revisamos as fichas mais uma vez. Cinco regras podiam levar a uma resposta errada. A ficha do trabalho em empresas, que a terceira revisão aprovou, dizia que toda empresa precisa contratar um substituto antes de dispensar. O parágrafo faz parte de um artigo que só trata de empresas com 100 ou mais empregados, e o TST tem aceitado a dispensa quando a cota continua cumprida.
- **O que mudamos:** corrigimos as cinco regras, completamos outras e passamos de 110 para 122. A base foi de 31 para 34 normas.
- **O que levamos:** um parágrafo herda o alcance do artigo. Ler só o parágrafo citado esconde para quem ele vale.

### Uma regra certa hoje pode ficar errada na semana que vem

- **O que aconteceu:** a ficha dizia que a lei do diabetes tipo 1 "passa a valer 180 dias depois de publicada". Era verdade, mas em 26/12/2026 a frase deixaria de ajudar. A regra do Imposto Seletivo nem dizia que ele só começa em 02/02/2027.
- **O que mudamos:** o programa recusa a ficha que cita uma norma com início marcado e não diz a data.
- **O que levamos:** prazo contado em dias obriga quem lê a fazer conta. A data pronta é mais clara e não envelhece.

### Decreto antigo em vigor também engana

- **O que aconteceu:** dois decretos da nossa base ainda definem surdez só como perda nos dois ouvidos. Nenhuma ficha os cita, mas a busca poderia trazer a definição antiga para quem não ouve de um lado só.
- **O que mudamos:** os dois artigos ganharam um alerta que aponta para a lei mais nova.
- **O que levamos:** revisar as fichas não basta. O RAG busca na base inteira, então o que ninguém cita também precisa de cuidado.

### Quase escrevemos uma regra pela metade sobre o Bolsa Família

- **O que aconteceu:** vários artigos diziam que o Bolsa Família entra na conta da renda do BPC desde 2025. Íamos escrever só isso. Ao procurar uma fonte oficial, achamos uma instrução de junho de 2026 que manda o INSS refazer a conta sem esse valor em alguns casos.
- **O que mudamos:** a regra traz as duas partes, e o alerta aponta para a instrução do governo.
- **O que levamos:** muitos sites repetindo a mesma informação não provam que ela está completa. Vale procurar a fonte oficial mais recente antes de escrever.

### O alerta foi parar no artigo errado

- **O que aconteceu:** o Decreto 6.214/2007 tem dois artigos 4: o do decreto, que só revoga normas, e o do regulamento anexo, que fala da renda. O alerta do Bolsa Família apareceu nos dois. Quem percebeu foi a conferência das fichas, que exige achar o trecho em um lugar só.
- **O que mudamos:** o alerta pode dizer a parte da norma, e o conversor recusa um alerta que não aparece exatamente onde deveria.
- **O que levamos:** uma regra simples, como "um trecho, um lugar", pega erros que nem tínhamos imaginado.

### Um link da página seria lido como a ementa da lei

- **O que aconteceu:** no Planalto, a Lei 15.588/2026 tem a linha "Produção de efeitos" no topo e embaixo dos capítulos. Nosso leitor pegaria esse link como ementa e como nome do capítulo.
- **O que mudamos:** o leitor ignora essa linha, e um teste guarda o caso.
- **O que levamos:** cada página nova pode ter um formato novo. Vale olhar a estrutura dela antes de incluir na lista.
