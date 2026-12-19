"""Lembrar a produção dos últimos dias ajuda o modelo? Quantos dias lembrar?

Duas formas de memória, as duas até D-2:
- rendimento: produção ÷ (sol previsto x potência) dos últimos dias. Diz quanto o sol está rendendo no grupo.
- média da hora: a produção média do grupo na mesma hora, nos últimos dias. É parecida com a linha de base.

Também testa se vale dar mais peso aos dias recentes e quanto a memória perde valor quando envelhece.

A escolha usa só dez/2021 a mai/2022 (treina até um mês e prevê o seguinte). O ano de teste só confere.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.linha_de_base import ATRASO_MINIMO, INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.montar import montar  # noqa: E402
from enefit.producao import NEVE, SOL, ingredientes, rendimento_recente  # noqa: E402

DIAS = [1, 2, 3, 5, 7, 10, 14, 21, 30]


def media_da_hora(d, dias):
    t = d.set_index("datetime").groupby(["prediction_unit_id", "hora"]).target
    m = t.rolling(f"{dias}D").mean().rename("media").reset_index()
    m["datetime"] += pd.Timedelta(days=ATRASO_MINIMO)
    return d[["prediction_unit_id", "hora", "datetime"]].merge(m, how="left", on=["prediction_unit_id", "hora", "datetime"]).media.set_axis(d.index).fillna(0)


def com_peso_recente(d, meia_vida):
    """O mesmo rendimento, mas o peso de cada dia cai pela metade a cada `meia_vida` dias."""
    dia = d.datetime.dt.normalize()
    diario = pd.DataFrame({"grupo": d.prediction_unit_id, "dia": dia, "produziu": d.target, "energia": d[SOL] * d.installed_capacity})
    diario = diario.groupby(["dia", "grupo"])[["produziu", "energia"]].sum().unstack("grupo").asfreq("D")
    somas = diario.ewm(halflife=meia_vida, min_periods=1).sum().where(diario.notna()).ffill(limit=3).shift(ATRASO_MINIMO, freq="D")
    return para_linhas(d, (somas["produziu"] / somas["energia"].where(somas["energia"] > 0)).stack())


def envelhecida(d, rendimento, dias):
    """A memória como ela era `dias` antes."""
    grupo_e_dia = pd.MultiIndex.from_arrays([d.datetime.dt.normalize() + pd.Timedelta(days=dias), d.prediction_unit_id])
    velha = pd.Series(rendimento.to_numpy(), index=grupo_e_dia)
    return para_linhas(d, velha[~velha.index.duplicated()]).fillna(rendimento)


def para_linhas(d, por_dia_e_grupo):
    dia = d.datetime.dt.normalize()
    r = pd.Series(por_dia_e_grupo.reindex(pd.MultiIndex.from_arrays([dia, d.prediction_unit_id])).to_numpy(), index=d.index)
    return r.fillna(r.groupby([dia, d.is_business]).transform("median"))


def prever(treino, teste, extra=None):
    previsto = pd.Series(np.nan, index=teste.index)
    for quem, g in treino.groupby("is_business"):
        t = teste[teste.is_business == quem]
        x, y = ((ingredientes(k, memoria=None) if extra is None else np.column_stack([ingredientes(k, memoria=None), extra[k.index]])) for k in (g, t))
        pesos, *_ = np.linalg.lstsq(x, g.target, rcond=None)
        previsto[t.index] = y @ pesos
    return previsto.clip(lower=0)


def main():
    d = montar(0)
    d["linha_base"], d["ym"] = linha_base(d), d.datetime.dt.to_period("M").astype(str)
    d = d.dropna(subset=[SOL, NEVE, "installed_capacity"]).reset_index(drop=True)
    energia = d[SOL] * d.installed_capacity
    memorias = {f"rendimento {n} dias": energia * rendimento_recente(d, n) for n in DIAS}
    memorias |= {f"média da hora {n} dias": media_da_hora(d, n) for n in DIAS}
    memorias |= {f"peso recente, meia-vida {n}": energia * com_peso_recente(d, n) for n in (1, 3, 5, 7, 14)}
    memorias |= {f"7 dias, {n} dias mais velha": energia * envelhecida(d, rendimento_recente(d, 7), n) for n in (7, 14, 28)}
    d = d[memorias["rendimento 1 dias"].notna()]  # os primeiros dias da base não têm passado nenhum
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses = ["2021-12", "2022-01", "2022-02", "2022-03", "2022-04", "2022-05"]

    def medir(previsto):
        e = (d.target[previsto.index] - previsto).abs().dropna()
        return e.mean(), e[d.ym[e.index].str[-2:].isin(["12", "01", "02"])].mean()

    def avaliar(extra=None):
        return *medir(pd.concat([prever(escolha[escolha.ym < m], escolha[escolha.ym == m], extra) for m in meses])), *medir(prever(escolha, teste, extra))

    linhas = {"linha de base": (*medir(escolha.linha_base[escolha.ym.isin(meses)]), *medir(teste.linha_base)), "modelo atual": avaliar()}
    for nome, memoria in memorias.items():
        linhas[nome] = avaliar(memoria)
    print(pd.DataFrame(linhas, index=["ESCOLHA dez-mai", "ESCOLHA dez-fev", "TESTE ano", "TESTE dez-fev"]).T.round(2).to_string())


if __name__ == "__main__":
    main()
