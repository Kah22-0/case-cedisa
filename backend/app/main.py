from pathlib import Path

if __name__ == "__main__" and not __package__:
    # Ao executar este arquivo isoladamente, o Python não conhece o pacote.
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "backend.app"

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .pesquisa import COLETA
from .rotas import pesquisa, rh, saude


def criar_app(diretorio_coleta: Path = COLETA) -> FastAPI:
    app = FastAPI(title="Pesquisa de clima CEDISA", version="0.1.0")
    app.include_router(saude.router, prefix="/api")
    app.state.coleta = diretorio_coleta
    app.include_router(pesquisa.router, prefix="/api")
    app.include_router(rh.router, prefix="/api")
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def inicio():
        return FileResponse(frontend / "index.html")

    @app.get("/pesquisa", include_in_schema=False)
    def formulario():
        return FileResponse(frontend / "pesquisa.html")

    @app.get("/rh", include_in_schema=False)
    def painel():
        return FileResponse(frontend / "rh.html")

    return app


app = criar_app()


if __name__ == "__main__":
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser(description="Iniciar a API local da pesquisa.")
    parser.add_argument("--port", type=int, default=8000, help="Porta local (padrão: 8000)")
    porta = parser.parse_args().port
    if not 1 <= porta <= 65535:
        parser.error("--port deve estar entre 1 e 65535")
    uvicorn.run(app, host="127.0.0.1", port=porta)
