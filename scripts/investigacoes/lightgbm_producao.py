"""De onde vem o ganho do LightGBM na produção solar? Um degrau de cada vez.

A escolha usa dez/2021 a mai/2022 (treina até um mês e prevê o seguinte). O ano de teste só confere.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from periodos_do_ano import INICIO_DO_TESTE, SOL, prever as prever_regressao, tabela  # noqa: E402

from enefit import arvores  # noqa: E402

BASE = [SOL, "dia_de_descanso", "neve", "rendimento_14d", "installed_capacity", "is_business"]
LUZ_E_FRIO = [*BASE, "luz", "temperature"]
COM_HORA = [*LUZ_E_FRIO, "hora"]
COM_CEU = [*COM_HORA, "direct_solar_radiation", "cloudcover_total", "cloudcover_low"]
DEGRAUS = {
    "árvores, mesmos ingredientes": (BASE, {}),
    "árvores, erro quadrático": (BASE, {"objective": "l2"}),
    "+ luz e frio": (LUZ_E_FRIO, {}),
    "+ hora do dia": (COM_HORA, {}),
    "+ sol direto e nuvens": (COM_CEU, {}),
    "mesmo, árvores menores (15)": (COM_CEU, {"num_leaves": 15}),
    "mesmo, árvores maiores (63)": (COM_CEU, {"num_leaves": 63}),
    "mesmo, 500 árvores": (COM_CEU, {"arvores": 500}),
}


def main():
    d, dias = tabela()
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses = [m for m in sorted(escolha.ym.unique()) if m >= "2021-12"]

    def avaliar(prever):
        mes_a_mes = pd.concat([prever(escolha[escolha.ym < m], escolha[escolha.ym == m]) for m in meses])
        no_teste = prever(escolha, teste)
        erros = [(d.target[p.index] - p).abs() for p in (mes_a_mes, no_teste)]
        frio = erros[1][d.ym[erros[1].index].str[-2:].isin(["12", "01", "02"])]
        return f"escolha {erros[0].mean():.2f} | teste {erros[1].mean():.2f} | teste dez-fev {frio.mean():.2f}"

    print(f"{'linha de base':32s}", avaliar(lambda a, b: b.linha_base.dropna()))
    print(f"{'regressão atual':32s}", avaliar(lambda a, b: prever_regressao(a, b, dias)), flush=True)
    for nome, (colunas, opcoes) in DEGRAUS.items():
        print(f"{nome:32s}", avaliar(lambda a, b: arvores.prever(arvores.treinar(a, colunas, **opcoes), b)), flush=True)


if __name__ == "__main__":
    main()
