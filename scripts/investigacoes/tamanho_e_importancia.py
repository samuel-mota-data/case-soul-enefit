"""Produção solar: quantas árvores, de que tamanho, e de que coluna o modelo depende?

1. Número de árvores e de folhas. Escolha: prevê cada mês de dez/2021 a mai/2022 treinando só com o que veio antes.
   Treino: o modelo treinado até mai/2022, medido nos dados que ele já viu. O ano de teste não entra.
2. Embaralhar uma coluna por vez: o modelo treina até março de 2022 e é medido em abril e maio. Quanto mais o erro sobe,
   mais o modelo dependia daquela coluna. Isso mostra dependência, não causa.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, linha_base  # noqa: E402
from enefit.producao import COLUNAS, SOL, carregar  # noqa: E402

# Colunas que contam a mesma coisa são embaralhadas juntas, senão uma cobre a falta da outra.
GRUPOS = {
    "sol previsto": [SOL, "direct_solar_radiation"], "qual unidade": ["prediction_unit_id", "is_business"],
    "memória de 14 dias": ["rendimento_14d"], "descanso": ["dia_de_descanso"], "hora": ["hora"], "neve": ["neve_96h"],
    "temperatura": ["temperature"], "horas de luz": ["luz"], "nuvens": ["cloudcover_total", "cloudcover_low"],
}


def main():
    d = carregar()
    d["mes_ano"] = d.datetime.dt.to_period("M").astype(str)
    d["comparavel"] = linha_base(d).notna()  # mede só onde a linha de base também responde
    d = d[d.datetime < INICIO_DO_TESTE]
    meses = [m for m in sorted(d.mes_ano.unique()) if m >= "2021-12"]

    def erro(prova, modelo):
        return (prova.target - arvores.prever(modelo, prova)).abs()[prova.comparavel]

    def medir(**opcoes):
        escolha = pd.concat([erro(d[d.mes_ano == m], arvores.treinar(d[d.mes_ano < m], COLUNAS, **opcoes)) for m in meses])
        return f"treino {erro(d, arvores.treinar(d, COLUNAS, **opcoes)).mean():6.2f} | escolha {escolha.mean():6.2f}"

    for n in (1, 10, 50, 100, 200, 400, 800):
        print(f"{n:5d} árvores", medir(arvores=n), flush=True)
    for n in (4, 8, 15, 31, 63, 127, 255, 1023):
        print(f"{n:5d} folhas ", medir(num_leaves=n), flush=True)

    modelo, prova = arvores.treinar(d[d.mes_ano < "2022-04"], COLUNAS), d[d.mes_ano >= "2022-04"]
    base, sorteio = erro(prova, modelo).mean(), np.random.default_rng(0)
    print(f"\nabril e maio: erro {base:.2f}. Quanto sobe ao embaralhar:")
    for nome, colunas in GRUPOS.items():
        ordem = sorteio.permutation(len(prova))
        print(f"{nome:20s} {erro(prova.assign(**{c: prova[c].values[ordem] for c in colunas}), modelo).mean() - base:6.1f}", flush=True)


if __name__ == "__main__":
    main()
