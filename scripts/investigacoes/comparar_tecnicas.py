"""Qual técnica? Linha de base, regressão linear e LightGBM com os mesmos ingredientes, na escolha e no ano de teste.

A regressão recebe tudo o que a árvore recebe: as colunas numéricas e, para hora e unidade, uma coluna de 0 e 1 para cada valor.
É uma regressão para casas e outra para empresas. Alvo, escala e peso são os mesmos do LightGBM.
As redes neurais, que demoram mais, estão em `rede_neural.py`.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, previsao  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402

MESES = pd.period_range("2021-12", "2022-05", freq="M")
NOMES = ["hora", "prediction_unit_id"]  # não são quantidades: a hora 20 não vale o dobro da hora 10


def entradas(treino, teste, colunas):
    """Numéricas com a média e o desvio do treino, mais as colunas de 0 e 1. Hora e unidade novas ficam em zero."""
    numeros = [c for c in colunas if c not in [*NOMES, "is_business"]]
    media, desvio = treino[numeros].mean(), treino[numeros].std().replace(0, 1)

    def montar(d):
        partes = [np.ones((len(d), 1)), ((d[numeros] - media) / desvio).fillna(0).to_numpy()]
        for c in NOMES:
            if c in colunas:
                partes.append((d[c].to_numpy()[:, None] == np.sort(treino[c].unique())[None, 1:]).astype(float))
        return np.hstack(partes)
    return montar(treino), montar(teste)


def regressao(treino, teste, colunas, escala):
    partes = []
    for empresa in (0, 1):
        a, b = treino[(treino.is_business == empresa) & (treino[escala] > 0)], teste[teste.is_business == empresa]
        x, y = entradas(a, b, colunas)
        peso = np.sqrt(a[escala].to_numpy())
        coeficientes = np.linalg.lstsq(x * peso[:, None], (a.target / a[escala]).to_numpy() * peso, rcond=None)[0]
        partes.append(pd.Series((y @ coeficientes).clip(min=0) * b[escala].to_numpy(), index=b.index))
    return pd.concat(partes).reindex(teste.index)


def main():
    tabelas, guardar = previsao.carregar(), []
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d = tabelas[lado]
        mes = d.datetime.dt.to_period("M")
        provas = {"escolha": [(mes < m, mes == m) for m in MESES],
                  "ano de teste": [(d.datetime < INICIO_DO_TESTE, d.datetime >= INICIO_DO_TESTE)]}
        for prova, cortes in provas.items():
            p = pd.concat([pd.DataFrame({
                "linha_base": d[b].linha_base,
                "regressao": regressao(d[a], d[b], modulo.COLUNAS, escala),
                "lightgbm": arvores.prever(arvores.treinar(d[a], modulo.COLUNAS, escala), d[b], escala),
            }) for a, b in cortes])
            e = p.sub(d.loc[p.index, "target"], axis=0).abs()[p.linha_base.notna()]
            guardar.append(e.assign(prova=prova, lado=["produção", "consumo"][lado]))
    e = pd.concat(guardar)
    print(e.groupby(["prova", "lado"]).mean().round(2).to_string())
    print("\njuntos\n" + e.drop(columns="lado").groupby("prova").mean().round(2).to_string())


if __name__ == "__main__":
    main()
