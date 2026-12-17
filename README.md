# Case Soul · Enefit: prever a energia de quem tem painel solar

Case técnico da Soul Technology, sobre a competição
[Enefit – Predict Energy Behavior of Prosumers](https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers).

## O problema

Todo dia, às 11h, a distribuidora precisa decidir quanta energia comprar ou vender para cada hora de amanhã. Para os
clientes com painel solar isso é difícil: numa hora eles puxam da rede, em outra devolvem. Quando a previsão erra, ela
acerta a diferença depois, e paga pelo desbalanço.

**O que o projeto prevê:** quanto esses clientes vão consumir e produzir, hora a hora. A diferença entre os dois diz se vai
faltar ou sobrar energia.

| Sobre dinheiro | Está na base? | Para que serve aqui |
|---|---|---|
| Preço da bolsa, na véspera | Sim (`electricity_prices.csv`) | Dar valor em euros à energia prevista errado. Testado na previsão do consumo, quase não ajudou |
| Preço do desbalanço | Não | Seria preciso para calcular o custo real do erro. Não entra na previsão |

**Regra que guia tudo:** a previsão é feita às 11h de hoje, para o dia de amanhã.
Só entra no modelo o que já existia nessa hora.

## Situação

Em andamento. Hoje o projeto lê as bases e aplica os tratamentos decididos.
A linha de base copia dias que já passaram, e cada perfil copia os dias que mais se parecem com ele: o consumo das casas usa os 3 dias mais perto;
o das empresas, os 3 do mesmo tipo (útil ou descanso); a produção das casas, os 7 mais perto; a das empresas, os 4 do mesmo tipo.
Ela erra 56,1 em média no ano de teste.
São dois modelos (LightGBM). Juntos erram 42,0 contra 56,1 da linha de base: 30,9 contra 49,2 na produção e 53,2 contra 63,0 no
consumo. Ganham da linha de base nos doze meses do ano de teste.
O próximo passo já está medido: com as ideias do 1º lugar do Kaggle (muitas colunas de passado, dois alvos e uma rede neural
junto), o erro cai para 38,1. Ele ainda não entra no que roda, que continua simples e fácil de explicar.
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

Só para repetir os estudos da rede neural, que são opcionais e demoram de 1 a 2 horas:

```
pip install -r requirements-rede.txt
python scripts/investigacoes/rede_neural.py
python scripts/investigacoes/ideias_do_primeiro_lugar.py
```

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
