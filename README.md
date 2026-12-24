# 🌫️ Dá pra sair hoje?

**Qualidade do ar e fumaça nos 52 municípios de Rondônia, com a resposta em linguagem simples.** Dados abertos, sem servidor, atualizados a cada 3 horas.

[![Tests](https://github.com/gabcrrstt/da-pra-sair-hoje/actions/workflows/tests.yml/badge.svg)](https://github.com/gabcrrstt/da-pra-sair-hoje/actions/workflows/tests.yml)
[![Update](https://github.com/gabcrrstt/da-pra-sair-hoje/actions/workflows/update.yml/badge.svg)](https://github.com/gabcrrstt/da-pra-sair-hoje/actions/workflows/update.yml)
![Python](https://img.shields.io/badge/python-3.12-2dd4bf)
![JS](https://img.shields.io/badge/site-HTML%20%2B%20JS%20puro-a78bfa)
![License](https://img.shields.io/badge/license-MIT-f5c069)

**🔗 Demo: <https://gabcrrstt.github.io/da-pra-sair-hoje/>**

| Celular | Desktop |
|---|---|
| <img src="docs/screenshot-mobile.png" width="260"> | <img src="docs/screenshot-desktop.png" width="560"> |

## 📌 Sobre

Na seca, a fumaça das queimadas deixa o ar de Rondônia ruim por semanas, e a pergunta de quem tem asma, filhos pequenos ou pais idosos é prática: *dá pra sair hoje?* Os dados existem (modelo CAMS, satélites do INPE), mas estão em formatos que ninguém abre no celular. Este projeto junta as duas fontes e responde por município, com orientação para todos e para grupos sensíveis.

Projeto relacionado: [Alerta de Queimadas](https://gabcrrstt.github.io/alerta-queimadas/), que prevê focos de queimada em Porto Velho.

## ✨ Funcionalidades

- Seletor com os 52 municípios (padrão Porto Velho; a escolha fica salva no navegador).
- Cartão de resposta grande, com nível, PM2,5 médio do dia, valor atual, pico e focos de calor num raio de 50 km.
- Orientações por nível para todos e para grupos sensíveis (asma, crianças, idosos, gestantes), aviso de saúde e links oficiais.
- Previsão de hoje + 3 dias (média diária e barras por hora).
- Mapa de Rondônia (Leaflet, base Esri Dark Gray, contornos do IBGE) colorido pelo nível de hoje, com os focos das últimas 24 h.
- Histórico recente de médias diárias, que cresce a cada dia (até 30 dias publicados).
- Se uma fonte cair, o site mantém o último dado bom dela e mostra "atualizado em ..." com a hora real; passando de 9 h sem atualizar, aparece um aviso.

## 📏 Qual padrão usamos

**Resolução CONAMA nº 506/2024**, que revogou a 491/2018. Para PM2,5 em 24 h: PI-1 60, PI-2 50 (em vigor desde 1/1/2025), PI-3 37, PI-4 25 e PF 15 µg/m³, com o PF igual à diretriz da OMS 2021. Os valores foram conferidos na [tabela do relatório do LCQAr/UFSC](https://arquivos.lcqar.ufsc.br/br-airquality-report/chpt02/sec02_6.html).

Os cinco níveis do site são uma leitura simplificada, **não o IQAr oficial**:

| Nível | PM2,5 (média 24 h) | Resposta |
|---|---|---|
| Boa | ≤ 15 (dentro da diretriz OMS 2021) | Dá, pode sair! |
| Moderada | 15 a 25 | Dá, com atenção. |
| Ruim | 25 a 37 | Dá, mas evite esforço. |
| Muito ruim | 37 a 50 | Melhor ficar em casa. |
| Péssima | > 50 (acima do PI-2 vigente) | Não dá, evite sair. |

A posição frente às metas da OMS 2021 (diretriz 15; intermediárias 75, 50, 37,5 e 25) aparece no cartão. O nível usa a média do dia local (horas já modeladas + previsão). O número de focos de calor **não** altera o nível, só gera um aviso de fumaça.

## 🏗 Arquitetura

```mermaid
flowchart LR
  A[Open-Meteo Air Quality<br/>CAMS, PM2,5/PM10] --> B[dapra.build]
  C[INPE focos diários<br/>CSV, Rondônia] --> B
  D[data/municipios.csv<br/>IBGE + Wikidata] --> B
  B --> E[docs/data/*.json<br/>+ data/history.csv]
  E --> F[GitHub Pages<br/>HTML + Leaflet]
  G[GitHub Actions<br/>a cada 3 h] --> B
```

O workflow `update.yml` roda `python -m dapra.build`, commita os JSONs e publica `docs/` com `actions/deploy-pages`. Não há servidor.

## 🛠 Tecnologias

Python 3.12 (`requests`), pytest, ruff, GitHub Actions + Pages, HTML/CSS/JS sem framework, Leaflet 1.9.

## 📡 Fontes e licenças

- [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) com dados do CAMS (Copernicus), CC BY 4.0. Quatro chamadas por rodada (lotes de 13 coordenadas), pausa de 2 s e `User-Agent` identificando o repositório. O modelo global tem resolução grosseira (cerca de 40 km).
- [INPE / BDQueimadas](https://terrabrasilis.dpi.inpe.br/queimadas/portal/): CSV diário `focos_diario_br_YYYYMMDD.csv`, filtrado por `RONDÔNIA`, últimas 24 h (arquivos de ontem e hoje em UTC).
- [IBGE](https://servicodados.ibge.gov.br/api/docs): lista de municípios (API de localidades) e contornos (API de malhas v3).
- [Wikidata](https://www.wikidata.org/) (CC0): coordenadas das sedes. O centróide do polígono seria impreciso em municípios enormes (o de Porto Velho fica a ~60 km da cidade), então só serve de reserva. `tools/build_municipios.py` gerou `data/municipios.csv` uma vez.
- Mapa base: Esri Dark Gray Canvas.

## ▶ Como rodar

```bash
git clone https://github.com/gabcrrstt/da-pra-sair-hoje && cd da-pra-sair-hoje
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
python -m dapra.build                 # baixa as fontes e escreve docs/data/*.json
python -m http.server 8000 --bind 127.0.0.1 --directory docs   # abra http://127.0.0.1:8000
```

Para refazer a lista de municípios: `python tools/build_municipios.py`.

## 🧪 Testes

```bash
ruff check . && pytest -q     # 29 testes
```

Cobrem os limites de cada nível, a posição frente à OMS, o parsing da Open-Meteo e do CSV do INPE (fixtures reais pequenas em `tests/fixtures/`), médias diárias, distância e raio, acúmulo do histórico, a reutilização do último dado quando uma fonte cai e a integridade do CSV de municípios. O JavaScript do site não tem testes automatizados.

## 📂 Estrutura

```
src/dapra/         classify.py openmeteo.py inpe.py build.py
tools/             build_municipios.py
data/              municipios.csv, history.csv
docs/              site (index.html, app.js, style.css) + data/*.json gerados
tests/             testes e fixtures
.github/workflows  tests.yml (lint + testes), update.yml (a cada 3 h)
```

## ⚠️ Aviso de saúde

Informação geral, baseada em modelo e em satélite. Não substitui orientação médica nem estações de medição oficiais. Perto de queimadas locais o modelo pode subestimar a fumaça. Em caso de falta de ar, chiado, dor no peito ou tontura, procure atendimento. Links: [Ministério da Saúde](https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/q/queimadas), [OMS 2021](https://www.who.int/publications/i/item/9789240034228), [CONAMA 506/2024](https://conama.mma.gov.br/index.php?id=756&option=com_sisconama&view=atonormativo).

## 🗺 Próximos passos

- Integrar estações de medição reais (ex.: sensores de baixo custo) para corrigir o modelo.
- Ajustar a resposta pelo número de focos e pela direção do vento.
- Testes automatizados do front-end e opção de idioma em inglês.
- Alertas por e-mail ou mensagem quando o nível piorar.

## 👩‍💻 Autora

**Gabrielly Cristine**, Porto Velho (RO). [Portfólio](https://gabcrrstt.github.io/) · [GitHub](https://github.com/gabcrrstt)

<details>
<summary>🇬🇧 English summary</summary>

**Is it OK to go out today?** Air quality (PM2.5 from CAMS via Open-Meteo) and last-24h fire hotspots (INPE) for all 52 municipalities of Rondônia, Brazil, with plain-language advice for everyone and for sensitive groups. Levels follow Brazil's CONAMA Resolution 506/2024 (24 h PM2.5: 60/50/37/25/15 µg/m³, PF = WHO 2021 guideline) in a simplified 5-level reading, plus the WHO 2021 position. Static site (Leaflet map, 3-day forecast, history) rebuilt every 3 hours by GitHub Actions and served on GitHub Pages. Not medical advice.

</details>

## 📄 Licença

MIT. Veja [LICENSE](LICENSE).
