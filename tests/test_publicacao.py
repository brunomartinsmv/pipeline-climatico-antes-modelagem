import importlib.util

import pytest

from pipeline_climatico import RAIZ

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


@pytest.mark.skipif(not (RAIZ / ".git").exists(), reason="a auditoria usa git ls-files; cópia sem .git")
def test_copia_publica_sem_binarios_ou_saidas_de_notebook():
    spec = importlib.util.spec_from_file_location("auditar_publicacao", RAIZ / "scripts" / "auditar_publicacao.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    _, falhas = modulo.auditar()
    assert falhas == []


def test_requirements_coincide_com_pyproject():
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    esperadas = pyproject["project"]["dependencies"] + pyproject["project"]["optional-dependencies"]["notebook"]
    linhas = [
        linha.strip()
        for linha in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if linha.strip() and not linha.strip().startswith("#")
    ]
    assert linhas == esperadas
