from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Saúde"])


class EstadoAPI(BaseModel):
    status: Literal["ok"]


@router.get("/saude", summary="Verificar se a API está respondendo")
def consultar_saude() -> EstadoAPI:
    return EstadoAPI(status="ok")
