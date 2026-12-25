import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from pipeline_climatico import (
    ARQUIVO_ERA5,
    dados_ficticios,
    graficos,
    indice_horario_anual,
    inspecao,
    preparo,
)
from pipeline_climatico import __main__ as cli


@pytest.fixture(scope="module")
def base():
    return preparo.preparar_base()


@pytest.fixture(scope="module")
def bruto():
    return pd.read_csv(ARQUIVO_ERA5, parse_dates=["valid_time"]).set_index("valid_time")


def test_csv_bruto_coincide_com_o_gerador():
    assert ARQUIVO_ERA5.read_text(encoding="utf-8") == dados_ficticios.para_csv(dados_ficticios.gerar())


def test_estrutura_do_bruto_e_valida():
    resultado = inspecao.validar()
    assert resultado["colunas_extras"] == []
    assert resultado["passos_sem_registro"] == sum(dados_ficticios.PASSOS_SEM_REGISTRO)
    assert resultado["orvalho_acima_da_temperatura"] == 0
    assert resultado["t2m_fora_da_faixa"] == 0
    assert resultado["d2m_fora_da_faixa"] == 0
    assert resultado["tp_negativo"] == 0


def test_validacao_conta_faixas_fisicas_e_colunas_extras(tmp_path, bruto):
    editado = bruto.copy()
    validos = editado.dropna(subset=["t2m", "d2m", "tp"]).index
    # Limites exatos das faixas permanecem válidos.
    editado.loc[validos[0], ["t2m", "d2m", "tp"]] = [inspecao.FAIXA_T2M_K[0], inspecao.FAIXA_D2M_K[0], 0.0]
    editado.loc[validos[1], ["t2m", "d2m", "tp"]] = [inspecao.FAIXA_T2M_K[1], inspecao.FAIXA_D2M_K[1], 0.0]
    # Valores fora da faixa e precipitação negativa (NaNs pré-existentes não entram na contagem).
    editado.loc[validos[2], "t2m"] = 25.0  # erro de unidade (°C em vez de K); também deixa d2m > t2m
    editado.loc[validos[3], "t2m"] = 350.0
    editado.loc[validos[4], "d2m"] = 150.0
    editado.loc[validos[5], "d2m"] = 160.0
    editado.loc[validos[6], "d2m"] = 340.0  # também deixa d2m > t2m
    editado.loc[validos[7], "d2m"] = editado.loc[validos[7], "t2m"] + 1.0
    editado.loc[validos[8], "d2m"] = editado.loc[validos[8], "t2m"] + 1.5
    editado.loc[validos[9], "tp"] = -0.001
    editado["extra"] = 1

    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    resultado = inspecao.validar(copia)
    assert resultado["t2m_fora_da_faixa"] == 2
    assert resultado["d2m_fora_da_faixa"] == 3
    assert resultado["tp_negativo"] == 1
    assert resultado["orvalho_acima_da_temperatura"] == 4
    assert resultado["colunas_extras"] == ["extra"]


def test_inventario_registra_unidades_ausentes_e_coluna_desconhecida(tmp_path, bruto):
    tabela = inspecao.inventariar().set_index("variavel")
    assert set(tabela.index) == inspecao.COLUNAS_ESPERADAS
    assert tabela.loc["t2m", "unidade"] == "K"
    assert tabela.loc["d2m", "unidade"] == "K"
    assert tabela.loc["tp", "unidade"] == "m"
    assert tabela.loc["t2m", "ausentes"] == int(bruto["t2m"].isna().sum())
    assert tabela.loc["tp", "ausentes"] == int(bruto["tp"].isna().sum())

    editado = bruto.copy()
    editado["coluna_nova"] = 1
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")
    tabela_extra = inspecao.inventariar(copia).set_index("variavel")
    assert tabela_extra.loc["coluna_nova", ["significado", "unidade", "natureza"]].tolist() == ["?", "?", "?"]


def test_execucao_de_inventario_e_validacao_imprime_resumo(capsys):
    inspecao.executar_inventario()
    saida_inv = capsys.readouterr().out
    assert "t2m" in saida_inv
    assert "precipitação total" in saida_inv

    inspecao.executar_validacao()
    saida_val = capsys.readouterr().out
    assert "estrutura válida" in saida_val
    assert "0 t2m fora da faixa" in saida_val
    assert "0 d2m fora da faixa" in saida_val
    assert "0 tp negativo" in saida_val


def _atrasar_uma_hora(linha: str) -> str:
    data, resto = linha.split(",", 1)
    return f"{pd.Timestamp(data) + pd.Timedelta(hours=1):%Y-%m-%d %H:%M},{resto}"


@pytest.mark.parametrize(
    ("alteracao", "mensagem"),
    [
        (lambda linhas: linhas + [linhas[1]], "duplicadas"),
        (lambda linhas: [linhas[0], linhas[2], linhas[1]] + linhas[3:], "fora de ordem"),
        (lambda linhas: [linhas[0], "," + linhas[1].split(",", 1)[1]] + linhas[2:], "ilegíveis"),
        (lambda linhas: [linhas[0].replace(",tp", ",chuva")] + linhas[1:], "faltantes"),
        (lambda linhas: [linhas[0]] + [_atrasar_uma_hora(linha) for linha in linhas[1:]], "fora da grade"),
        (lambda linhas: [linhas[0]], "ao menos 2 registros"),
        (lambda linhas: linhas[:2], "ao menos 2 registros"),
    ],
)
def test_validacao_acusa_problemas(tmp_path, alteracao, mensagem):
    copia = tmp_path / ARQUIVO_ERA5.name
    linhas = ARQUIVO_ERA5.read_text(encoding="utf-8").splitlines()
    copia.write_text("\n".join(alteracao(linhas)) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=mensagem):
        inspecao.validar(copia)


def test_base_cobre_todas_as_horas_do_ano(base):
    assert base["data_hora"].tolist() == indice_horario_anual().tolist()
    assert base.columns.tolist() == preparo.COLUNAS_BASE


def test_conversao_de_kelvin_nos_passos_originais(base, bruto):
    passo = bruto["t2m"].dropna().index[10]
    assert base.set_index("data_hora").loc[passo, "temperatura_c"] == pytest.approx(bruto.loc[passo, "t2m"] - 273.15)


def test_umidade_relativa_por_magnus():
    rh = preparo.umidade_relativa(pd.Series([25.0, 20.0, 20.0, np.nan]), pd.Series([25.0, 10.0, 22.0, 10.0]))
    assert rh.iloc[0] == pytest.approx(100)
    assert rh.iloc[1] == pytest.approx(52.5, abs=0.5)
    assert rh.iloc[2] == pytest.approx(100)
    assert pd.isna(rh.iloc[3])


def _passo_limpo(bruto: pd.DataFrame, indice_alvo: int = 0) -> pd.Timestamp:
    """Encontra um passo com os vizinhos de ±3 h presentes e sem valores ausentes."""
    delta = pd.Timedelta(hours=3)
    encontrados = 0
    for passo in bruto.index[1:-1]:
        vizinhos = [passo - delta, passo, passo + delta]
        if all(t in bruto.index for t in vizinhos) and bruto.loc[vizinhos, ["t2m", "d2m"]].notna().all().all():
            if encontrados == indice_alvo:
                return passo
            encontrados += 1
    raise AssertionError("Nenhum passo contíguo sem falhas encontrado")


def test_umidade_relativa_na_base_e_marcacao_de_corte(tmp_path, bruto, base):
    assert base["umidade_relativa_pct_limitada"].sum() == 0
    origem_ausente = base["temperatura_c"].isna() | base["ponto_orvalho_c"].isna()
    assert (base["umidade_relativa_pct"].isna() == origem_ausente).all()
    ur_valida = base["umidade_relativa_pct"].dropna()
    assert ((ur_valida >= 0) & (ur_valida <= 100)).all()

    passo = _passo_limpo(bruto)
    editado = bruto.copy()
    editado.loc[passo, "d2m"] = editado.loc[passo, "t2m"] + 2.0
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    editada = preparo.preparar_base(copia).set_index("data_hora")
    assert bool(editada.loc[passo, "umidade_relativa_pct_limitada"]) is True
    assert editada.loc[passo, "umidade_relativa_pct"] == pytest.approx(100.0)
    cortadas = editada["umidade_relativa_pct_limitada"]
    assert (editada.loc[cortadas, "umidade_relativa_pct"] == 100.0).all()
    assert not (editada["umidade_relativa_pct"].isna() & cortadas).any()


def test_umidade_relativa_saturada_exata_nao_marca_corte(tmp_path, bruto):
    editado = bruto.copy()
    editado["d2m"] = editado["t2m"]
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    saturada = preparo.preparar_base(copia)
    assert saturada["umidade_relativa_pct_limitada"].sum() == 0
    assert (saturada["umidade_relativa_pct"].dropna() == 100.0).all()


def _total_esperado_no_ano(tp_m: pd.Series) -> float:
    # A base guarda a chuva no horário em que a hora começa. As horas de 2024 terminam de
    # 01h de 01/01/2024 a 00h de 01/01/2025: entram todos os passos, menos o primeiro,
    # cujo acumulado cobre 21h a 00h de 2023.
    return tp_m.iloc[1:].sum() * 1000


def test_precipitacao_conserva_o_total(base, bruto):
    assert base["precipitacao_mm"].sum() == pytest.approx(_total_esperado_no_ano(bruto["tp"]))


def test_precipitacao_conserva_o_total_com_chuva_nas_bordas(tmp_path, bruto):
    # No CSV versionado os acumulados das bordas são zero e esconderiam erros.
    editado = bruto.copy()
    editado.loc["2024-01-01 00:00", "tp"] = 0.009  # chuva de 2023: não pode entrar
    editado.loc["2024-01-01 03:00", "tp"] = 0.0045
    editado.loc["2025-01-01 00:00", "tp"] = 0.003
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    chuva = preparo.preparar_base(copia).set_index("data_hora")["precipitacao_mm"]
    assert chuva.loc[:"2024-01-01 02:00"].tolist() == pytest.approx([1.5, 1.5, 1.5])
    assert chuva.loc["2024-12-31 21:00":].tolist() == pytest.approx([1.0, 1.0, 1.0])
    assert chuva.sum() == pytest.approx(_total_esperado_no_ano(editado["tp"]))


def test_precipitacao_fica_no_mes_em_que_cai(tmp_path, bruto):
    # Chuva das 21h às 00h de 31/01 pertence a janeiro, embora o passo seja 01/02 00h.
    editado = bruto.copy()
    editado["tp"] = 0.0
    editado.loc["2024-02-01 00:00", "tp"] = 0.003
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    chuva = preparo.preparar_base(copia).set_index("data_hora")["precipitacao_mm"]
    mensal = chuva.resample("MS").sum()
    assert mensal.loc["2024-01-01"] == pytest.approx(3.0)
    assert mensal.loc["2024-02-01"] == pytest.approx(0.0)


def test_precipitacao_ausente_nao_vaza_para_vizinhos(base):
    grade = preparo.ler_bruto()
    passos_sem_chuva = grade.index[grade["tp"].isna()]
    assert base["precipitacao_mm_ausente"].sum() == 3 * len(passos_sem_chuva)
    ausentes = base.loc[base["precipitacao_mm_ausente"], "data_hora"]
    assert set((ausentes + pd.Timedelta(hours=1)).dt.ceil("3h")) == set(passos_sem_chuva)


def test_lacuna_longa_de_temperatura_fica_inteira_ausente(base):
    ausente = base["temperatura_c"].isna()
    # 4 passos ausentes = 4 horários + as 2 horas entre cada par = 3 * 4 + 2 horas
    assert ausente.sum() == 3 * 4 + 2
    assert not (ausente & base["temperatura_c_imputado"]).any()


def test_preencher_lacunas_curtas_respeita_o_limite_em_horas():
    indice = pd.date_range("2024-01-01", periods=8, freq="3h")
    valores = [0, np.nan, 6, 9, np.nan, np.nan, np.nan, 21]
    tratada, imputado = preparo.preencher_lacunas_curtas(pd.Series(valores, index=indice, dtype=float), 6, 3)
    assert tratada.iloc[1] == 3
    assert tratada.iloc[4:7].isna().all()
    assert imputado.tolist() == [False, True] + [False] * 6


def test_flags_marcam_horas_fora_da_grade_e_passos_inseridos(base):
    assert base["hora_interpolada"].sum() == len(base) * 2 / 3
    assert base["passo_inserido"].sum() == sum(dados_ficticios.PASSOS_SEM_REGISTRO)


def test_ponto_grade_vazio_nao_vira_passo_inserido(tmp_path, bruto):
    editado = bruto.copy()
    editado["ponto_grade"] = editado["ponto_grade"].astype(object)
    editado.iloc[10, editado.columns.get_loc("ponto_grade")] = None
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    grade = preparo.ler_bruto(copia)
    assert grade["passo_inserido"].sum() == sum(dados_ficticios.PASSOS_SEM_REGISTRO)
    assert not grade.loc[editado.index[10], "passo_inserido"]


def test_marcacoes_de_imputacao_cobrem_lacunas_curtas(tmp_path, bruto, base):
    assert base["temperatura_c_imputado"].sum() > 0
    assert base["ponto_orvalho_c_imputado"].sum() > 0
    assert base.loc[base["temperatura_c_imputado"], "temperatura_c"].notna().all()
    assert base.loc[base["ponto_orvalho_c_imputado"], "ponto_orvalho_c"].notna().all()

    passo_t = _passo_limpo(bruto, 0)
    passo_d = _passo_limpo(bruto, 10)
    editado = bruto.copy()
    editado.loc[passo_t, "t2m"] = np.nan
    editado.loc[passo_d, "d2m"] = np.nan
    copia = tmp_path / ARQUIVO_ERA5.name
    editado.reset_index().to_csv(copia, index=False, date_format="%Y-%m-%d %H:%M")

    editada = preparo.preparar_base(copia).set_index("data_hora")
    for passo, coluna in ((passo_t, "temperatura_c"), (passo_d, "ponto_orvalho_c")):
        janela = pd.date_range(passo - pd.Timedelta(hours=2), passo + pd.Timedelta(hours=2), freq="h")
        assert editada.loc[janela, coluna].notna().all()
        assert editada.loc[janela, f"{coluna}_imputado"].all()
        assert not editada.loc[passo - pd.Timedelta(hours=3), f"{coluna}_imputado"]
        assert not editada.loc[passo + pd.Timedelta(hours=3), f"{coluna}_imputado"]


def test_preparo_e_gerador_salvam_em_caminho_temporario(tmp_path, monkeypatch):
    destino_base = tmp_path / "processed" / "base.csv"
    monkeypatch.setattr(preparo, "ARQUIVO_BASE", destino_base)
    df = preparo.executar()
    assert destino_base.exists()
    lida = pd.read_csv(destino_base)
    assert len(lida) == len(df) == len(indice_horario_anual())
    assert lida.columns.tolist() == preparo.COLUNAS_BASE

    destino_bruto = tmp_path / "raw" / "era5.csv"
    monkeypatch.setattr(dados_ficticios, "ARQUIVO_ERA5", destino_bruto)
    dados_ficticios.salvar()
    assert destino_bruto.read_text(encoding="utf-8") == ARQUIVO_ERA5.read_text(encoding="utf-8")


def test_paineis_renderizam_com_backend_agg(base):
    plt.switch_backend("Agg")
    with plt.rc_context(graficos.ESTILO):
        fig_var = graficos.painel_variaveis(base)
        try:
            assert len(fig_var.axes) == 3
            assert [ax.get_ylabel() for ax in fig_var.axes] == ["°C", "%", "mm"]
        finally:
            plt.close(fig_var)

        fig_falhas = graficos.painel_falhas(base)
        try:
            assert len(fig_falhas.axes) == 1
            assert fig_falhas.axes[0].get_ylabel() == "horas no mês"
            assert len(fig_falhas.axes[0].get_legend().get_texts()) == 5
        finally:
            plt.close(fig_falhas)


def test_graficos_executar_gera_pngs_em_diretorio_temporario(tmp_path, monkeypatch):
    destino_base = tmp_path / "processed" / "base.csv"
    destino_figuras = tmp_path / "figures"
    monkeypatch.setattr(preparo, "ARQUIVO_BASE", destino_base)
    monkeypatch.setattr(graficos, "ARQUIVO_BASE", destino_base)
    monkeypatch.setattr(graficos, "FIGURAS", destino_figuras)

    # Sem base pronta, executar() prepara a base antes de desenhar os painéis.
    graficos.executar()
    assert destino_base.exists()
    for nome in ("painel_mensal_variaveis_processadas.png", "painel_mensal_falhas_era5.png"):
        arquivo = destino_figuras / nome
        assert arquivo.exists()
        assert arquivo.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    # Com a base já existente, executar() reutiliza o CSV sem chamar preparo.executar().
    monkeypatch.setattr(preparo, "executar", lambda: pytest.fail("não deveria reexecutar o preparo"))
    graficos.executar()


def test_cli_rejeita_etapa_invalida_ou_ausente():
    with pytest.raises(SystemExit) as erro_invalida:
        cli.main(["invalida"])
    assert erro_invalida.value.code != 0

    with pytest.raises(SystemExit) as erro_vazia:
        cli.main([])
    assert erro_vazia.value.code != 0


def test_cli_tudo_executa_na_ordem_do_fluxo(monkeypatch):
    chamadas = []

    def registrar(nome):
        return lambda: chamadas.append(nome)

    etapas_falsas = {nome: (registrar(nome), ajuda) for nome, (_, ajuda) in cli.ETAPAS.items()}
    monkeypatch.setattr(cli, "ETAPAS", etapas_falsas)

    cli.main(["tudo"])
    assert chamadas == ["inventariar", "validar", "preparar", "graficos"]

    chamadas.clear()
    cli.main(["validar"])
    assert chamadas == ["validar"]


def test_cli_encaminha_cada_etapa_para_seu_modulo(monkeypatch):
    chamadas = []
    monkeypatch.setattr(dados_ficticios, "salvar", lambda: chamadas.append("gerar-dados"))
    monkeypatch.setattr(inspecao, "executar_inventario", lambda: chamadas.append("inventariar"))
    monkeypatch.setattr(inspecao, "executar_validacao", lambda: chamadas.append("validar"))
    monkeypatch.setattr(preparo, "executar", lambda: chamadas.append("preparar"))
    monkeypatch.setattr(graficos, "executar", lambda: chamadas.append("graficos"))

    for etapa in cli.ETAPAS:
        cli.main([etapa])

    assert chamadas == list(cli.ETAPAS)
