# Registro de decisões

Registramos aqui o que decidimos, por quê e o que faria a decisão mudar.

| Data | Decisão | Motivo | O que faria mudar |
| --- | --- | --- | --- |
| 16/12/2026 | Tratar dos direitos da pessoa com deficiência e da pessoa com autismo, só com normas federais | As regras estão espalhadas em várias normas e mudam; os textos oficiais são públicos | A base se mostrar pequena demais para precisar de um RAG |
| 16/12/2026 | Responder com modelo local (Qwen3.5) quando houver pessoas reais usando | As perguntas podem trazer dados de saúde, e o plano gratuito do Gemini pede que não se envie conteúdo pessoal | O modelo local ser lento demais no nosso notebook |
| 16/12/2026 | Usar o Gemini gratuito só nos nossos testes | Acelera o desenvolvimento, com perguntas inventadas | Mudança nos limites ou nos termos do serviço |
| 16/12/2026 | Combinar EmbeddingGemma-300m e BM25 na busca | Bom resultado em testes com português do Brasil; o BM25 encontra siglas e números de lei | O Qwen3-Embedding-0.6B vencer nas nossas 60 perguntas |
| 16/12/2026 | Organizar a base em OKF 0.3 antes de indexar | Cada norma guarda fonte, situação e data de conferência em um formato aberto | As fichas por assunto não melhorarem as respostas |
| 16/12/2026 | Escrever o núcleo em Python, sem framework de RAG | São poucas etapas, e queremos entender e medir cada uma | O notebook em LangChain, nossa linha de base, ter resultado melhor |
| 16/12/2026 | Apresentar em uma página web acessível, com FastAPI | Controle sobre a acessibilidade e acesso por link, sem instalar nada | Os testes com leitor de tela mostrarem barreiras que não conseguimos corrigir |
| 16/12/2026 | Instalar o projeto com uv | Trava a versão de todas as bibliotecas e instala a versão certa do Python | Alguma biblioteca do projeto não funcionar com ele |
| 16/12/2026 | Manter o Qwen3.5 4B e rodar na placa de vídeo integrada | O tempo estimado por resposta caiu de 158,4 s para 42,8 s | A qualidade das respostas piorar na placa integrada |
| 16/12/2026 | Usar versões compactas dos modelos de busca e de reordenação | Sobrou 1,0 GB de memória livre na medição, só com o aplicativo Claude e o terminal abertos | As versões compactas errarem mais nas nossas 60 perguntas |
| 16/12/2026 | Carregar um modelo por vez, se a memória não bastar | Primeiro a busca, depois a resposta, para reduzir o pico de uso | A troca de modelos deixar a resposta lenta demais |
| 16/12/2026 | Começar com 27 normas, usando recortes das mais longas | Cobrem os oito assuntos do escopo sem encher a base de artigos que não tratam do tema | Perguntas de teste ficarem sem resposta por falta de alguma norma |
| 16/12/2026 | Registrar prazos de validade e decisões do STF na própria lista | O texto da página oficial não basta para saber o que vale hoje | Encontrarmos uma fonte oficial que informe isso de forma automática |
| 16/12/2026 | Buscar o texto no portal do Congresso, e não no Planalto | O Planalto encerra a conexão de programas; o Congresso oferece os dados para esse uso e traz o histórico de cada artigo em parte das normas | O portal sair do ar ou mudar de formato |
| 16/12/2026 | Salvar cinco decretos pelo navegador | O Congresso só tem a versão original deles, e todos já foram alterados | O Congresso publicar os decretos compilados |
| 16/12/2026 | Recusar texto original sem confirmação de que a norma nunca mudou | Evita responder com uma regra antiga sem perceber | O portal passar a informar se a norma foi alterada |
| 16/12/2026 | Comparar todo texto do Congresso com o Planalto antes de usar | O portal não avisa quando uma compilação está atrasada, e duas leis estavam | O portal passar a informar até que data o texto está atualizado |
| 16/12/2026 | Salvar sete normas pelo navegador, e não mais cinco | A Lei 7.853/1989 e a Lei Brasileira de Inclusão estavam atrasadas no Congresso | O Congresso atualizar esses textos |
| 16/12/2026 | Guardar no GitHub só o registro da coleta, com a impressão digital de cada texto | Mostra de onde veio cada norma e revela mudanças sem encher o repositório de páginas brutas | Precisarmos comparar versões antigas palavra por palavra |
| 16/12/2026 | Trocar o BeautifulSoup pelo selectolax | Lê o HTML com as mesmas regras dos navegadores, o que importa para saber onde o riscado termina, e leva 0,1 s na maior página | A biblioteca deixar de ser mantida |
| 16/12/2026 | Manter os artigos revogados na base, só com a nota de revogação | Permite responder que uma regra foi revogada e por qual norma, em vez de dizer que não achamos | Esses trechos atrapalharem a busca |
| 16/12/2026 | Corrigir erros de digitação da fonte só com registro público | O texto da base precisa ser fiel, e quem lê deve poder ver o que mudamos | A fonte corrigir o erro |
| 16/12/2026 | Começar toda norma como `draft` e só marcar `stable` depois de uma revisão humana | O OKF separa quem gerou de quem conferiu, e o programa não pode aprovar o próprio trabalho | Nada, é um princípio do projeto |
| 16/12/2026 | Fazer 12 fichas, uma por dúvida comum, e não uma por norma | Quem pergunta pensa no problema, não no número da lei | Perguntas de teste mostrarem um assunto sem ficha |
| 16/12/2026 | Exigir um trecho literal da lei para cada regra das fichas | Uma frase escrita por IA pode soar certa e estar errada; o trecho permite conferir na hora | Nada, é um princípio do projeto |
| 16/12/2026 | Deixar fora da busca a ficha que ninguém revisou | A conferência automática não percebe uma frase que distorce o trecho | O teste com e sem fichas mostrar que elas não ajudam |
| 16/12/2026 | Ampliar a base para 31 normas e incluir dois artigos que estavam fora do recorte | Faltavam regras que mudam a resposta: apoio escolar sem laudo, Ciptea gratuita, fibromialgia, diabetes tipo 1, Imposto Seletivo e Emenda 143 | Os artigos novos atrapalharem a busca |
| 16/12/2026 | Registrar quando uma norma publicada ainda não vale (`vigora_desde`) | A lei do diabetes tipo 1 foi publicada em junho e só vale a partir de 26/12/2026 | Nada, é um princípio do projeto |
| 16/12/2026 | Deixar o detalhe do passe livre fora das fichas até termos o texto das portarias de 2026 | Só lemos resumos delas, e cada regra precisa de um trecho literal da fonte | Salvarmos as duas portarias do Diário Oficial |
| 18/12/2026 | Ampliar a base para 34 normas antes de dividir os textos em trechos | Faltavam a lei da síndrome de Tourette, o decreto que protege a meia-entrada e a lei que dá início ao Imposto Seletivo | As normas novas atrapalharem a busca |
| 18/12/2026 | Usar o alerta também para leis mais novas, instruções do governo e decisões do TST | Um decreto antigo, ainda em vigor, pode trazer uma definição que a lei já ampliou, e a busca não saberia disso | Encontrarmos uma fonte oficial que informe isso de forma automática |
| 18/12/2026 | Obrigar a ficha a dizer a data quando a norma ainda vai começar a valer | "180 dias depois de publicada" não responde à pergunta de quem quer saber se a regra já vale | Nada, é um princípio do projeto |
| 18/12/2026 | Chamar o alerta de "alerta do IncluiLei" na citação, e não mais de "nosso resumo da decisão do STF" | Os alertas deixaram de ser só sobre o STF, e o nome do tribunal já aparece no texto | Nada, é um princípio do projeto |
