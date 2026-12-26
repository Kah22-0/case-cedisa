"""Dados de entrada e persistência da coleta local."""
import csv
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

RAIZ = Path(__file__).resolve().parents[2]
ORIGINAIS = RAIZ / "dados" / "originais"
COLETA = RAIZ / "var" / "coleta"
StatusMatricula = Literal["disponivel", "ja_respondeu", "matricula_invalida", "encerrada"]
MAX_COMENTARIO = 1000
QUESTIONARIO = json.loads((ORIGINAIS / "questionario.json").read_text(encoding="utf-8"))
SETORES = next(p["opcoes"] for p in QUESTIONARIO if p["id"] == "q1")
PERGUNTAS = [p for p in QUESTIONARIO if p["id"] in {"q2", "q3", "q4", "q5", "q6", "q7"}]
PERGUNTAS_FORMULARIO = [
    p for p in QUESTIONARIO if p["id"] in {"q2", "q3", "q4", "q5", "q6", "q7", "q8"}
]


class PesquisaEncerrada(Exception):
    pass


class MatriculaInvalida(Exception):
    pass


class MatriculaJaRespondeu(Exception):
    pass


class SetorDivergente(Exception):
    pass


class TempoEmpresaDivergente(Exception):
    pass


def resumo(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


def resumo_matricula(matricula: str) -> str:
    return hashlib.sha256(matricula.strip().encode()).hexdigest()


def resumo_email(email: str) -> str:
    return hashlib.sha256(email.strip().casefold().encode()).hexdigest()


def faixa_tempo_empresa(data_admissao: str, hoje: date | None = None) -> str:
    admissao = date.fromisoformat(data_admissao)
    referencia = hoje or date.today()
    if admissao > referencia:
        raise ValueError("A data de admissão não pode estar no futuro.")

    def aniversario(anos: int) -> date:
        try:
            return admissao.replace(year=admissao.year + anos)
        except ValueError:
            return admissao.replace(year=admissao.year + anos, month=2, day=28)

    if referencia < aniversario(1):
        return "Menos de 1 ano"
    if referencia < aniversario(3):
        return "1 a 3 anos"
    if referencia < aniversario(5):
        return "3 a 5 anos"
    if referencia <= aniversario(10):
        return "5 a 10 anos"
    return "Mais de 10 anos"


def conectar(diretorio: Path):
    # mode=rw evita criar um banco vazio por acidente antes de "iniciar".
    uri = (diretorio / "pesquisa.db").resolve().as_uri() + "?mode=rw"
    banco = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        preparar_comentarios(banco)
        colunas = {linha[1] for linha in banco.execute("PRAGMA table_info(pesquisa)")}
        if "demonstracao" not in colunas:
            banco.execute(
                "ALTER TABLE pesquisa ADD COLUMN demonstracao INTEGER NOT NULL DEFAULT 0"
            )
        banco.commit()
    except sqlite3.Error:
        banco.close()
        raise
    return banco


def preparar_comentarios(banco):
    banco.execute("""
        CREATE TABLE IF NOT EXISTS comentarios (
            id INTEGER PRIMARY KEY,
            texto TEXT NOT NULL
        )
    """)


def iniciar(diretorio: Path):
    if diretorio.exists():
        raise FileExistsError("Coleta já existe; os dados não foram alterados.")
    with (ORIGINAIS / "funcionarios.csv").open(encoding="utf-8-sig", newline="") as arquivo:
        pessoas = list(csv.DictReader(arquivo))
    matriculas = {p["matricula"] for p in pessoas}
    if not pessoas or "" in matriculas or len(matriculas) != len(pessoas):
        raise ValueError("O cadastro deve conter matrículas únicas e preenchidas.")
    for pessoa in pessoas:
        if pessoa["setor"] not in SETORES:
            raise ValueError("O cadastro contém um setor que não existe no questionário.")
        faixa_tempo_empresa(pessoa["data_admissao"])
    diretorio.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=diretorio.parent) as temporario:
        pasta = Path(temporario) / "coleta"
        pasta.mkdir()
        with closing(sqlite3.connect(pasta / "pesquisa.db")) as banco, banco:
            banco.executescript("""
                CREATE TABLE pesquisa (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    aberta INTEGER NOT NULL,
                    demonstracao INTEGER NOT NULL DEFAULT 0
                );
                INSERT INTO pesquisa (id, aberta) VALUES (1,1);
                CREATE TABLE participantes (
                    matricula_digest TEXT PRIMARY KEY,
                    email_digest TEXT NOT NULL,
                    setor TEXT NOT NULL,
                    tempo_empresa TEXT NOT NULL,
                    grupo TEXT NOT NULL,
                    usado INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE contagens (grupo TEXT, pergunta TEXT, alternativa TEXT,
                    quantidade INTEGER NOT NULL, PRIMARY KEY(grupo, pergunta, alternativa));
                CREATE TABLE comentarios (id INTEGER PRIMARY KEY, texto TEXT NOT NULL);
            """)
            for pessoa in pessoas:
                setor = pessoa["setor"]
                banco.execute(
                    """
                    INSERT INTO participantes(
                        matricula_digest,email_digest,setor,tempo_empresa,grupo
                    ) VALUES (?,?,?,?,?)
                    """,
                    (
                        resumo_matricula(pessoa["matricula"]),
                        resumo_email(pessoa["email"]),
                        setor,
                        faixa_tempo_empresa(pessoa["data_admissao"]),
                        setor,
                    ),
                )
        # Publica a coleta somente depois de fechar o banco.
        pasta.rename(diretorio)


def aberta(banco) -> bool:
    return bool(banco.execute("SELECT aberta FROM pesquisa WHERE id=1").fetchone()[0])


def validar_acesso_rh(banco, matricula: str, email: str) -> str | None:
    participante = banco.execute(
        """
        SELECT matricula_digest FROM participantes
        WHERE matricula_digest=? AND email_digest=? AND setor='RH'
        """,
        (resumo_matricula(matricula), resumo_email(email)),
    ).fetchone()
    return participante[0] if participante else None


def status_matricula(banco, matricula: str) -> StatusMatricula:
    if not aberta(banco):
        return "encerrada"
    participante = banco.execute(
        "SELECT usado FROM participantes WHERE matricula_digest=?",
        (resumo_matricula(matricula),),
    ).fetchone()
    if participante is None:
        return "matricula_invalida"
    return "ja_respondeu" if participante[0] else "disponivel"


def registrar(diretorio: Path, matricula: str, setor: str, respostas: dict):
    with closing(conectar(diretorio)) as banco, banco:
        banco.execute("BEGIN IMMEDIATE")
        status = status_matricula(banco, matricula)
        if status == "encerrada":
            raise PesquisaEncerrada
        if status == "matricula_invalida":
            raise MatriculaInvalida
        if status == "ja_respondeu":
            raise MatriculaJaRespondeu
        digest = resumo_matricula(matricula)
        participante = banco.execute(
            "SELECT grupo,setor,tempo_empresa FROM participantes WHERE matricula_digest=?",
            (digest,),
        ).fetchone()
        if setor != participante[1]:
            raise SetorDivergente
        if respostas["q2"] != participante[2]:
            raise TempoEmpresaDivergente
        grupo = participante[0]
        banco.execute("UPDATE participantes SET usado=1 WHERE matricula_digest=?", (digest,))
        for pergunta, alternativa in respostas.items():
            if pergunta == "q8":
                comentario = (alternativa or "").strip()
                if comentario:
                    banco.execute("INSERT INTO comentarios(texto) VALUES (?)", (comentario,))
                continue
            banco.execute("""
                INSERT INTO contagens VALUES (?,?,?,1)
                ON CONFLICT(grupo,pergunta,alternativa) DO UPDATE SET quantidade=quantidade+1
            """, (grupo, pergunta, str(alternativa)))


def encerrar(diretorio: Path):
    with closing(conectar(diretorio)) as banco, banco:
        banco.execute("UPDATE pesquisa SET aberta=0 WHERE id=1")
