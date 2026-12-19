"""Dizer ao LightGBM que tipo de produtor é cada um diminui o erro?

O tipo é aprendido só com o passado de cada previsão. Produtor sem história fica sem tipo.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grupos_de_produtores import UNIDADE, carregar as carregar_medido, efeito, k_medias  # noqa: E402
from lightgbm_producao import COM_CEU  # noqa: E402
from periodos_do_ano import INICIO_DO_TESTE, tabela  # noqa: E402

from enefit import arvores  # noqa: E402


def comportamento(medido, ate, k=3):
    """Rendimento, efeito do descanso e grupo de cada produtor, só com o que veio antes de `ate`."""
    d = medido[medido.mes < ate]
    somas = d.groupby(UNIDADE)[["target", "energia"]].sum()
    u = pd.DataFrame({"rende": somas.target / somas.energia,
                      "descanso_dele": {n: efeito(x, "dia_de_descanso", minimo=5) for n, x in d.groupby(UNIDADE)}}).dropna()
    x = u.clip(u.quantile(0.05), u.quantile(0.95), axis=1)
    x = ((x - x.mean()) / x.std()).to_numpy()
    return u.assign(tipo=((x[:, None] - k_medias(x, k)) ** 2).sum(2).argmin(1))


def main():
    d, _ = tabela()
    d["kw_por_ponto"] = d.installed_capacity / d.eic_count
    escolha, teste = d[d.datetime < INICIO_DO_TESTE], d[(d.datetime >= INICIO_DO_TESTE) & d.linha_base.notna()]
    meses = [m for m in sorted(escolha.ym.unique()) if m >= "2021-12"]
    medido = carregar_medido()
    tipos = {m: comportamento(medido, m) for m in [*meses, "2022-06"]}

    testes = {
        "sem grupos": [],
        "+ tamanho (kW por ponto)": ["kw_por_ponto"],
        "+ tipo de produtor (3 grupos)": ["tipo"],
        "+ comportamento em números": ["rende", "descanso_dele"],
        "+ cada produtor com seu número": [UNIDADE],
    }
    for nome, extras in testes.items():
        def prever(a, b, mes, extras=extras):
            a, b = (x.join(tipos[mes], on=UNIDADE) for x in (a, b))
            categorias = [c for c in extras if c in ("tipo", UNIDADE)]
            a, b = (x.astype({c: "category" for c in categorias}) for x in (a, b))
            for c in categorias:
                b[c] = b[c].cat.set_categories(a[c].cat.categories)
            return arvores.prever(arvores.treinar(a, [*COM_CEU, *extras]), b)

        mes_a_mes = pd.concat([prever(escolha[escolha.ym < m], escolha[escolha.ym == m], m) for m in meses])
        erros = [(d.target[p.index] - p).abs() for p in (mes_a_mes, prever(escolha, teste, "2022-06"))]
        empresa = teste.is_business == 1
        print(f"{nome:32s} escolha {erros[0].mean():.2f} | teste {erros[1].mean():.2f} | empresa {erros[1][empresa].mean():.2f} | residência {erros[1][~empresa].mean():.2f}", flush=True)


if __name__ == "__main__":
    main()
