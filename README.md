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

**Painel no ar:** https://enefit.simia.digital (só leitura, com os dados públicos da Enefit).

Roda num servidor, com Docker. Em outra máquina, `docker compose up` treina na primeira vez e abre o mesmo painel.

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
| Horas devolvendo energia que foram avisadas | 77,9% | **88,3%** |
| Avisos que estavam certos | 80,4% | **93,1%** |
| Energia prevista errado no ano, ao preço da bolsa na hora | € 7,2 milhões | **€ 4,0 milhões** |

- **Correção de erros seguidos:** o valor real chega com dois dias de atraso. Se a previsão das empresas errou dois dias seguidos para
  o mesmo lado, a próxima desconta metade desse erro. No ano de teste, o erro do saldo vai de 2,83 para 2,76; na volta das
  festas de fim de ano, de 4,9 para 3,0.
- **Faixa de confiança:** promete 80% das horas dentro dela; no ano de teste, entregou 81,1%.
- **Alarme:** acende quando, na média dos 7 dias já conhecidos, o modelo erra mais que a linha de base. Acendeu em 12 de
  359 dias, dez deles seguidos, em dezembro. O [diário](DIARIO.md) conta o que aconteceu.
- **Próxima etapa, já medida:** com umas 90 colunas de passado a mais e um segundo alvo (a mudança em relação a 2 dias
  antes), o erro cai para 38,1. Ainda não entra no que roda.

Números: `scripts/medir_tudo.py`, `scripts/simular_ao_vivo.py` e, em `scripts/investigacoes/`, `comprar_ou_vender.py` e
`erros_seguidos.py`.

## Diário de bordo, por base

Resumo do [DIARIO.md](DIARIO.md), que tem cada teste e o script que o reproduz. O uso de IA está em [agentes/](agentes/README.md).

| Base | O que encontrei | O que fiz | O que aprendi |
|---|---|---|---|
| Consumo e produção (`train.csv`) | 528 horas vazias, todas às 3h dos dias de troca do horário de verão | Tirei: essa hora não existe na primavera e se repete no outono | No descanso, as casas consomem mais e as empresas, menos; no feriado, as empresas caem 31%. As 69 unidades são 31 de casas e 38 de empresas |
| Clientes (`client.csv`) | A potência instalada dobrou: de 71 para 148 MW | Passei a prever por kW, e não o total | Por kW, o erro do modelo da produção cai de 32,4 para 23,6 (média das seis rodadas). O cadastro chega com 2 dias de atraso: pesa pouco no ano, mas clientes novos ainda causam erro |
| Preço da luz (`electricity_prices.csv`) | Pico de 4.000 €/MWh em 17/08/2022, e o relógio 1 hora atrás | Mantive o pico, que é real, e somei 1 hora na leitura | No pico, as casas no contrato Spot consumiram 44% menos; as de preço fixo, 11%. Na previsão, o preço quase não mudou o erro e ficou de fora |
| Preço do gás (`gas_prices.csv`) | Anda junto com o preço da luz | Testei na previsão do consumo | Piorou o erro, mesmo tratado; ficou de fora |
| Previsão do tempo (`forecast_weather.csv`) | 63 dos 112 pontos sem condado, e radiação negativa em 1,2% das linhas | Usei só os 49 pontos com condado; o condado 12, sem local, recebe a média do país | Mesmo com o tempo perfeito, o erro do saldo cairia só 6% no ano; no pior dia, 43% |
| Tempo medido (`historical_weather.csv`) | No inverno, o sol medido chega 1 hora depois da produção | Registrei e usei o tempo medido só para a neve das últimas 96 horas | Corrigir o relógio não muda o modelo (erro de 30,44 contra 30,45) |
| Pontos e condados (`weather_station_to_county_mapping.csv`, `county_id_to_name_map.json`) | Pontos sem condado no mar, na Rússia e na Letônia | Testei se havia sinal de painel no mar | O sol do próprio condado explica melhor a produção em 13 dos 15 condados e empata em 2 |

## Como rodar do zero

Precisa do [Docker Desktop](https://www.docker.com/products/docker-desktop/) e dos dados, que não vão no repositório
([dados/LEIA-ME.md](dados/LEIA-ME.md) explica como baixar).

1. Coloque o zip da base em `dados/` e extraia as bases:
   ```
   docker compose run --rm treinar python scripts/preparar_dados.py dados/predict-energy-behavior-of-prosumers.zip
   ```
2. Suba tudo:
   ```
   docker compose up
   ```
   Na primeira vez, o modelo é treinado (43 minutos num computador de 4 núcleos e 16 GB, sem placa de vídeo) e fica em
   `modelos/`. Depois, o painel abre em **http://localhost:8000**.
3. A previsão de um dia, em arquivo (o job diário):
   ```
   docker compose run --rm painel python -m enefit.servico prever 2023-05-10
   ```
   Grava em `saidas/` a previsão de cada unidade e hora, e o saldo com a faixa de confiança.

Para treinar de novo: `docker compose run --rm treinar python -m enefit.servico treinar --forcar`.

## O painel

A base é histórica, então o painel repete o ano de teste (junho de 2022 a maio de 2023) como se fosse ao vivo. O modelo
treinou só com o que veio antes. Para cada dia: o saldo previsto hora a hora (comprar ou vender), a faixa de confiança, o
que aconteceu e a linha de base. Embaixo, o erro de cada dia do ano. Os mesmos dados saem em JSON em `/api/dias` e
`/api/dia?d=2023-05-10`.

## Para desenvolver, sem Docker

Para rodar os testes e os estudos. Testado no Python 3.14.

```
python -m venv .venv
.venv\Scripts\activate             (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python scripts/preparar_dados.py "caminho/do/predict-energy-behavior-of-prosumers.zip"
pytest
python scripts/medir_tudo.py        # refaz os números do README; leva uns 40 minutos
```

O serviço também roda direto, com `PYTHONPATH=src`: `python -m enefit.servico treinar` e depois
`python -m enefit.servico painel`. Os estudos que levaram às escolhas ficam em `scripts/investigacoes/`; alguns levam de
1 a 2 horas, como `rede_neural.py`, `tamanho_da_rede.py` e `triagem_de_modelos.py`.

## Onde está cada coisa

| Pasta | O que tem |
|---|---|
| [DIARIO.md](DIARIO.md) | Hipóteses, o que descobrimos e o que mudou |
| `src/enefit/` | Leitura das bases, tratamentos, linha de base, modelo e o serviço (`servico.py`, `painel.html`) |
| `Dockerfile`, `docker-compose.yml` | O serviço rodando fora da máquina de quem desenvolveu |
| `scripts/` | Preparar os dados e as investigações |
| `tests/` | Conferem os tratamentos e provam que não há vazamento |
| `agentes/` | Como a IA foi usada: configuração, pedidos e o registro de cada decisão |

## Limitações conhecidas

- A base não diz onde os painéis ficam, só o condado.
- O condado 12 ("UNKNOWN") não tem localização. Usa o tempo médio do país, que explica pouco a produção dele.
- A base só tem clientes com painel solar. O saldo (comprar ou vender) vale para esse grupo, não para todos os clientes.
- O preço do desbalanço não está na base. Os valores em euros usam o preço da bolsa na hora.
- Os euros são uma ordem de grandeza (energia prevista errado vezes o preço da bolsa), não a economia real: o custo real
  usa o preço do desbalanço.
- A faixa de confiança entregou 81,1% no ano de teste, mas varia com o mês: dezembro ficou em 72% e março em 73%.
- Na volta das festas de fim de ano, o modelo prevê pouco consumo das empresas, porque a memória ainda tem os dias parados. A
  correção reduz o erro, mas só a partir do quarto dia. Uma memória que pula esses dias já foi testada no LightGBM (27% menos
  erro de 2 a 15 de janeiro, na média dos dois invernos) e ainda não entrou no modelo em uso.
- O consumo das empresas concentra o erro: as unidades 5 e 48 fazem um terço do erro do consumo das empresas.
- O cadastro de clientes chega com 2 dias de atraso. Quando entram muitos clientes de uma vez, o modelo erra até aprender.
- As seis rodadas vão de dezembro a maio. Sem a mesma época do ano no treino, o erro sobe 3%.
- O treino completo leva 43 minutos num computador de 4 núcleos, sem placa de vídeo.
- No servidor, testei no Docker a montagem da imagem, a previsão de um dia e o painel. O modelo foi treinado na máquina de
  desenvolvimento e copiado para lá; o treino dentro do Docker ainda não foi medido.
