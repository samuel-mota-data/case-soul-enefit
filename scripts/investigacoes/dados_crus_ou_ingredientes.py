"""Valeu a pena entender os dados, ou bastava jogar tudo no LightGBM?

Compara o mesmo LightGBM com as colunas como vieram e com os ingredientes que saíram da análise:
produção por kW, dia de descanso, neve das 96 horas, rendimento dos 14 dias e horas de luz.
"""
import sys
from pathlib import Path

import lightgbm as lgb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lightgbm_producao import COM_CEU  # noqa: E402
from periodos_do_ano import INICIO_DO_TESTE, tabela  # noqa: E402

from enefit import arvores  # noqa: E402

CRUAS = [
    "county", "is_business", "product_type", "installed_capacity", "eic_count", "hora", "mes", "dia_da_semana",
    "temperature", "dewpoint", "cloudcover_high", "cloudcover_low", "cloudcover_mid", "cloudcover_total",
    "10_metre_u_wind_component", "10_metre_v_wind_component", "direct_solar_radiation",
    "surface_solar_radiation_downwards", "snowfall", "total_precipitation",
]
DESCOBERTAS = ["dia_de_descanso", "neve", "rendimento_14d", "luz"]


def prever_total(treino, teste, colunas):
    """Sem dividir pela potência: o modelo prevê a produção total do grupo."""
    modelo = lgb.train(arvores.PADRAO, lgb.Dataset(treino[colunas], treino.target), num_boost_round=200)
    return pd.Series(modelo.predict(teste[colunas]), index=teste.index).clip(lower=0)


def por_kw(colunas):
    return lambda a, b: arvores.prever(arvores.treinar(a, colunas), b)


def main():
    d, _ = tabela()
    d["dia_da_semana"] = d.datetime.dt.day_of_week
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses = [m for m in sorted(escolha.ym.unique()) if m >= "2021-12"]
    testes = {
        "tudo cru, produção total": lambda a, b: prever_total(a, b, CRUAS),
        "tudo cru, por kW": por_kw(CRUAS),
        "cru + só a memória, por kW": por_kw([*CRUAS, "rendimento_14d"]),
        "cru + descobertas, por kW": por_kw([*CRUAS, *DESCOBERTAS]),
        "só os ingredientes escolhidos": por_kw(COM_CEU),
    }
    for nome, prever in testes.items():
        mes_a_mes = pd.concat([prever(escolha[escolha.ym < m], escolha[escolha.ym == m]) for m in meses])
        erros = [(d.target[p.index] - p).abs() for p in (mes_a_mes, prever(escolha, teste))]
        frio = erros[1][d.ym[erros[1].index].str[-2:].isin(["12", "01", "02"])]
        print(f"{nome:32s} escolha {erros[0].mean():.2f} | teste {erros[1].mean():.2f} | teste dez-fev {frio.mean():.2f}", flush=True)


if __name__ == "__main__":
    main()
