"""Depois da corrida de modelos: que colunas importam, e quais podem sair?

Começa com todas as colunas da triagem. Em cada uma das seis rodadas, embaralha uma coluna por vez no mês previsto e mede
quanto o erro sobe. Depois tira as que menos importam, de poucas em poucas, e mede de novo, até o erro piorar.
Só usa dez/2021 a mai/2022. O ano de teste não entra.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from triagem_de_modelos import CADASTRO, CALENDARIO, MESES, PASSADO, TEMPO  # noqa: E402

from enefit import arvores, previsao  # noqa: E402


def main():
    tabelas, sorteio = previsao.carregar(), np.random.default_rng(0)
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d = tabelas[lado].assign(dia_semana=lambda x: x.datetime.dt.dayofweek)
        mes, vale = d.datetime.dt.to_period("M"), d.linha_base.notna() & (d[escala] > 0)
        rodadas = [(d[(mes < m) & (d[escala] > 0)], d[(mes == m) & vale]) for m in MESES]

        def medir(colunas, importancia=False):
            soma, n, sobe = 0.0, 0, dict.fromkeys(colunas, 0.0)
            for a, b in rodadas:
                modelo = arvores.treinar(a, colunas, escala)
                base = (arvores.prever(modelo, b, escala) - b.target).abs().sum()
                soma, n = soma + base, n + len(b)
                for c in colunas if importancia else []:
                    mexido = b.assign(**{c: sorteio.permutation(b[c].to_numpy())})
                    sobe[c] += (arvores.prever(modelo, mexido, escala) - b.target).abs().sum() - base
            return soma / n, pd.Series(sobe).div(n).sort_values(ascending=False)

        colunas = [*TEMPO, *CADASTRO, *CALENDARIO, *PASSADO[lado]]
        erro, ordem = medir(colunas, importancia=True)
        print(f"\n{['produção', 'consumo'][lado]}: todas as {len(colunas)} colunas, erro {erro:.2f}\n" + ordem.round(2).to_string(), flush=True)
        for k in (20, 16, 13, 11, 9, 7, 5, 3):
            print(f"as {k:2d} que mais importam: {medir(list(ordem.index[:k]))[0]:.2f}", flush=True)
        print(f"as {len(modulo.COLUNAS)} em uso no projeto: {medir(modulo.COLUNAS)[0]:.2f}", flush=True)


if __name__ == "__main__":
    main()
