import sqlite3
from contextlib import contextmanager, closing

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .. import pesquisa, rh

router = APIRouter(prefix="/rh", tags=["RH"])
COOKIE = "sessao_rh"


class Credenciais(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    matricula: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)


@contextmanager
def conexao(request):
    try:
        with closing(pesquisa.conectar(request.app.state.coleta)) as banco, banco:
            yield banco
    except sqlite3.OperationalError:
        raise HTTPException(503, "Acesso do RH indisponível. Confira a configuração local.") from None


@router.post("/login")
def entrar(dados: Credenciais, request: Request, response: Response):
    with conexao(request) as banco:
        matricula_digest = pesquisa.validar_acesso_rh(banco, dados.matricula, dados.email)
        token = rh.criar_sessao(banco, matricula_digest) if matricula_digest else None
    if not token:
        raise HTTPException(401, "Matrícula e e-mail não correspondem a um funcionário do RH.")
    response.set_cookie(COOKIE, token, max_age=1800, httponly=True, samesite="strict", path="/api/rh")
    return {"mensagem": "Acesso autorizado."}


@router.post("/logout")
def sair(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with conexao(request) as banco:
            banco.execute("DELETE FROM sessoes_rh WHERE digest=?", (pesquisa.resumo(token),))
    response.delete_cookie(COOKIE, path="/api/rh")
    return {"mensagem": "Sessão encerrada."}


@router.get("/resultados")
def resultados(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Informe a matrícula e o e-mail corporativo do RH.")
    with conexao(request) as banco:
        if not rh.sessao_valida(banco, token):
            raise HTTPException(401, "Sessão inválida ou expirada.")
        relatorio = rh.relatorio(banco)
        relatorio["estado"] = "ABERTA" if pesquisa.aberta(banco) else "ENCERRADA"
        return JSONResponse(relatorio, headers={"Cache-Control": "no-store"})
