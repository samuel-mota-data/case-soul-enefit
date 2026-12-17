"""O palpite mais simples é copiar dias que já passaram. Quais dias, e quantos?

Duas famílias: os dias mais perto, de qualquer tipo, ou os mais perto do mesmo tipo (útil ou descanso, com feriado).
Na segunda, por exemplo: sexta e sábado, ou quinta e sexta. O domingo não vale: às 11h dele, ele ainda não acabou.
As escolhas usam só set/2021 a mai/2022. O ano seguinte só confere.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.calendario import dia_de_descanso  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import ATRASO_MINIMO, INICIO_DO_TESTE  # noqa: E402
from enefit.montar import tempo_medido  # noqa: E402

PICO = pd.Timestamp("2022-08-17")  # o dia do preço de 4.000 €/MWh
QUANTOS = (1, 2, 3, 4, 5, 7, 10, 14)
PERTO, TIPO = "mais perto", "mesmo tipo"


def por_dia(d: pd.DataFrame, coluna: str, valor: str) -> pd.DataFrame:
    """Uma linha por dia, uma coluna por série e hora."""
    tabela = d.pivot_table(index=d.datetime.dt.normalize().rename("dia"), columns=[coluna, d.datetime.dt.hour.rename("hora")], values=valor)
    return tabela.asfreq("D")


def copiar(dias: pd.DataFrame, familia: str, n: int, sem: pd.Timestamp | None = None) -> pd.DataFrame:
    """Média da mesma hora nos `n` últimos dias conhecidos da família. `sem` é um dia que não pode ser copiado."""
    descanso = dia_de_descanso(pd.Series(dias.index)).to_numpy()
    previsto = np.full(dias.shape, np.nan)
    for i in range(len(dias)):
        fontes = [j for j in range(i - ATRASO_MINIMO, -1, -1) if dias.index[j] != sem and (familia == PERTO or descanso[j] == descanso[i])][:n]
        if len(fontes) == n:
            previsto[i] = np.nanmean(dias.to_numpy()[fontes], axis=0)
    return pd.DataFrame(previsto, dias.index, dias.columns)


def erros(dias: pd.DataFrame, quantos=QUANTOS) -> dict:
    """Erro absoluto de cada regra, só nas horas em que todas conseguem prever."""
    e = {(f, n): (copiar(dias, f, n) - dias).abs() for f in (PERTO, TIPO) for n in quantos}
    vale = np.logical_and.reduce([x.notna() for x in e.values()])
    return {k: x.where(vale) for k, x in e.items()}


def media(x: pd.DataFrame) -> float:
    return float(np.nanmean(x.to_numpy()))


def main():
    t = ler("consumo").dropna(subset=["target"])
    empresa = t.groupby("prediction_unit_id").is_business.first()
    periodos = {"escolha": lambda i: i < INICIO_DO_TESTE, "conferência": lambda i: i >= INICIO_DO_TESTE}
    series = {"consumo": por_dia(t[t.is_consumption == 1], "prediction_unit_id", "target"),
              "produção": por_dia(t[t.is_consumption == 0], "prediction_unit_id", "target")}
    e = {nome: erros(d) for nome, d in series.items()}

    def de(x, quem):
        return x.loc[:, [empresa[u] == quem for u in x.columns.get_level_values(0)]]

    print("1. QUANTOS DIAS, E DE QUAL FAMÍLIA? Erro médio por hora (kWh)")
    for nome in series:
        for quem, rotulo in ((0, "casas"), (1, "empresas")):
            tabela = {(p, f): [media(de(e[nome][f, n], quem)[lambda x: corte(x.index)]) for n in QUANTOS] for p, corte in periodos.items() for f in (PERTO, TIPO)}
            print(f"\n{nome}, {rotulo}\n{pd.DataFrame(tabela, index=QUANTOS).round(1).T.to_string()}")

    sol = tempo_medido()[["county", "datetime", "shortwave_radiation"]]
    es = erros(por_dia(sol, "county", "shortwave_radiation"))
    tabela = {(p, f): [media(es[f, n][lambda x: corte(x.index)]) for n in QUANTOS] for p, corte in periodos.items() for f in (PERTO, TIPO)}
    print(f"\nsol medido, por condado (W/m²)\n{pd.DataFrame(tabela, index=QUANTOS).round(1).T.to_string()}")

    print("\n2. UNIDADE POR UNIDADE, com 3 dias: em quantas os mais perto erram menos que os do mesmo tipo?")
    for nome in series:
        ganha = {p: por_unidade(e[nome][PERTO, 3], corte) / por_unidade(e[nome][TIPO, 3], corte) for p, corte in periodos.items()}
        r = pd.DataFrame(ganha).assign(empresa=empresa)
        for quem, rotulo in ((0, "casas"), (1, "empresas")):
            x = r[r.empresa == quem]
            a, b = x["escolha"] < 1, x["conferência"] < 1
            print(f"  {nome}, {rotulo}: {a.sum()} de {x['escolha'].notna().sum()} na escolha; {b.sum()} de {x['conferência'].notna().sum()} na conferência; nas duas: {(a & b).sum()}"
                  + (f" (unidades {x.index[a & b].tolist()}; só na escolha {x.index[a & ~b].tolist()})" if quem and nome == "consumo" else ""))

    print("\n3. SÓ AS SEGUNDAS ÚTEIS, consumo: quinta e sexta, ou sexta e sábado? Erro em % do consumo médio")
    c = series["consumo"]
    segunda = (c.index.dayofweek == 0) & (dia_de_descanso(pd.Series(c.index)).to_numpy() == 0)
    for quem, rotulo in ((0, "casas"), (1, "empresas")):
        for p, corte in periodos.items():
            m = segunda & corte(c.index)
            vale = e["consumo"][TIPO, 2].notna()
            normal = media(de(c.where(vale), quem)[m])
            print(f"  {rotulo}, {p}: quinta e sexta {media(de(e['consumo'][TIPO, 2], quem)[m]) / normal:.1%}; sexta e sábado {media(de(e['consumo'][PERTO, 2], quem)[m]) / normal:.1%}")

    print("\n4. O SOL NÃO SABE QUE DIA É. A PRODUÇÃO DA EMPRESA SABE? Energia mandada para a rede por unidade de sol, descanso / dia útil")
    sol_do_dia = sol.groupby(sol.datetime.dt.normalize()).shortwave_radiation.mean()
    for quem, rotulo in ((0, "casas"), (1, "empresas")):
        d = pd.DataFrame({"mandou": de(series["produção"], quem).sum(axis=1), "sol": sol_do_dia}).dropna()
        for p, corte in periodos.items():
            x = d[corte(d.index)]
            soma = x.groupby([x.index.to_period("M"), dia_de_descanso(pd.Series(x.index)).to_numpy()]).sum()
            r = (soma.mandou / soma.sol).unstack()
            r = r[1] / r[0]
            print(f"  {rotulo}, {p}: {r.median():.2f} (acima de 1 em {(r > 1).sum()} de {len(r)} meses)")

    print("\n5. A RÉGUA: erro com consumo e produção juntos")
    casos = [(nome, quem) for nome in series for quem in (0, 1)]
    escolhida = {}
    for nome, quem in casos:
        ordem = sorted((media(de(x, quem)[lambda y: periodos["escolha"](y.index)]), k) for k, x in e[nome].items())
        escolhida[nome, quem] = ordem[0][1]
        print(f"  {nome}, {'empresas' if quem else 'casas'}, as 3 melhores na escolha:", "; ".join(f"{n} {f} {v:.2f}" for v, (f, n) in ordem[:3]))

    def por_semana(regras: dict, corte) -> pd.DataFrame:
        partes = [de(e[nome][regras[nome, quem]], quem) for nome, quem in casos]
        dia = sum(pd.DataFrame({"erro": x.sum(axis=1), "horas": x.notna().sum(axis=1)}) for x in partes)
        semana = dia[corte(dia.index)].groupby(pd.Grouper(freq="W")).sum()
        return semana[semana.horas > 0]

    UM, TRES = {k: (TIPO, 1) for k in casos}, {k: (TIPO, 3) for k in casos}
    # na produção das empresas houve empate na escolha; desempata o motivo do item 4, visto também só na escolha
    SEPARADA = {("consumo", 0): (PERTO, 3), ("consumo", 1): (TIPO, 3), ("produção", 0): (PERTO, 7), ("produção", 1): (TIPO, 4)}
    reguas = {"último dia conhecido": {k: (PERTO, 1) for k in casos}, "último do mesmo tipo": UM, "3 do mesmo tipo": TRES,
              "por perfil": SEPARADA, "menor erro na escolha, sem motivo": escolhida}
    for rotulo, regras in reguas.items():
        print(f"  {rotulo}:", {p: round(float(s.erro.sum() / s.horas.sum()), 1) for p, corte in periodos.items() for s in [por_semana(regras, corte)]})
    sorteio = np.random.default_rng(0)
    for rotulo, antes, depois in (("copiar 3 em vez de 1", UM, TRES), ("separar os jeitos", TRES, SEPARADA)):
        a, b = (por_semana(x, periodos["conferência"]) for x in (antes, depois))
        i = sorteio.integers(0, len(a), (5000, len(a)))
        ganho = 1 - (b.erro.to_numpy()[i].sum(1) / b.horas.to_numpy()[i].sum(1)) / (a.erro.to_numpy()[i].sum(1) / a.horas.to_numpy()[i].sum(1))
        print(f"  {rotulo}: ganho de {np.median(ganho):.1%}, entre {np.percentile(ganho, 2.5):.1%} e {np.percentile(ganho, 97.5):.1%} ao sortear as {len(a)} semanas da conferência")

    print("\n6. E SE O DIA DO PREÇO DE 4.000 € NÃO PUDER SER COPIADO? Consumo, ano de conferência")
    for f, n in ((TIPO, 1), (TIPO, 3)):
        com, fora = ((copiar(c, f, n, sem) - c).abs() for sem in (None, PICO))
        mudou = com.index[(com.fillna(0) != fora.fillna(0)).any(axis=1)]
        conf = com.index >= INICIO_DO_TESTE
        print(f"  {n} do {f}: com o dia {media(com[conf]):.2f}; sem ele {media(fora[conf]):.2f}; muda a previsão de {len(mudou)} dias")
    total = c.sum(axis=1) / 1000
    uteis = total[(abs((total.index - PICO).days) <= 30) & (dia_de_descanso(pd.Series(total.index)).to_numpy() == 0)]
    print(f"  consumo do dia: {total[PICO]:.0f} MWh; dia útil típico dos 60 em volta: {uteis.median():.0f}; posição {(uteis < total[PICO]).sum() + 1} de {len(uteis)}")

    print("\n7. ONDE O ERRO MORA? Consumo, copiando o último dia conhecido, só na escolha")
    x = e["consumo"][PERTO, 1]
    x = x[periodos["escolha"](x.index)]
    real = c.reindex(x.index).where(x.notna())
    for quem, rotulo in ((0, "casas"), (1, "empresas")):
        erro, normal = (de(y, quem).sum(axis=1).groupby(y.index.dayofweek).sum() for y in (x, real))
        print(f"  {rotulo}, % do consumo de segunda a domingo:", (100 * erro / normal).round(0).astype(int).tolist())
    peso = x.sum().groupby(level=0).sum().sort_values(ascending=False)
    maiores = peso.index[:5]
    print(f"  as 5 unidades que mais pesam: {maiores.tolist()}, {100 * peso[maiores].sum() / peso.sum():.0f}% do erro; são empresas: {bool(empresa[maiores].all())}")


def por_unidade(x: pd.DataFrame, corte) -> pd.Series:
    """Erro médio de cada unidade no período."""
    return x[corte(x.index)].T.groupby(level=0).mean().mean(axis=1)


if __name__ == "__main__":
    main()
