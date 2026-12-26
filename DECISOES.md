# Decisões da API

A interface em JavaScript consome JSON. Escolhemos FastAPI porque o mesmo modelo Python permite validar os dados e documentar o formato de cada resposta. A rota `GET /api/saude` informa apenas se a API responde.

Cada funcionalidade tem um módulo em `backend/app/rotas/`. O arquivo `main.py` reúne esses módulos sob o prefixo `/api`. O módulo `backend/app/pesquisa.py` concentra a inicialização e as operações SQLite.

O SQLite guarda o resumo SHA-256 de cada matrícula, o setor, o grupo e se ela já respondeu. O endpoint `POST /api/pesquisa/validar-matricula` retorna um estado estruturado antes de liberar o questionário; essa consulta não reserva a matrícula. O endpoint de envio repete a validação dentro da transação, que confirma o consumo junto com seis contagens. Uma falha reverte a operação. Não há convite separado.

O formulário pergunta o setor (q1) e valida se corresponde ao setor da matrícula; a agregação usa o grupo derivado do cadastro. A faixa de tempo (q2) é calculada a partir da data de admissão na inicialização da coleta e validada no envio. Divergências retornam HTTP 422 sem consumir a matrícula. As respostas q2–q7 são armazenadas como contagens agregadas por grupo, pergunta e alternativa. O comentário livre q8 é opcional, limitado a 1000 caracteres e guardado em uma tabela separada sem matrícula, setor ou grupo; o painel o mostra sem identificação. O conteúdo ainda pode identificar o autor e, como matrícula e respostas chegam juntas, quem opera o servidor pode associar a requisição à participação. O resumo da matrícula no banco não oferece anonimato contra esse operador.

Para entrar no painel, matrícula e e-mail precisam corresponder ao mesmo cadastro e o setor desse cadastro deve ser RH. Não há senha: quem obtiver esses dois dados pode acessar o painel, portanto este mecanismo é adequado apenas à demonstração com dados fictícios, não a uma autenticação forte. Após a validação, o navegador recebe um cookie HttpOnly, SameSite=Strict, restrito às rotas do RH. O servidor guarda o resumo do identificador de sessão, verifica o setor em cada consulta e invalida a sessão ao sair ou após 30 minutos. A demonstração usa HTTP apenas em loopback.

O RH pode consultar contagens e médias durante ou após a coleta; enquanto ela está aberta, o painel identifica os resultados como parciais. A aba **Todos** agrega todas as respostas sem divisão por setor; as demais abas mostram os grupos existentes. Grupos sem respostas são omitidos. O encerramento impede novos envios, mas não é necessário para liberar os resultados. O JSON baixado pelo painel contém o agregado geral e os dados por grupo. A agregação de setores pequenos continua, mas uma única resposta pode ser identificável para quem conhece o cadastro. Esta demonstração não satisfaz o requisito de anonimato estrito do case.

## Aderência e entrega

- **Participação única:** atendida por matrícula, com validação transacional e teste de envios simultâneos. A matrícula não prova que quem responde é seu titular.
- **Consulta pelo RH:** atendida por sessão restrita a cadastros do setor RH; os resultados agregados podem ser consultados enquanto a coleta está aberta.
- **Resultados por setor:** parcial. Setores com menos de dez funcionários são agrupados em “Outros setores”, então não há um resultado separado para cada setor.
- **Anonimato inclusive perante TI:** não atendido. Matrícula e respostas chegam na mesma requisição; mesmo sem guardar respostas individuais, quem opera o servidor pode associar a participação. Consultas em tempo real e grupos com poucas respostas também podem permitir inferências.
- **Encerramento antes de ver resultados:** não é exigido pelo desafio; é opcional e serve apenas para impedir novos envios.

O desafio pede a inclusão do banco de dados ou de um export inspecionável. `var/coleta/pesquisa.db` é gerado localmente e ignorado pelo Git; antes de entregar, inclua explicitamente uma cópia desse banco no ZIP ou exporte o relatório JSON pelo painel. Revise o arquivo escolhido para não compartilhar dados que não devam ser divulgados.
