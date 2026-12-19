"""Quantos neurônios a GRU precisa? 32, 64 ou 128.

Os 64 eram o padrão do código, sem teste. Aqui cada tamanho prevê os seis meses de escolha (dez/2021 a mai/2022),
treinando só com o que veio antes, e é medido sozinho e na média com o LightGBM, que é como ele é usado.
Uma semente por tamanho. Três sementes do mesmo tamanho já variaram uns 0,2 kWh entre si: diferença menor que isso é empate.
Demora perto de 1 hora num processador comum.
"""
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, previsao, rede  # noqa: E402

TAMANHOS = [32, 64, 128]
GRU = {"formato": "gru", "voltas": 10, "dias_por_vez": 128}
MESES = pd.period_range("2021-12", "2022-05", freq="M")


def erro(d, previsto):
    return (previsto - d.target).abs()[d.linha_base.notna()].mean()


def main():
    tabelas = previsao.carregar()
    linhas = []
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d, nome = tabelas[lado], ["produção", "consumo"][lado]
        mes = d.datetime.dt.to_period("M")
        alvo = d[mes.isin(MESES)]
        lgbm = pd.concat([arvores.prever(arvores.treinar(d[mes < m], modulo.COLUNAS, escala), d[mes == m], escala) for m in MESES])
        linhas.append({"lado": nome, "modelo": "LightGBM", "erro": erro(alvo, lgbm), "minutos": None})
        for n in TAMANHOS:
            t0 = time.time()
            gru = pd.concat([rede.Modelo(d[mes < m], modulo.COLUNAS, escala, neuronios=n, **GRU).prever(d[mes == m]) for m in MESES])
            minutos = (time.time() - t0) / 60
            linhas.append({"lado": nome, "modelo": f"GRU {n}", "erro": erro(alvo, gru), "minutos": minutos})
            linhas.append({"lado": nome, "modelo": f"LightGBM + GRU {n}", "erro": erro(alvo, (lgbm + gru) / 2), "minutos": None})
            print(pd.DataFrame(linhas).round(2).to_string(index=False), flush=True)
    print("\n" + pd.DataFrame(linhas).pivot(index="modelo", columns="lado", values="erro").round(2).to_string())


if __name__ == "__main__":
    main()
