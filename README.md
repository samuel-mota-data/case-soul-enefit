# Case Soul · Enefit: prever a energia de quem tem painel solar

Case técnico da Soul Technology, sobre a competição
[Enefit – Predict Energy Behavior of Prosumers](https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers).

**Pergunta:** quanto os clientes com painel solar vão consumir e produzir amanhã, hora a hora?

**Regra que guia tudo:** a previsão é feita às 11h de hoje, para o dia de amanhã.
Só entra no modelo o que já existia nessa hora.

## Situação

Em andamento. Hoje o projeto lê as bases e aplica os tratamentos decididos.
A linha de base copia o último dia conhecido do mesmo tipo e erra 62,7 em média no ano de teste.
São dois modelos (LightGBM). Juntos erram 42,1 contra 62,7 da linha de base: 30,9 contra 55,6 na produção e 53,2 contra 69,7 no
consumo. Ganham da linha de base nos doze meses do ano de teste.
Ainda não há painel.

## Como rodar do zero

Testado no Python 3.14.

```
python -m venv .venv
.venv\Scripts\activate          (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python scripts/preparar_dados.py "caminho/do/predict-energy-behavior-of-prosumers.zip"
pytest
python scripts/medir_linha_de_base.py
python scripts/medir_modelo_producao.py
python scripts/medir_tudo.py  # produção e consumo juntos; leva uns 15 minutos
python scripts/simular_ao_vivo.py  # previsão, faixa de confiança e erro, dia a dia
```

O zip vem do Kaggle (ver [dados/LEIA-ME.md](dados/LEIA-ME.md)).

## Onde está cada coisa

| Pasta | O que tem |
|---|---|
| [DIARIO.md](DIARIO.md) | Hipóteses, o que descobrimos e o que mudou |
| `src/enefit/` | Leitura das bases, tratamentos, linha de base e modelo |
| `scripts/` | Preparar os dados e as investigações |
| `tests/` | Conferem os tratamentos e provam que não há vazamento |
| `agentes/` | Como a IA foi usada |

## Limitações conhecidas

- A base não diz onde os painéis ficam, só o condado.
- O condado 12 ("UNKNOWN") não tem localização. Usa o tempo médio do país, que explica pouco a produção dele.
- A base só tem clientes com painel solar. O saldo (comprar ou vender) vale para esse grupo, não para todos os clientes.
- O preço do desbalanço não está na base. Os valores em euros usam o preço da bolsa na hora.
