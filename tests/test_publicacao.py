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


def test_auditoria_acusa_link_simbolico_quebrado(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("auditar_publicacao", RAIZ / "scripts" / "auditar_publicacao.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    quebrado = tmp_path / "quebrado.txt"
    quebrado.symlink_to(tmp_path / "alvo_inexistente.txt")
    monkeypatch.setattr(modulo, "RAIZ", tmp_path)
    monkeypatch.setattr(
        modulo.subprocess,
        "run",
        lambda *args, **kwargs: type("Resultado", (), {"stdout": b"quebrado.txt\0"})(),
    )
    _, falhas = modulo.auditar()
    assert falhas == ["quebrado.txt: link simbólico exige revisão"]


def test_requirements_coincide_com_pyproject():
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    esperadas = pyproject["project"]["dependencies"] + pyproject["project"]["optional-dependencies"]["notebook"]
    linhas = [
        linha.strip()
        for linha in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if linha.strip() and not linha.strip().startswith("#")
    ]
    assert linhas == esperadas
