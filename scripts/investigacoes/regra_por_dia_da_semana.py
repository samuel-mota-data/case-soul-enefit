"""Vale a pena copiar um dia diferente conforme o dia da semana?

A regra é escolhida de set/2021 a mai/2022 e medida de jun/2022 a mai/2023, um ano que ela não viu.
Candidatos: de 2 a 7 dias antes. Um dia antes não entra: às 11h esse dia ainda não terminou.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import DIAS_ATE_O_MESMO_TIPO, INICIO_DO_TESTE as CORTE, copiar  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

DIAS = range(2, 8)
SEMANA = "seg ter qua qui sex sáb dom".split()
# Copia o último dia conhecido do mesmo tipo (útil ou fim de semana). Vem da lógica, não dos dados.
MESMO_TIPO = pd.Series({SEMANA[d]: n for d, n in DIAS_ATE_O_MESMO_TIPO.items()})


def escolher(d, por):
    """Para cada grupo, o número de dias com o menor erro médio."""
    erro = pd.DataFrame({n: (d.target - d[n]).abs() for n in DIAS}).groupby([d[c] for c in por]).mean()
    return erro.idxmin(axis=1)


def aplicar(d, regra, por):
    n = pd.MultiIndex.from_frame(d[por]) if len(por) > 1 else pd.Index(d[por[0]])
    qual = regra.reindex(n).to_numpy()
    return pd.Series(d[list(DIAS)].to_numpy()[np.arange(len(d)), qual - DIAS[0]], index=d.index)


def regressao(escolha, teste, por):
    """Soma ponderada das seis cópias, com um peso para cada grupo (mínimos quadrados)."""
    previsto = pd.Series(np.nan, index=teste.index)
    grupos = dict(list(teste.groupby(por)))
    for chave, g in escolha.groupby(por):
        pesos, *_ = np.linalg.lstsq(np.c_[g[list(DIAS)], np.ones(len(g))], g.target, rcond=None)
        t = grupos[chave]
        previsto[t.index] = np.c_[t[list(DIAS)], np.ones(len(t))] @ pesos
    return previsto.clip(lower=0)


def main():
    d = tirar_horas_vazias(ler("consumo"))
    d = d.assign(**{str(n): copiar(d, n) for n in DIAS}).rename(columns={str(n): n for n in DIAS}).dropna(subset=list(DIAS))
    d["dia"] = d.datetime.dt.day_of_week.map(dict(enumerate(SEMANA)))
    d["quem"] = d.is_business.map({0: "residência", 1: "empresa"})
    d["sentido"] = d.is_consumption.map({0: "manda", 1: "puxa"})
    escolha, teste = d[d.datetime < CORTE], d[d.datetime >= CORTE]
    print(f"Escolha: {len(escolha):,} linhas | Teste: {len(teste):,} linhas, {teste.datetime.min()} a {teste.datetime.max()}\n")

    grupo = ["quem", "sentido", "dia"]
    r_dia, r_grupo = escolher(escolha, ["dia"]), escolher(escolha, grupo)
    for nome, sentido in (("CONSUMO", "puxa"), ("PRODUÇÃO", "manda")):
        g = escolha[escolha.sentido == sentido]
        erro = pd.DataFrame({n: (g.target - g[n]).abs() for n in DIAS}).groupby(g.dia).mean().loc[SEMANA]
        tipo = g.dia.isin(["sáb", "dom"]).map({True: "fim de semana", False: "dia útil"})
        print(f"{nome}: erro por distância, no período de escolha")
        print(erro.round(0).astype(int).to_string())
        print(pd.DataFrame({n: (g.target - g[n]).abs() for n in DIAS}).groupby(tipo).mean().round(0).astype(int).to_string(), "\n")
    print("Regra só por dia:", r_dia[SEMANA].to_dict())
    print(r_grupo.unstack()[SEMANA].to_string(), "\n")
    print("A mesma escolha, se feita no ano de teste (a regra é estável?):")
    print(escolher(teste, grupo).unstack()[SEMANA].to_string(), "\n")

    previsoes = {
        "A: 2 dias": teste[2], "B: 7 dias": teste[7],
        "C: regra por dia": aplicar(teste, r_dia, ["dia"]),
        "D: regra por dia e tipo": aplicar(teste, r_grupo, grupo),
        "F: último dia do mesmo tipo": aplicar(teste, MESMO_TIPO, ["dia"]),
        "E: regressão das cópias": regressao(escolha, teste, grupo),
    }
    erro = pd.DataFrame({n: (teste.target - p).abs() for n, p in previsoes.items()})
    print(pd.concat([erro.mean().rename("GERAL").to_frame().T, erro.groupby([teste.quem, teste.sentido]).mean()]).round(1).T.to_string(), "\n")
    e = (teste.quem == "empresa") & (teste.sentido == "puxa")
    print("Empresa puxa, por dia\n", erro[e].groupby(teste.dia[e]).mean().loc[SEMANA].round(0).T.to_string())
    print("\nSegunda, empresa puxa, erro por dia copiado:", {n: round((teste.target - teste[n]).abs()[e & (teste.dia == 'seg')].mean(), 1) for n in DIAS})
    print("Terça, empresa puxa, erro por dia copiado:", {n: round((teste.target - teste[n]).abs()[e & (teste.dia == 'ter')].mean(), 1) for n in DIAS})


if __name__ == "__main__":
    main()
