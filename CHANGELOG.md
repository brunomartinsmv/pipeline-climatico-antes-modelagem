# Changelog

Todas as mudanças notáveis deste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Added
- Checagens de faixas físicas em `inspecao.validar()` para `t2m` e `d2m` (173,15 K a 333,15 K) e `tp` negativo, relatadas como contagens.
- Coluna booleana `umidade_relativa_pct_limitada` na base processada para marcar horas em que a umidade relativa derivada foi ajustada ao intervalo de 0 a 100 %.
- Testes para CLI (`__main__.py`), painéis (`graficos.py` com backend `Agg`), umidade relativa, marcações de imputação, faixas físicas e sincronia entre `requirements.txt` e `pyproject.toml`.
- Job no CI para instalar por `requirements.txt`, executar o notebook com `nbconvert` fora do repositório e verificar que as figuras versionadas não divergiram.

## [0.2.0] - 2026-11-18

Preparação para a cópia pública.

### Added
- Pacote `pipeline_climatico` com uma etapa por módulo e comando único `python -m pipeline_climatico <etapa>`.
- Gerador determinístico do CSV fictício e guia dos dados em `data/README.md`.
- Ponto de orvalho (`d2m`) no dado bruto e umidade relativa derivada pela fórmula de Magnus.
- Testes de validação, unidades, conservação da chuva, regra de lacunas, marcações e correspondência entre gerador e CSV.
- Auditoria da cópia pública (`scripts/auditar_publicacao.py`) e CI com lint, testes e execução do pipeline.
- `LICENSE` (CC BY 4.0), `LICENSE-CODE` (MIT), `CONTRIBUTING.md`, `CITATION.cff`, `AGENTS.md` e `pyproject.toml`.

### Changed
- O exemplo passou a usar uma única fonte, o ERA5 fictício, com os nomes curtos do Copernicus (`valid_time`, `t2m`, `d2m`, `tp`) e as falhas antes atribuídas à estação.
- O acumulado de chuva segue a convenção dos produtos de 3 h do ERA5: cobre as 3 horas que terminam em `valid_time`. O arquivo inclui o passo de 01/01/2025 00h para fechar o ano. A documentação explica que, no ERA5 horário, a janela é de 1 hora.
- Na base processada, a chuva fica no horário em que a hora começa, para que somas por mês e por ano não levem a última hora ao período seguinte.
- A validação compara os horários com a grade de 3 h de 2024 e acusa os que estão fora dela.
- Notebook reescrito sobre as funções do pacote, com a demonstração do erro de interpolar acumulados.
- Documentação revisada com acentuação e com a distinção entre grandezas instantâneas e acumuladas.
- `graficos.py` não altera mais o backend nem o estilo global do matplotlib ao ser importado.

### Fixed
- A chuva de 3 h era interpolada linearmente para 1 h, o que triplicava o total anual. Agora o acumulado é repartido entre as 3 horas e o total é preservado.
- Chuva ausente era interpolada e o restante trocado por zero. Agora fica ausente e marcada.
- Lacunas maiores que 6 h eram preenchidas parcialmente. Agora ficam inteiras como ausentes.
- As últimas horas do ano eram extrapoladas repetindo o último valor. Agora ficam entre dois passos reais.
- `passo_inserido` marcava como inserido qualquer horário com `ponto_grade` vazio. Agora marca só os horários ausentes do arquivo.

### Removed
- Série fictícia de estação meteorológica.
- Scripts numerados, substituídos pelo comando do pacote.
- Pasta `src/` vazia, `data/interim/` sem uso e rascunhos de postagem.

## [0.1.0] - 2026-04-24

### Added
- Estrutura didática inicial com dados fictícios de estação meteorológica e de reanálise, scripts de inventário, validação, preparo e gráficos, notebook e documentação metodológica.
