"""A validação deveria comparar setembro com setembro, outubro com outubro?

Pergunta de 17/12/2026. A base tem 21 meses (set/2021 a mai/2023), então só 9 meses existem em dois anos:
de setembro a maio. Para cada um deles, prevê set/2022 a mai/2023 de quatro jeitos e compara:
- só o mesmo mês do ano anterior;
- tudo o que veio antes;
- tudo o que veio antes, menos a mesma época do ano anterior (o mês, o de antes e o de depois);
- tudo o que veio antes, menos três meses de outra época, para o tamanho do treino ser parecido.
Também mede copiar o mesmo dia da semana do ano anterior (364 dias antes), puro e corrigido pelo tamanho.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, previsao  # noqa: E402

MESES = pd.period_range("2022-09", "2023-05", freq="M")


def um_ano_antes(d, escala):
    passado = d[["prediction_unit_id", "datetime", "target", escala]].assign(datetime=d.datetime + pd.Timedelta(days=364))
    j = d[["prediction_unit_id", "datetime", escala]].merge(passado, on=["prediction_unit_id", "datetime"], how="left", suffixes=("", "_antes"))
    puro = j.target.set_axis(d.index)
    return puro, (j.target * j[escala] / j[f"{escala}_antes"]).set_axis(d.index)


def main():
    tabelas, tudo = previsao.carregar(), []
    for lado, (modulo, escala) in previsao.MODELOS.items():
        d = tabelas[lado]
        mes = d.datetime.dt.to_period("M")

        def prever(treino, alvo):
            return arvores.prever(arvores.treinar(d[treino], modulo.COLUNAS, escala), d[alvo], escala)

        partes = []
        for m in MESES:
            alvo, antes = mes == m, mes < m
            epoca = mes.isin([m - 13, m - 12, m - 11])
            outra = mes.isin([m - 7, m - 6, m - 5])
            partes.append(pd.DataFrame({
                "só o mesmo mês": prever(mes == m - 12, alvo),
                "tudo antes": prever(antes, alvo),
                "sem a mesma época": prever(antes & ~epoca, alvo),
                "sem outra época": prever(antes & ~outra, alvo),
            }))
        p = pd.concat(partes)
        p["um ano antes"], p["um ano antes, pelo tamanho"] = um_ano_antes(d, escala)
        p["linha de base"] = d.linha_base
        p = p.dropna()
        e = p.sub(d.target[p.index], axis=0).abs()
        nome = ["produção", "consumo"][lado]
        print(f"\n{nome}: {len(e)} horas\n" + e.mean().round(1).to_string(), flush=True)
        print(e.groupby(mes[e.index]).mean().round(1).to_string(), flush=True)
        tudo.append(e)
    print("\njuntos\n" + pd.concat(tudo).mean().round(1).to_string())


if __name__ == "__main__":
    main()
