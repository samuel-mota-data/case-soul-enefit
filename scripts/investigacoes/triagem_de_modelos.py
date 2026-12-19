"""Largada: rodar as famílias conhecidas com todas as colunas, antes de escolher uma.

Ideia de 17/12/2026: não partir de um modelo, e sim de uma corrida. Todos recebem as mesmas colunas, inclusive
as que talvez não sirvam, e prevêem a mesma coisa: produção por kW, e consumo em relação ao nível dos últimos 7 dias.
Seis rodadas (dez/2021 a mai/2022), sempre treinando só com o passado. `python triagem_de_modelos.py 5` usa 1 em cada 5 dias
do treino, para ver se uma amostra já daria a mesma ordem.

As famílias: regressão linear, vizinhos mais próximos, uma árvore, floresta aleatória, boosting e duas redes neurais.
Uma árvore, floresta e boosting saem da mesma biblioteca (LightGBM), para a diferença ser do método e não do programa.
As duas primeiras dividem pelo erro ao quadrado, como é o costume. Pelo erro absoluto elas saíam muito mal na produção:
a mediana de metade das horas é zero (noite), e a árvore só separava dia de noite.
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from comparar_tecnicas import regressao  # noqa: E402

from enefit import arvores, previsao, rede  # noqa: E402

MESES = pd.period_range("2021-12", "2022-05", freq="M")
TEMPO = [
    "temperature", "dewpoint", "cloudcover_high", "cloudcover_low", "cloudcover_mid", "cloudcover_total",
    "10_metre_u_wind_component", "10_metre_v_wind_component", "direct_solar_radiation",
    "surface_solar_radiation_downwards", "snowfall", "total_precipitation", "neve_96h",
]
CADASTRO = ["prediction_unit_id", "county", "is_business", "product_type", "installed_capacity", "eic_count"]
CALENDARIO = ["hora", "mes", "dia_semana", "dia_de_descanso", "luz"]
PASSADO = {0: ["rendimento_14d"], 1: ["ritmo", "mudou_frio", "mudou_sol"]}


def vizinhos(treino, teste, colunas, escala, k=50):
    """Procura as 50 horas mais parecidas do passado, na mesma hora e no mesmo tipo de cliente, e tira a mediana."""
    numeros = [c for c in colunas if c not in ("hora", "is_business", "prediction_unit_id", "county", "product_type")]
    media, desvio = treino[numeros].mean(), treino[numeros].std().replace(0, 1)
    partes = []
    grupos = dict(list(treino.groupby(["hora", "is_business"])))
    for chave, b in teste.groupby(["hora", "is_business"]):
        a = grupos[chave]
        _, perto = cKDTree(((a[numeros] - media) / desvio).fillna(0).to_numpy()).query(((b[numeros] - media) / desvio).fillna(0).to_numpy(), k=min(k, len(a)), workers=-1)
        relativo = (a.target / a[escala]).to_numpy()[perto]
        partes.append(pd.Series(np.median(relativo, axis=1) * b[escala].to_numpy(), index=b.index))
    return pd.concat(partes).reindex(teste.index)


def do_lightgbm(n, **opcoes):
    return lambda a, b, c, e: arvores.prever(arvores.treinar(a, c, e, arvores=n, **opcoes), b, e)


FAMILIAS = {
    "regressão linear": regressao,
    "vizinhos mais próximos": vizinhos,
    "uma árvore": do_lightgbm(1, objective="regression", learning_rate=1.0, num_leaves=255, min_data_in_leaf=50),
    "floresta aleatória": do_lightgbm(200, objective="regression", boosting="rf", num_leaves=1023, min_data_in_leaf=20, bagging_fraction=0.63, bagging_freq=1, feature_fraction=0.5),
    "boosting (LightGBM)": do_lightgbm(200),
    "rede neural simples": lambda a, b, c, e: rede.Modelo(a, c, e, formato="simples", voltas=30).prever(b),
    "rede recorrente (GRU)": lambda a, b, c, e: rede.Modelo(a, c, e, formato="gru", voltas=10, dias_por_vez=128).prever(b),
}


def main():
    um_em_cada = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    tabelas = previsao.carregar()
    for lado, (_, escala) in previsao.MODELOS.items():
        d = tabelas[lado].assign(dia_semana=lambda x: x.datetime.dt.dayofweek)
        mes, dia = d.datetime.dt.to_period("M"), (d.datetime.dt.normalize() - pd.Timestamp("2021-09-01")).dt.days
        colunas = [*TEMPO, *CADASTRO, *CALENDARIO, *PASSADO[lado]]
        d[TEMPO] = d[TEMPO].fillna(0)
        vale = d.linha_base.notna() & (d[escala] > 0)
        print(f"\n{['produção', 'consumo'][lado]}: {len(colunas)} colunas, 1 em cada {um_em_cada} dias de treino", flush=True)
        alvo = mes.isin(MESES) & vale
        print(f"{'linha de base':24s} {(d.linha_base - d.target).abs()[alvo].mean():6.2f}", flush=True)
        for nome, f in FAMILIAS.items():
            inicio, erros = time.time(), []
            for m in MESES:
                a = d[(mes < m) & (d[escala] > 0) & (dia % um_em_cada == 0)]
                b = d[(mes == m) & (d[escala] > 0)]
                erros.append((f(a, b, colunas, escala) - b.target).abs()[vale[b.index]])
            print(f"{nome:24s} {pd.concat(erros).mean():6.2f}   {time.time() - inicio:5.0f} s", flush=True)


if __name__ == "__main__":
    main()
