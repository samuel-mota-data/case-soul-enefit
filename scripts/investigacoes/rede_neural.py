"""Uma rede neural treinada com backpropagation erra menos que as árvores? E as duas juntas?

Mesmas colunas, mesmo alvo e mesmo peso para todos. A escolha prevê cada mês de dez/2021 a mai/2022 treinando só com o
que veio antes, com uma rede. O ano de teste confere uma vez, com a média de três redes.
Demora perto de 1 hora num processador comum. As previsões ficam em dados/processados/previsoes_rede.parquet.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, previsao, rede  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402

SIMPLES = {"formato": "simples", "voltas": 30}
GRU = {"formato": "gru", "voltas": 10, "dias_por_vez": 128}
MESES = pd.period_range("2021-12", "2022-05", freq="M")


def erro(d, previsto):
    return (previsto - d.target).abs()[d.linha_base.notna()].mean()


def main():
    tabelas = previsao.carregar()
    guardar = []
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d, nome = tabelas[lado], ["produção", "consumo"][lado]
        modelos = {
            "arvores": lambda a, b: arvores.prever(arvores.treinar(a, modulo.COLUNAS, escala), b, escala),
            "rede simples": lambda a, b: rede.Modelo(a, modulo.COLUNAS, escala, **SIMPLES).prever(b),
            "rede gru": lambda a, b: rede.Modelo(a, modulo.COLUNAS, escala, **GRU).prever(b),
        }
        mes = d.datetime.dt.to_period("M")
        p = pd.DataFrame({k: pd.concat([f(d[mes < m], d[mes == m]) for m in MESES]) for k, f in modelos.items()})
        for k in ("rede simples", "rede gru"):
            p[f"media com {k}"] = (p.arvores + p[k]) / 2
        print(f"\n{nome}, escolha\n" + p.apply(lambda c: erro(d.loc[p.index], c)).round(2).to_string(), flush=True)

        treino, teste = d[d.datetime < INICIO_DO_TESTE], d[d.datetime >= INICIO_DO_TESTE]
        t = teste[["lado", "datetime", "prediction_unit_id", "is_business", "target", "linha_base"]].assign(arvores=modelos["arvores"](treino, teste))
        for s in range(3):
            t[f"gru_{s}"] = rede.Modelo(treino, modulo.COLUNAS, escala, semente=s, **GRU).prever(teste)
        t["rede"] = t[["gru_0", "gru_1", "gru_2"]].mean(axis=1)
        t["media"] = (t.arvores + t.rede) / 2
        print(f"\n{nome}, ano de teste\n" + t.drop(columns=["lado", "datetime", "prediction_unit_id", "is_business", "target"]).apply(lambda c: erro(t, c)).round(2).to_string(), flush=True)
        guardar.append(t)
    t = pd.concat(guardar, ignore_index=True)
    t.to_parquet(PROCESSADOS / "previsoes_rede.parquet")
    print("\njuntos, ano de teste\n" + t[["linha_base", "arvores", "rede", "media"]].apply(lambda c: erro(t, c)).round(2).to_string())


if __name__ == "__main__":
    main()
