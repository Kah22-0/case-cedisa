import argparse
import sqlite3

from .app.pesquisa import COLETA, encerrar, iniciar


def main():
    parser = argparse.ArgumentParser(description="Administrar a coleta local fictícia.")
    parser.add_argument("comando", choices=["iniciar", "encerrar"])
    args = parser.parse_args()
    try:
        if args.comando == "iniciar":
            iniciar(COLETA)
            print("Coleta criada.")
        else:
            encerrar(COLETA)
            print("Coleta encerrada.")
    except (OSError, sqlite3.Error, ValueError) as erro:
        parser.exit(1, f"Não foi possível concluir: {erro}\n")


if __name__ == "__main__":
    main()
