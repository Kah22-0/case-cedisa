from contextlib import closing
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .. import pesquisa

router = APIRouter(tags=["Pesquisa"])
Nota = Annotated[int, Field(ge=1, le=5, strict=True)]


class Respostas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q2: str
    q3: Nota
    q4: Nota
    q5: Nota
    q6: Nota
    q7: str
    q8: str | None = Field(default=None, max_length=pesquisa.MAX_COMENTARIO)

    @field_validator("q2", "q7")
    @classmethod
    def conferir_alternativa(cls, valor, info):
        pergunta = next(p for p in pesquisa.PERGUNTAS if p["id"] == info.field_name)
        if valor not in pergunta["opcoes"]:
            raise ValueError("Escolha uma das alternativas do questionário.")
        return valor

    @field_validator("q8")
    @classmethod
    def normalizar_comentario(cls, valor):
        return valor.strip() or None if valor is not None else None


class Participacao(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    matricula: str = Field(min_length=1, max_length=100)
    setor: str = Field(min_length=1, max_length=100)
    respostas: Respostas


class ConsultaMatricula(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    matricula: str = Field(min_length=1, max_length=100)


class EstadoMatricula(BaseModel):
    status: Literal["disponivel", "ja_respondeu", "matricula_invalida", "encerrada"]
    pode_responder: bool
    mensagem: str


@router.get("/pesquisa", summary="Consultar estado e perguntas da coleta")
def consultar(request: Request):
    try:
        with closing(pesquisa.conectar(request.app.state.coleta)) as banco:
            estado = "ABERTA" if pesquisa.aberta(banco) else "ENCERRADA"
    except sqlite3.OperationalError:
        raise HTTPException(503, "Coleta não disponível.") from None
    return {
        "estado": estado,
        "setores": pesquisa.SETORES,
        "perguntas": pesquisa.PERGUNTAS_FORMULARIO,
    }


@router.post(
    "/pesquisa/validar-matricula",
    response_model=EstadoMatricula,
    summary="Verificar se a matrícula pode iniciar a pesquisa",
)
def validar_matricula(dados: ConsultaMatricula, request: Request):
    try:
        with closing(pesquisa.conectar(request.app.state.coleta)) as banco:
            status = pesquisa.status_matricula(banco, dados.matricula)
    except sqlite3.OperationalError:
        raise HTTPException(503, "Coleta não disponível.") from None

    mensagens = {
        "disponivel": "Matrícula validada. Você pode responder à pesquisa.",
        "ja_respondeu": "Você já respondeu a pesquisa.",
        "matricula_invalida": "Matrícula não encontrada no cadastro.",
        "encerrada": "A pesquisa está encerrada.",
    }
    return {
        "status": status,
        "pode_responder": status == "disponivel",
        "mensagem": mensagens[status],
    }


@router.post("/respostas", status_code=201, summary="Registrar participação única")
def enviar(dados: Participacao, request: Request):
    try:
        pesquisa.registrar(
            request.app.state.coleta,
            dados.matricula,
            dados.setor,
            dados.respostas.model_dump(),
        )
    except pesquisa.MatriculaInvalida:
        raise HTTPException(422, "Matrícula não encontrada no cadastro.") from None
    except pesquisa.MatriculaJaRespondeu:
        raise HTTPException(422, "Você já respondeu a pesquisa.") from None
    except pesquisa.SetorDivergente:
        raise HTTPException(422, "O setor informado não corresponde ao da sua matrícula.") from None
    except pesquisa.TempoEmpresaDivergente:
        raise HTTPException(
            422,
            "O tempo de trabalho não corresponde à sua data de admissão.",
        ) from None
    except pesquisa.PesquisaEncerrada:
        raise HTTPException(409, "Coleta encerrada.") from None
    except sqlite3.OperationalError:
        raise HTTPException(503, "Coleta não disponível.") from None
    return {"mensagem": "Participação registrada."}
