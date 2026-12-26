# Case CEDISA — Pesquisa de clima

Aplicação local para o [desafio da CEDISA](https://github.com/vitorcedisa/desafio-cds-2026). Funcionários respondem ao questionário informando a matrícula; o RH consulta os resultados agregados durante ou após a coleta.

## Executar no Windows

Na pasta deste README, use PowerShell e Python 3.10 ou superior. O projeto foi testado com Python 3.10; versões anteriores não são compatíveis com a sintaxe usada no código. Se já tiver criado o ambiente virtual, pule a primeira linha.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend iniciar
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

O comando `py -3` usa uma instalação do Python 3 disponível no Windows. Se o comando `py` não estiver disponível, use `python -m venv .venv`, desde que `python` aponte para uma versão 3.10 ou superior.

Como alternativa ao último comando, no VS Code selecione o interpretador da `.venv`, abra `backend/app/main.py` e clique em **Run Python File**. Use apenas uma das formas de iniciar o servidor por vez.

Abra a [página inicial](http://127.0.0.1:8000/) para acessar o formulário, o painel do RH e a documentação da API. Se o servidor já estava aberto antes desta alteração, recarregue a página. Encerre com Ctrl+C.

Se aparecer o erro Windows 10048, a porta já está ocupada. Se a documentação acima mostrar “Pesquisa de clima CEDISA”, a API já está rodando. Para iniciar outra instância com a `.venv` ativa, execute `python backend/app/main.py --port 8001` e abra `http://127.0.0.1:8001/docs`.

## Experimentar pelo Swagger

Para usar **pelo navegador**, abra [Responder à pesquisa](http://127.0.0.1:8000/pesquisa) e informe uma matrícula do cadastro fictício em `dados/originais/funcionarios.csv`. A tela consulta o endpoint de validação antes de mostrar as perguntas. No formulário, informe o setor do cadastro e a faixa de tempo de empresa correspondente à data de admissão; divergências são explicadas na tela e não consomem a matrícula. Matrículas já utilizadas recebem a mensagem “Você já respondeu a pesquisa.” O q8 é um comentário opcional de até 1000 caracteres, mostrado ao RH sem nome ou matrícula. Setores sem respostas não são exibidos.

Abra o [painel do RH](http://127.0.0.1:8000/rh) e informe matrícula e e-mail corporativo. O acesso é liberado somente quando ambos correspondem ao mesmo cadastro do setor RH. Os resultados agregados ficam disponíveis durante a coleta e são atualizados ao clicar em **Atualizar resultados**; o painel informa quando os dados são parciais ou quando a coleta foi encerrada. Use a combo para escolher **Todos**, que apresenta o agregado geral sem divisão por setor, ou um setor. Setores com poucas respostas continuam exibidos separadamente; uma quantidade pequena pode facilitar inferências sobre participantes. O JSON para download inclui o agregado geral e os resultados por setor.

**Limites importantes:** matrícula é um identificador, não uma prova de identidade, e quem souber uma matrícula válida pode tentar responder em nome do funcionário. O acesso do RH usa o par matrícula/e-mail do cadastro, sem senha; quem tiver acesso a esses dados pode acessar o painel. Quem opera o servidor também pode associar a matrícula à participação. O comentário livre é armazenado sem matrícula ou nome na tabela de comentários e exibido ao RH sem vínculo de identidade; ainda assim, o texto pode identificar o autor, e quem opera o servidor pode associar requisições. Não use esta demonstração para afirmar anonimato estrito ou como autenticação forte.

### Entrega dos dados

O cadastro fornecido contém 300 matrículas únicas. A coleta SQLite é criada em `var/coleta/pesquisa.db`, mas esse diretório é ignorado pelo Git. Para cumprir a entrega do desafio, inclua no ZIP uma cópia do banco ou um JSON agregado exportado pelo painel do RH; confira o conteúdo antes de compartilhar. Não versione uma coleta real ou dados que não devam ser divulgados.

### Testar diretamente na API

Execute `iniciar` apenas na primeira vez. Ele cria um SQLite com os participantes e grupos em `var/coleta/`. Reiniciar a API preserva a coleta. Antes da inicialização, as rotas da pesquisa devolvem HTTP 503.

1. Em `/docs`, consulte **GET /api/pesquisa** para ver o estado e as alternativas aceitas.
2. Em **POST /api/pesquisa/validar-matricula**, consulte a matrícula antes de responder:

   ```json
   {"matricula":"MATRICULA_AQUI"}
   ```

   A resposta inclui `status`, `pode_responder` e `mensagem`. Os estados possíveis são `disponivel`, `ja_respondeu`, `matricula_invalida` e `encerrada`.
3. Em **POST /api/respostas**, clique em **Try it out**, informe a matrícula, o setor do cadastro e as respostas:

   ```json
   {"matricula":"MATRICULA_AQUI","setor":"Produção","respostas":{"q2":"5 a 10 anos","q3":4,"q4":3,"q5":4,"q6":5,"q7":"Ambiente e colegas"}}
   ```

4. O envio retorna **422** se o setor não corresponder à matrícula ou se q2 não corresponder à faixa calculada pela data de admissão. Essas validações não consomem a matrícula. Um envio válido retorna **201**; reutilizar a matrícula retorna **422**.
5. O RH pode consultar os resultados agregados a qualquer momento. Para encerrar a coleta e impedir novos envios, execute `.\.venv\Scripts\python.exe -m backend encerrar` em outro terminal. Novos envios válidos recebem **409**.

## Arquivos

- `frontend/`: página inicial, estilos e JavaScript do console, servidos pela própria API.

- `backend/app/main.py`: cria a aplicação FastAPI e registra as rotas.
- `dados/originais/`: cadastro fictício e questionário fornecidos pelo desafio.
- [DECISOES.md](DECISOES.md): escolhas técnicas e limites de privacidade.

## Executar o teste

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
