"""Onde estaríamos no Kaggle? A comparação possível sem inventar.

O placar final usa fev a abr/2024, que não está na base: não dá para comparar direto. Mas o 39º lugar publicou o erro
dele em três períodos que estão na base. Aqui medimos o nosso nos mesmos meses, treinando só com o que veio antes.
Fonte: https://github.com/JiangJiaWei1103/Enefit-39th-Place-Solution
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import previsao  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import linha_base  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

PERIODOS = {"set a nov/2022": ("2022-09-01", "2022-12-01", 29.71), "out/2022 a jan/2023": ("2022-10-01", "2023-02-01", 26.32), "mar a mai/2023": ("2023-03-01", "2023-06-01", 51.00)}


def main():
    tabelas = previsao.carregar()
    tudo = tirar_horas_vazias(ler("consumo"))
    tudo["linha_base"] = linha_base(tudo)
    chave = ["prediction_unit_id", "is_consumption", "datetime"]
    for nome, (inicio, fim, deles) in PERIODOS.items():
        # medido com o LightGBM sozinho
        p = previsao.treinar_e_prever(tabelas, inicio, fim, redes=0).rename(columns={"lado": "is_consumption"})
        # Todas as linhas do período entram: onde falta ingrediente, vale a linha de base; sem passado nenhum, zero.
        t = tudo[(tudo.datetime >= inicio) & (tudo.datetime < fim)].merge(p[[*chave, "previsto"]], on=chave, how="left", validate="one_to_one")
        sem_modelo = t.previsto.isna().mean()
        nosso = (t.previsto.fillna(t.linha_base).fillna(0) - t.target).abs()
        print(f"{nome:22s} linha de base {(t.linha_base.fillna(0) - t.target).abs().mean():6.2f} | nosso {nosso.mean():6.2f} | 39º lugar {deles:.2f} | diferença {100 * (nosso.mean() / deles - 1):+.0f}%"
              f" | linhas sem modelo {100 * sem_modelo:.1f}% | produção {nosso[t.is_consumption == 0].mean():.1f}, consumo {nosso[t.is_consumption == 1].mean():.1f}", flush=True)


if __name__ == "__main__":
    main()
