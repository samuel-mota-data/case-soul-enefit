"""Quantas horas de neve acumulada ajudam mais a regressão da produção solar?

A janela é escolhida no primeiro inverno: treina até um mês e prevê o seguinte, de dez/2021 a mai/2022.
Depois confere no ano de teste (jun/2022 a mai/2023), que não participou da escolha.
A neve vai sempre até as 10h da véspera.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.linha_de_base import INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.montar import montar, neve_acumulada, tempo_medido  # noqa: E402
from enefit.producao import SOL, prever  # noqa: E402

JANELAS = [6, 12, 24, 48, 72, 96, 120, 168, 240, 336, 504, 720]
FORMAS = {"nevou (sim ou não)": lambda cm: (cm > 0.1).astype(float), "quantidade (log)": np.log1p}


def prever_com(treino, teste, neve=None):
    """`neve` é uma série já transformada, com o índice dos dados. O modelo aplica log1p, então aqui desfazemos."""
    if neve is None:
        return prever(treino, teste, neve=None, memoria=None)
    treino, teste = (x.assign(neve_testada=np.expm1(neve[x.index])) for x in (treino, teste))
    return prever(treino, teste, neve="neve_testada", memoria=None)


def carregar():
    d = montar(0)
    d["linha_base"] = linha_base(d)
    d["dia"], d["ym"] = d.datetime.dt.normalize(), d.datetime.dt.to_period("M").astype(str)
    d = d.dropna(subset=[SOL, "installed_capacity"]).reset_index(drop=True)
    medido = tempo_medido()
    cm = {h: d[["county", "dia"]].merge(neve_acumulada(medido, h), on=["county", "dia"], how="left", validate="many_to_one").neve.fillna(0) for h in JANELAS}
    return d, cm


def main():
    d, cm = carregar()
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses = ["2021-12", "2022-01", "2022-02", "2022-03", "2022-04", "2022-05"]
    inverno = ["11", "12", "01", "02", "03"]

    def mes_a_mes(neve=None):
        p = pd.concat([prever_com(escolha[escolha.ym < m], escolha[escolha.ym == m], neve) for m in meses])
        return (escolha.target[p.index] - p).abs()

    def resumo(erro):
        no_inverno = d.ym[erro.index].str[-2:].isin(inverno)
        return erro.mean(), erro[no_inverno].mean()

    linhas = {"linha de base": (*resumo((escolha.target - escolha.linha_base).abs()[escolha.ym.isin(meses)].dropna()), *resumo((teste.target - teste.linha_base).abs())),
              "sem neve": (*resumo(mes_a_mes()), *resumo((teste.target - prever_com(escolha, teste)).abs()))}
    for forma, f in FORMAS.items():
        for h in JANELAS:
            neve = f(cm[h])
            linhas[f"{forma} {h}h"] = (*resumo(mes_a_mes(neve)), *resumo((teste.target - prever_com(escolha, teste, neve)).abs()))
    r = pd.DataFrame(linhas, index=["ESCOLHA dez-mai", "ESCOLHA dez-mar", "TESTE ano", "TESTE nov-mar"]).T
    print(r.round(2).to_string())
    return r


if __name__ == "__main__":
    main()
