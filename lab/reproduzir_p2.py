"""Reproduz só as funções puras da #30, sem importar o banco ou o servidor."""

import ast
import hashlib
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

SOURCE = "c97001251458c67e31742271177d1e1c62fe92de"
DIGEST = {
    "conversational_surface": "5bbc5b151a3335ba6ff3dad9bbed1d3df914facee4c3f3e97c612a50b0c70651",
    "livia_pg/memory": "5099e96b689346f9d4318d34dc9d3518b179cfe5d6f33f145b9b2781f5e1cdfa",
}
CHECKS = {
    "Não quero sábado": "encerramento",
    "Não quero cortar, quero fazer progressiva": "encerramento",
    "Não pode marcar ainda": "intenção de fechar",
    "Quanto tempo demora?": "consulta de preço",
    "Não achei caro": "objeção",
}
CONTROLS = {
    "Não quero mais": "encerramento",
    "Pode marcar": "intenção de fechar",
    "Achei caro": "objeção",
    "Quanto custa?": "consulta de preço",
}
PROBES = {
    "Pode marcar? É só uma dúvida.": "intenção de fechar",
    "Eu não quero fechar": "encerramento",
    "Não posso mais marcar": None,
    "Nem achei caro": "objeção",
    "Quanto dura o efeito?": "consulta de preço",
}


def extract(repo, module, names, env):
    spec = f"{SOURCE}:src/rj_studio_ai/{module}.py"
    src = subprocess.check_output(["git", "-C", str(repo), "show", spec], text=True)
    if hashlib.sha256(src.encode()).hexdigest() != DIGEST[module]:
        raise RuntimeError("Fonte diferente da versão auditada")
    tree = ast.parse(src)
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            nodes.append(node)
        if isinstance(node, ast.Assign) and node.targets[0].id in names:
            nodes.append(node)
    if len(nodes) != len(names):
        raise RuntimeError("Fonte diferente da versão auditada")
    code = compile(ast.Module(nodes, type_ignores=[]), spec, "exec")
    exec(code, env)  # noqa: S102 - AST restrita a funções conferidas por hash


def main(repo):
    env = {"re": re, "unicodedata": unicodedata}
    extract(repo, "conversational_surface", ["normalized"], env)
    extract(
        repo,
        "livia_pg/memory",
        ["_DAY", "_PERIOD", "_STYLE", "_PREFERENCE", "_observations"],
        env,
    )
    for label, cases in [("P2", CHECKS), ("controle", CONTROLS), ("sonda", PROBES)]:
        for text, expected in cases.items():
            rows = list(env["_observations"](text, {}))
            stages = [row for row in rows if row[0] == "etapa"]
            expected_rows = [("etapa", "inferência", expected, 14)] if expected else []
            if stages != expected_rows:
                raise AssertionError((text, stages, expected_rows))
            print(label, text, rows, sep=" | ")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd())
