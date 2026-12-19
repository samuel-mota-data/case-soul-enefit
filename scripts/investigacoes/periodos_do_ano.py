"""Em vez de usar as estações do calendário, os dados podem formar os períodos do ano?

Agrupa os dias (k-médias, não supervisionado) por três coisas que já se conhecem às 11h da véspera:
horas de luz do dia, temperatura prevista e neve das últimas 96 horas. A produção não entra no agrupamento.

Duas formas de usar os grupos:
- pesos: um modelo só, em que o sol rende diferente em cada grupo;
- separado: um modelo inteiro para cada grupo.

Os grupos são formados só com o passado de cada previsão. A escolha usa dez/2021 a mai/2022; o ano de teste confere.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.linha_de_base import INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.producao import NEVE, SOL, carregar, ingredientes  # noqa: E402

VISOES = {"luz": ["luz"], "luz e frio": ["luz", "frio"], "luz, frio e neve": ["luz", "frio", "neve"]}


def k_medias(x, k, tentativas=8):
    """Devolve os centros do melhor de vários sorteios."""
    sorteio, melhor = np.random.default_rng(0), (np.inf, None)
    for _ in range(tentativas):
        centros = x[sorteio.choice(len(x), 1)]
        while len(centros) < k:  # k-médias++: prefere começar com centros afastados
            longe = ((x[:, None] - centros) ** 2).sum(2).min(1)
            centros = np.vstack([centros, x[sorteio.choice(len(x), p=longe / longe.sum())]])
        for _ in range(100):
            grupo = ((x[:, None] - centros) ** 2).sum(2).argmin(1)
            novos = np.array([x[grupo == g].mean(0) if (grupo == g).any() else centros[g] for g in range(k)])
            if np.allclose(novos, centros):
                break
            centros = novos
        inercia = ((x[:, None] - centros) ** 2).sum(2).min(1).sum()
        if inercia < melhor[0]:
            melhor = (inercia, centros)
    return melhor[1][np.argsort(melhor[1][:, 0])]  # em ordem de horas de luz


class Grupos:
    """Aprende os grupos de dias no treino e diz a que grupo cada linha pertence."""

    def __init__(self, dias, colunas, k):
        self.colunas, self.media, self.desvio = colunas, dias[colunas].mean(), dias[colunas].std()
        self.centros = k_medias(self._escala(dias), k)

    def _escala(self, x):
        return ((x[self.colunas] - self.media) / self.desvio).to_numpy()

    def de(self, x):
        return ((self._escala(x)[:, None] - self.centros) ** 2).sum(2).argmin(1)


def tabela():
    d = carregar()
    d["linha_base"] = linha_base(d)
    d["dia"], d["ym"] = d.datetime.dt.normalize(), d.datetime.dt.to_period("M").astype(str)
    dias = d.groupby(["county", "dia"], as_index=False).agg(frio=("temperature", "mean"), neve=(NEVE, "first"), luz=("luz", "first"), ym=("ym", "first"))
    dias["neve"] = np.log1p(dias.neve)
    d = d.merge(dias[["county", "dia", "frio", "neve"]], on=["county", "dia"], validate="many_to_one")
    return d, dias


def ajustar_e_prever(x, y, alvo):
    pesos, *_ = np.linalg.lstsq(x, alvo, rcond=None)
    return y @ pesos


def prever(treino, teste, dias, colunas=None, k=1, forma="pesos"):
    grupos = Grupos(dias[dias.dia <= treino.dia.max()], colunas, k) if k > 1 else None
    previsto = pd.Series(np.nan, index=teste.index)
    for quem, a in treino.groupby("is_business"):
        b = teste[teste.is_business == quem]
        x, y = ingredientes(a), ingredientes(b)
        if grupos is None:
            previsto[b.index] = ajustar_e_prever(x, y, a.target)
            continue
        ga, gb = grupos.de(a), grupos.de(b)
        if forma == "pesos":
            por_grupo = lambda m, g: np.column_stack([m, *[m[:, 0] * (g == i) for i in range(1, k)]])  # noqa: E731
            previsto[b.index] = ajustar_e_prever(por_grupo(x, ga), por_grupo(y, gb), a.target)
        else:
            for i in range(k):
                if (gb == i).any():
                    previsto[b.index[gb == i]] = ajustar_e_prever(x[ga == i], y[gb == i], a.target[ga == i])
    return previsto.clip(lower=0)


def main():
    d, dias = tabela()
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses, meses_teste = [m for m in sorted(escolha.ym.unique()) if m >= "2021-12"], sorted(teste.ym.unique())

    def erro(previsto):
        return (d.target[previsto.index] - previsto).abs().mean()

    def avaliar(**opcoes):
        return (erro(pd.concat([prever(escolha[escolha.ym < m], escolha[escolha.ym == m], dias, **opcoes) for m in meses])),
                erro(prever(escolha, teste, dias, **opcoes)),
                erro(pd.concat([prever(d[d.ym < m], teste[teste.ym == m], dias, **opcoes) for m in meses_teste])))

    print(f"linha de base: escolha {erro(escolha.linha_base[escolha.ym >= '2021-12'].dropna()):.2f} | teste {erro(teste.linha_base):.2f}")
    print(f"{'':38s} escolha | teste, treino fixo | teste, retreina todo mês")
    print(f"{'modelo atual':38s}", " | ".join(f"{v:.2f}" for v in avaliar()), flush=True)
    for nome, colunas in VISOES.items():
        for k in (2, 3, 4, 5, 6):
            for forma in ("pesos", "separado"):
                print(f"{nome + f', {k} grupos, {forma}':38s}", " | ".join(f"{v:.2f}" for v in avaliar(colunas=colunas, k=k, forma=forma)), flush=True)


if __name__ == "__main__":
    main()
