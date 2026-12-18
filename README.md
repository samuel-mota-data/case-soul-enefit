# Case Soul · Enefit: prever a energia de quem tem painel solar

Case técnico da Soul Technology. Os dados são da Enefit, empresa de energia da Estônia, e estão públicos em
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

Roda de ponta a ponta: treino, previsão do dia e painel, com `docker compose up`.

**Modelo em uso:** a média de um LightGBM com uma rede neural GRU (3 cópias, com sementes diferentes), um conjunto para a
produção e outro para o consumo. O LightGBM sozinho treina em 1 minuto; o conjunto, em 43. A previsão sai uma vez por dia e
o treino se repete uma vez por mês, então o tempo de treino não pesa, e fica o que menos erra.

**Linha de base:** repete dias que já passaram. Consumo das casas: os 3 dias mais perto. Consumo das empresas: os 3 do mesmo
tipo (útil ou descanso). Produção das casas: os 7 mais perto. Produção das empresas: os 4 do mesmo tipo.

**Ano de teste** (junho de 2022 a maio de 2023; o modelo treinou só com o que veio antes). Erro médio por unidade e hora, em kWh:

| | Linha de base | LightGBM sozinho | LightGBM + GRU (em uso) |
|---|---|---|---|
| Produção | 49,2 | 30,9 | **29,0** |
| Consumo | 63,0 | 53,2 | **51,2** |
| Juntos | 56,1 | 42,0 | **40,1** (28% menos que a linha de base) |

O modelo em uso ganha da linha de base nos doze meses.

**Para decidir comprar ou vender** (todos os clientes somados: consumo menos produção):

| | Linha de base | Modelo em uso |
|---|---|---|
| Erro do saldo, MWh por hora | 5,2 | **2,8** |
| Horas devolvendo energia que foram avisadas | 77,9% | **88,1%** |
| Avisos que estavam certos | 80,4% | **92,9%** |
| Energia prevista errado no ano, ao preço da bolsa na hora | € 7,2 milhões | **€ 4,0 milhões** |

- **Faixa de confiança:** promete 80% das horas dentro dela; no ano de teste, entregou 77,6%.
- **Alarme:** acende quando, na média dos 7 dias já conhecidos, o modelo erra mais que a linha de base. Acendeu em 12 de
  359 dias.
- **Próxima etapa, já medida:** com umas 90 colunas de passado a mais e um segundo alvo (a mudança em relação a 2 dias
  antes), o erro cai para 38,1. Ainda não entra no que roda.

Números: `scripts/medir_tudo.py`, `scripts/simular_ao_vivo.py` e `scripts/investigacoes/comprar_ou_vender.py`.

## Como rodar do zero, com Docker

Precisa do [Docker Desktop](https://www.docker.com/products/docker-desktop/) e dos dados (não vão no repositório; ver
[dados/LEIA-ME.md](dados/LEIA-ME.md)).

1. Baixe o zip da base e coloque em `dados/`.
2. Extraia as bases, já dentro do contêiner:
   ```
   docker compose run --rm treinar python scripts/preparar_dados.py dados/predict-energy-behavior-of-prosumers.zip
   ```
3. Suba tudo:
   ```
   docker compose up
   ```
   Na primeira vez, o serviço `treinar` monta as tabelas e treina o LightGBM e as três redes GRU, nos dois lados
   (43 minutos num computador de 4 núcleos e 16 GB, sem placa de vídeo). O modelo fica em `modelos/`; nas próximas vezes, ele só confere que existe.
   Depois, o `painel` abre em **http://localhost:8000**.
4. A previsão de um dia, em arquivo (o job do dia):
   ```
   docker compose run --rm painel python -m enefit.servico prever 2023-05-10
   ```
   Grava em `saidas/` a previsão de cada unidade e hora e o saldo com a faixa de confiança.

**O que o painel mostra:** a base é histórica, então o painel repete o ano de junho de 2022 a maio de 2023 como se fosse
ao vivo. O modelo treinou só com o que veio antes. Para cada dia: o saldo previsto hora a hora (comprar ou vender), a faixa
de confiança, o que aconteceu e a linha de base. Embaixo, o erro de cada dia do ano. As mesmas informações saem em JSON em
`/api/dias` e `/api/dia?d=2023-05-10`.

Para treinar de novo: `docker compose run --rm treinar python -m enefit.servico treinar --forcar`.

## Como rodar do zero, sem Docker

Testado no Python 3.14.

```
python -m venv .venv
.venv\Scripts\activate          (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python scripts/preparar_dados.py "caminho/do/predict-energy-behavior-of-prosumers.zip"
pytest
python scripts/medir_linha_de_base.py
python scripts/medir_tudo.py       # o modelo em uso no ano de teste; leva uns 40 minutos
python scripts/simular_ao_vivo.py  # previsão, faixa de confiança e erro, dia a dia
set PYTHONPATH=src                 (Linux/Mac: export PYTHONPATH=src)
python -m enefit.servico treinar
python -m enefit.servico painel
```

Os estudos que levaram às escolhas ficam em `scripts/investigacoes/`. Alguns demoram de 1 a 2 horas, como
`rede_neural.py`, `tamanho_da_rede.py` e `triagem_de_modelos.py`.

## Onde está cada coisa

| Pasta | O que tem |
|---|---|
| [DIARIO.md](DIARIO.md) | Hipóteses, o que descobrimos e o que mudou |
| `src/enefit/` | Leitura das bases, tratamentos, linha de base, modelo e o serviço (`servico.py`, `painel.html`) |
| `Dockerfile`, `docker-compose.yml` | O serviço rodando fora da máquina de quem desenvolveu |
| `scripts/` | Preparar os dados e as investigações |
| `tests/` | Conferem os tratamentos e provam que não há vazamento |
| `agentes/` | Como a IA foi usada |

## Limitações conhecidas

- A base não diz onde os painéis ficam, só o condado.
- O condado 12 ("UNKNOWN") não tem localização. Usa o tempo médio do país, que explica pouco a produção dele.
- A base só tem clientes com painel solar. O saldo (comprar ou vender) vale para esse grupo, não para todos os clientes.
- O preço do desbalanço não está na base. Os valores em euros usam o preço da bolsa na hora.
