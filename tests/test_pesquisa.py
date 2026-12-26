import csv
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.app import pesquisa
from backend.app.main import criar_app
from backend.app.pesquisa import conectar, encerrar, faixa_tempo_empresa, iniciar


class TestPesquisa(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name) / "coleta"
        self.api = TestClient(criar_app(self.pasta))
        self.addCleanup(self.api.close)
        iniciar(self.pasta)
        cadastro = Path(__file__).resolve().parents[1] / "dados" / "originais" / "funcionarios.csv"
        with cadastro.open(encoding="utf-8-sig", newline="") as arquivo:
            self.pessoa = next(csv.DictReader(arquivo))
        self.matricula = self.pessoa["matricula"]
        self.setor = self.pessoa["setor"]
        self.tempo_empresa = faixa_tempo_empresa(self.pessoa["data_admissao"])
        self.dados = {
            "matricula": self.matricula,
            "setor": self.setor,
            "respostas": {
                "q2": self.tempo_empresa,
                "q3": 2,
                "q4": 3,
                "q5": 4,
                "q6": 5,
                "q7": "Ambiente e colegas",
            },
        }

    def test_faixas_de_tempo_nos_limites(self):
        hoje = date(2026, 12, 26)
        casos = {
            "2025-12-27": "Menos de 1 ano",
            "2025-12-26": "1 a 3 anos",
            "2023-12-26": "3 a 5 anos",
            "2021-12-26": "5 a 10 anos",
            "2016-12-26": "5 a 10 anos",
            "2016-12-25": "Mais de 10 anos",
        }
        for admissao, esperado in casos.items():
            with self.subTest(admissao=admissao):
                self.assertEqual(faixa_tempo_empresa(admissao, hoje), esperado)

    def test_migra_coleta_existente_para_comentarios(self):
        with TemporaryDirectory() as temp:
            pasta = Path(temp) / "coleta"
            iniciar(pasta)
            with closing(sqlite3.connect(pasta / "pesquisa.db")) as banco:
                banco.execute("DROP TABLE comentarios")
                banco.commit()
            with closing(conectar(pasta)) as banco:
                colunas = banco.execute("PRAGMA table_info(comentarios)").fetchall()
                self.assertEqual([coluna[1] for coluna in colunas], ["id", "texto"])

    def test_fluxo_e_encerramento(self):
        coleta = self.api.get("/api/pesquisa").json()
        self.assertEqual(coleta["estado"], "ABERTA")
        self.assertEqual(coleta["setores"], pesquisa.SETORES)
        self.assertEqual([p["id"] for p in coleta["perguntas"]], [f"q{i}" for i in range(2, 9)])
        rota_validacao = "/api/pesquisa/validar-matricula"
        status = self.api.post(rota_validacao, json={"matricula": self.matricula}).json()
        self.assertEqual(status, {
            "status": "disponivel",
            "pode_responder": True,
            "mensagem": "Matrícula validada. Você pode responder à pesquisa.",
        })
        invalida = self.api.post(rota_validacao, json={"matricula": "MATRICULA-NAO-EXISTE"}).json()
        self.assertEqual(invalida["status"], "matricula_invalida")
        self.assertFalse(invalida["pode_responder"])
        setor_invalido = next(setor for setor in pesquisa.SETORES if setor != self.setor)
        erro_setor = self.api.post(
            "/api/respostas",
            json=self.dados | {"setor": setor_invalido},
        )
        self.assertEqual(erro_setor.status_code, 422)
        self.assertEqual(erro_setor.json()["detail"], "O setor informado não corresponde ao da sua matrícula.")
        faixas = next(p["opcoes"] for p in pesquisa.PERGUNTAS if p["id"] == "q2")
        tempo_invalido = next(faixa for faixa in faixas if faixa != self.tempo_empresa)
        respostas_invalidas = self.dados["respostas"] | {"q2": tempo_invalido}
        erro_tempo = self.api.post(
            "/api/respostas",
            json=self.dados | {"respostas": respostas_invalidas},
        )
        self.assertEqual(erro_tempo.status_code, 422)
        self.assertEqual(
            erro_tempo.json()["detail"],
            "O tempo de trabalho não corresponde à sua data de admissão.",
        )
        with self.assertRaises(FileExistsError):
            iniciar(self.pasta)
        for invalido in [
            {"q3": True},
            {"q3": 6},
            {"q7": "outra"},
            {"q8": "x" * (pesquisa.MAX_COMENTARIO + 1)},
        ]:
            corpo = self.dados | {"respostas": self.dados["respostas"] | invalido}
            self.assertEqual(self.api.post("/api/respostas", json=corpo).status_code, 422)
        corpo = self.dados | {"matricula": "MATRICULA-NAO-EXISTE"}
        self.assertEqual(self.api.post("/api/respostas", json=corpo).status_code, 422)
        self.assertEqual(self.api.post("/api/respostas", json=self.dados).status_code, 201)
        self.assertEqual(self.api.post("/api/respostas", json=self.dados).status_code, 422)
        respondida = self.api.post(rota_validacao, json={"matricula": self.matricula}).json()
        self.assertEqual(respondida["status"], "ja_respondeu")
        self.assertEqual(respondida["mensagem"], "Você já respondeu a pesquisa.")
        encerrar(self.pasta)
        self.assertEqual(self.api.get("/api/pesquisa").json()["estado"], "ENCERRADA")
        self.assertEqual(self.api.post("/api/respostas", json=self.dados).status_code, 409)
        encerrada = self.api.post(rota_validacao, json={"matricula": self.matricula}).json()
        self.assertEqual(encerrada["status"], "encerrada")

    def test_endpoint_saude_removido(self):
        self.assertEqual(self.api.get("/api/saude").status_code, 404)

    def test_envios_simultaneos(self):
        def enviar(_):
            return self.api.post("/api/respostas", json=self.dados).status_code

        with ThreadPoolExecutor(2) as executor:
            self.assertCountEqual(executor.map(enviar, range(2)), [201, 422])
        with closing(conectar(self.pasta)) as banco:
            self.assertEqual(banco.execute("SELECT sum(usado) FROM participantes").fetchone()[0], 1)
            self.assertEqual(banco.execute("SELECT sum(quantidade) FROM contagens").fetchone()[0], 6)
