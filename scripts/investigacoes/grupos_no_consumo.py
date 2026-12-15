"""Separar os clientes pelo jeito de consumir diminui o erro do consumo das empresas?

Para prever um mês, o jeito de cada grupo é aprendido só com os meses anteriores. Tudo no período de escolha
(prever dez/2021 a mai/2022); o ano de teste não é aberto aqui.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "src"), str(Path(__file__).resolve().parent)]
from enefit import arvores, consumo  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE  # noqa: E402
from periodos_do_ano import k_medias  # noqa: E402

UNIDADE = "prediction_unit_id"


def jeito_de_consumir(d, k=3):
    """Consumo de cada hora em relação ao nível do próprio grupo, em dia útil e em descanso: 48 números por grupo.

    O k-médias não recebe quem é empresa. `tipo` vai do que mais cai no descanso ao que menos cai.
    """
    somas = d.groupby([UNIDADE, "dia_de_descanso", "hora"])[["target", consumo.ESCALA]].sum()
    perfil = (somas.target / somas[consumo.ESCALA]).unstack([1, 2]).dropna()
    x = perfil.to_numpy()
    centros = k_medias(x, k)
    queda = [c[perfil.columns.get_level_values(0) == 1].mean() / c[perfil.columns.get_level_values(0) == 0].mean() for c in centros]
    tipo = pd.Series(np.argsort(np.argsort(queda))[((x[:, None] - centros) ** 2).sum(2).argmin(1)], index=perfil.index)
    u = pd.DataFrame({"tipo": tipo, "cai_no_descanso": perfil[1].mean(axis=1) / perfil[0].mean(axis=1),
                      "dia_ou_noite": perfil[0][list(range(8, 17))].mean(axis=1) / perfil[0][list(range(6))].mean(axis=1)})
    u["como_casa"] = (u.tipo == k - 1).astype(int)
    return u, perfil


def faixa_do_ganho(diferenca, dia, sorteios=2000):
    """Sorteia semanas inteiras de novo (bootstrap em blocos) e diz entre quanto e quanto fica o ganho, em 95% das vezes."""
    semana = diferenca.groupby(dia.dt.to_period("W")).agg(["sum", "size"]).to_numpy()
    escolhidas = np.random.default_rng(0).integers(0, len(semana), (sorteios, len(semana)))
    somas = semana[escolhidas].sum(axis=1)
    return np.percentile(somas[:, 0] / somas[:, 1], [2.5, 97.5])


def main():
    d = consumo.carregar()
    d = d[d.datetime < INICIO_DO_TESTE].reset_index(drop=True)
    d["mes"] = d.datetime.dt.to_period("M").astype(str)
    meses = [m for m in sorted(d.mes.unique()) if m >= "2021-12"]
    jeitos = {m: jeito_de_consumir(d[d.mes < m])[0] for m in meses}

    print("1. QUEM CAI EM CADA TIPO (0 = cai mais no descanso, 2 = cai menos)")
    empresa = d.groupby(UNIDADE).is_business.first()
    for m, u in jeitos.items():
        print(f"  para prever {m}:", {("empresa" if e else "residência", int(t)): int(n) for (e, t), n in u.groupby([empresa.rename("e"), "tipo"]).size().items()})

    def tabela(antes, mes):
        a, b = (d[q].join(jeitos[mes], on=UNIDADE) for q in (d.mes < antes, d.mes == mes))
        for x in (a, b):
            x["rotulo_corrigido"] = np.where(x.como_casa == 1, 0, x.is_business)  # empresa que consome como casa vira casa
        return a, b

    def colunas(tira=(), poe=()):
        return [c for c in consumo.COLUNAS if c not in tira] + list(poe)

    def um_modelo(cols):
        return lambda a, b: arvores.prever(arvores.treinar(a, cols, consumo.ESCALA), b, consumo.ESCALA)

    def um_por(coluna):
        def prever(a, b):
            a, b = (x.assign(**{coluna: x[coluna].fillna(-1)}) for x in (a, b))
            partes = []
            for v, y in b.groupby(coluna):
                treino = a[a[coluna] == v] if (a[coluna] == v).sum() > 5000 else a
                partes.append(um_modelo(colunas())(treino, y))
            return pd.concat(partes).reindex(b.index)
        return prever

    testes = {
        "modelo atual (empresa ou casa)": um_modelo(colunas()),
        "empresa com jeito de casa vira casa": um_modelo(colunas(["is_business"], ["rotulo_corrigido"])),
        "tipo no lugar de empresa ou casa": um_modelo(colunas(["is_business"], ["tipo"])),
        "+ tipo": um_modelo(colunas(poe=["tipo"])),
        "+ o jeito em números": um_modelo(colunas(poe=["cai_no_descanso", "dia_ou_noite"])),
        "+ qual é o grupo": um_modelo(colunas(poe=[UNIDADE])),
        "um modelo para empresa, outro para casa": um_por("is_business"),
        "um modelo por tipo": um_por("tipo"),
    }
    print("\n2. ERRO NO PERÍODO DE ESCOLHA. Ganho positivo = erra menos que o modelo atual")
    print("   A faixa diz onde o ganho fica em 95% das vezes. Se ela passa pelo zero, pode ser sorte.")
    base = None
    for nome, prever in testes.items():
        erro = pd.concat([(prever(*tabela(m, m)) - d.target[d.mes == m]).abs() for m in meses])
        base = erro if base is None else base
        ganho, e = base - erro, d.is_business[erro.index] == 1
        faixa = [faixa_do_ganho(ganho[q], d.datetime[ganho[q].index]) for q in (e | True, e)]
        mes_a_mes = ganho[e].groupby(d.mes).mean().round(1).tolist()
        print(f"{nome:40s} tudo {erro.mean():.2f} ({faixa[0][0]:+.2f} a {faixa[0][1]:+.2f}) | empresas {erro[e].mean():.2f} ({faixa[1][0]:+.2f} a {faixa[1][1]:+.2f}) | casas {erro[~e].mean():.2f} | ganho nas empresas por mês {mes_a_mes}", flush=True)


if __name__ == "__main__":
    main()
