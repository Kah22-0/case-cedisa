import secrets
import time

from . import pesquisa


def criar_sessao(banco, matricula_digest):
    banco.execute("""
        CREATE TABLE IF NOT EXISTS sessoes_rh (
            digest TEXT PRIMARY KEY,
            matricula_digest TEXT NOT NULL,
            expira INTEGER NOT NULL
        )
    """)
    token = secrets.token_urlsafe(32)
    agora = int(time.time())
    banco.execute("DELETE FROM sessoes_rh WHERE expira<=?", (agora,))
    banco.execute(
        "INSERT INTO sessoes_rh VALUES (?,?,?)",
        (pesquisa.resumo(token), matricula_digest, agora + 1800),
    )
    return token


def sessao_valida(banco, token):
    return banco.execute("""
        SELECT 1 FROM sessoes_rh
        JOIN participantes USING(matricula_digest)
        WHERE digest=? AND expira>? AND setor='RH'
    """, (pesquisa.resumo(token), int(time.time()))).fetchone() is not None


def _perguntas_relatorio(banco, total, grupo=None):
    perguntas = []
    for pergunta in pesquisa.PERGUNTAS:
        if grupo is None:
            linhas = banco.execute(
                "SELECT alternativa, sum(quantidade) FROM contagens WHERE pergunta=? GROUP BY alternativa",
                (pergunta["id"],),
            )
        else:
            linhas = banco.execute(
                "SELECT alternativa, quantidade FROM contagens WHERE grupo=? AND pergunta=?",
                (grupo, pergunta["id"]),
            )
        contagens = dict(linhas)
        opcoes = (
            pergunta["opcoes"]
            if pergunta["tipo"] == "escolha"
            else range(pergunta["min"], pergunta["max"] + 1)
        )
        resultado = {
            "texto": pergunta["texto"],
            "distribuicao": {str(opcao): contagens.get(str(opcao), 0) for opcao in opcoes},
        }
        if pergunta["tipo"] == "escala" and total:
            resultado["media"] = round(
                sum(int(opcao) * quantidade for opcao, quantidade in contagens.items()) / total,
                2,
            )
        perguntas.append(resultado)
    return perguntas


def relatorio(banco):
    pesquisa.preparar_comentarios(banco)
    demonstracao = bool(
        banco.execute("SELECT demonstracao FROM pesquisa WHERE id=1").fetchone()[0]
    )
    grupos = []
    for nome, total in banco.execute(
        "SELECT grupo,sum(usado) FROM participantes GROUP BY grupo ORDER BY grupo"
    ):
        if total:
            grupos.append({
                "nome": nome,
                "participantes": total,
                "perguntas": _perguntas_relatorio(banco, total, nome),
            })
    total_todos = banco.execute(
        "SELECT coalesce(sum(usado), 0) FROM participantes"
    ).fetchone()[0]
    todos = {
        "nome": "Todos",
        "participantes": total_todos,
        "perguntas": _perguntas_relatorio(banco, total_todos),
    }
    comentarios = [
        linha[0] for linha in banco.execute("SELECT texto FROM comentarios ORDER BY id")
    ]
    return {
        "todos": todos,
        "grupos": grupos,
        "comentarios": comentarios,
        "demonstracao": demonstracao,
    }
