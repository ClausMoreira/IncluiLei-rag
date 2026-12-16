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
