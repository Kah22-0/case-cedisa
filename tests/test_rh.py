import csv
from collections import Counter
from contextlib import closing
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from backend.app.main import criar_app
from backend.app import pesquisa


class TestPainel(unittest.TestCase):
    def test_login_resultados_durante_coleta_e_saida(self):
        with TemporaryDirectory() as temp:
            pasta = Path(temp) / "coleta"
            pesquisa.iniciar(pasta)
            cadastro = Path(__file__).resolve().parents[1] / "dados" / "originais" / "funcionarios.csv"
            with cadastro.open(encoding="utf-8-sig", newline="") as arquivo:
                pessoas = list(csv.DictReader(arquivo))
            funcionario_rh = next(p for p in pessoas if p["setor"] == "RH")
            funcionario_nao_rh = next(p for p in pessoas if p["setor"] != "RH")
            pessoas_producao = [p for p in pessoas if p["setor"] == "Produção"][:5]
            with TestClient(criar_app(pasta)) as api:
                for url in ["/pesquisa", "/rh", "/assets/js/participar.js", "/assets/js/painel.js"]:
                    self.assertEqual(api.get(url).status_code, 200)
                self.assertIn('id="grupo"', api.get("/rh").text)
                self.assertIn('for="grupo"', api.get("/rh").text)
                self.assertIn('id="demonstracao"', api.get("/rh").text)
                rota = "/api/rh/resultados"
                self.assertEqual(api.get(rota).status_code, 401)
                self.assertEqual(
                    api.post("/api/rh/login", json={
                        "matricula": funcionario_rh["matricula"],
                        "email": funcionario_nao_rh["email"],
                    }).status_code,
                    401,
                )
                self.assertEqual(
                    api.post("/api/rh/login", json={
                        "matricula": funcionario_nao_rh["matricula"],
                        "email": funcionario_nao_rh["email"],
                    }).status_code,
                    401,
                )
                login = api.post("/api/rh/login", json={
                    "matricula": funcionario_rh["matricula"],
                    "email": funcionario_rh["email"],
                })
                self.assertEqual(login.status_code, 200)
                self.assertIn("HttpOnly", login.headers["set-cookie"])
                relatorio_vazio = api.get(rota)
                self.assertEqual(relatorio_vazio.status_code, 200)
                self.assertEqual(relatorio_vazio.json()["estado"], "ABERTA")
                self.assertEqual(relatorio_vazio.json()["grupos"], [])
                self.assertFalse(relatorio_vazio.json()["demonstracao"])
                for pessoa in pessoas_producao:
                    dados = {
                        "matricula": pessoa["matricula"],
                        "setor": pessoa["setor"],
                        "respostas": {
                            "q2": pesquisa.faixa_tempo_empresa(pessoa["data_admissao"]),
                            "q3": 4,
                            "q4": 4,
                            "q5": 2,
                            "q6": 5,
                            "q7": "Ambiente e colegas",
                        },
                    }
                    self.assertEqual(api.post("/api/respostas", json=dados).status_code, 201)
                setores = Counter(p["setor"] for p in pessoas)
                participante_setor_pequeno = next(
                    pessoa for pessoa in pessoas
                    if pessoa["setor"] != "Produção" and setores[pessoa["setor"]] < 10
                )
                dados_setor_pequeno = {
                    "matricula": participante_setor_pequeno["matricula"],
                    "setor": participante_setor_pequeno["setor"],
                    "respostas": {
                        "q2": pesquisa.faixa_tempo_empresa(participante_setor_pequeno["data_admissao"]),
                        "q3": 3,
                        "q4": 3,
                        "q5": 3,
                        "q6": 3,
                        "q7": "Estabilidade",
                    },
                }
                self.assertEqual(api.post("/api/respostas", json=dados_setor_pequeno).status_code, 201)
                relatorio_aberto = api.get(rota)
                self.assertEqual(relatorio_aberto.status_code, 200)
                self.assertEqual(relatorio_aberto.json()["estado"], "ABERTA")
                grupos = {g["nome"]: g for g in relatorio_aberto.json()["grupos"]}
                self.assertEqual(relatorio_aberto.json()["todos"]["nome"], "Todos")
                self.assertEqual(relatorio_aberto.json()["todos"]["participantes"], 6)
                self.assertEqual(
                    relatorio_aberto.json()["todos"]["perguntas"][1]["distribuicao"]["4"],
                    5,
                )
                self.assertEqual(
                    relatorio_aberto.json()["todos"]["perguntas"][1]["distribuicao"]["3"],
                    1,
                )
                self.assertEqual(grupos["Produção"]["participantes"], 5)
                self.assertEqual(grupos["Produção"]["perguntas"][1]["media"], 4)
                self.assertEqual(
                    grupos[participante_setor_pequeno["setor"]]["participantes"],
                    1,
                )
                self.assertEqual(
                    grupos[participante_setor_pequeno["setor"]]["perguntas"][1]["media"],
                    3,
                )
                self.assertNotIn("Outros setores", grupos)
                pesquisa.encerrar(pasta)
                relatorio_fechado = api.get(rota)
                self.assertEqual(relatorio_fechado.status_code, 200)
                self.assertEqual(relatorio_fechado.json()["estado"], "ENCERRADA")
                self.assertEqual(grupos["Produção"]["participantes"], 5)
                self.assertEqual(grupos["Produção"]["perguntas"][1]["media"], 4)
                self.assertEqual(
                    grupos[participante_setor_pequeno["setor"]]["participantes"],
                    1,
                )
                self.assertNotIn("Outros setores", grupos)
                token = api.cookies.get("sessao_rh")
                api.post("/api/rh/logout")
                api.cookies.set("sessao_rh", token)
                self.assertEqual(api.get(rota).status_code, 401)

    def test_resultados_disponiveis_com_uma_resposta(self):
        with TemporaryDirectory() as temp:
            pasta = Path(temp) / "coleta"
            pesquisa.iniciar(pasta)
            cadastro = Path(__file__).resolve().parents[1] / "dados" / "originais" / "funcionarios.csv"
            with cadastro.open(encoding="utf-8-sig", newline="") as arquivo:
                pessoas = list(csv.DictReader(arquivo))
            funcionario_rh = next(p for p in pessoas if p["setor"] == "RH")
            participante = next(p for p in pessoas if p["setor"] == "Produção")
            with TestClient(criar_app(pasta)) as api:
                login = api.post("/api/rh/login", json={
                    "matricula": funcionario_rh["matricula"],
                    "email": funcionario_rh["email"],
                })
                self.assertEqual(login.status_code, 200)
                dados = {
                    "matricula": participante["matricula"],
                    "setor": participante["setor"],
                    "respostas": {
                        "q2": pesquisa.faixa_tempo_empresa(participante["data_admissao"]),
                        "q3": 4,
                        "q4": 3,
                        "q5": 4,
                        "q6": 5,
                        "q7": "Ambiente e colegas",
                        "q8": "Sugestão de melhorar a comunicação.",
                    },
                }
                self.assertEqual(api.post("/api/respostas", json=dados).status_code, 201)
                resposta_relatorio = api.get("/api/rh/resultados")
                self.assertEqual(resposta_relatorio.status_code, 200)
                relatorio = resposta_relatorio.json()
                self.assertEqual(relatorio["estado"], "ABERTA")
                self.assertEqual(relatorio["comentarios"], ["Sugestão de melhorar a comunicação."])
                self.assertEqual(relatorio["todos"]["participantes"], 1)
                self.assertEqual(
                    relatorio["todos"]["perguntas"][1]["distribuicao"]["4"],
                    1,
                )
                self.assertEqual(len(relatorio["grupos"]), 1)
                self.assertFalse(relatorio["demonstracao"])
                grupo = relatorio["grupos"][0]
                self.assertEqual(grupo["participantes"], 1)
                self.assertEqual(grupo["perguntas"][1]["distribuicao"]["4"], 1)
                self.assertEqual(grupo["perguntas"][1]["media"], 4)
                with closing(pesquisa.conectar(pasta)) as banco, banco:
                    banco.execute("UPDATE pesquisa SET demonstracao=1 WHERE id=1")
                self.assertTrue(api.get("/api/rh/resultados").json()["demonstracao"])
