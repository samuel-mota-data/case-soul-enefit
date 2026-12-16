"""A base de clientes: quem some dela, quanto ela atrasa e quanto esse atraso custa.

Palpite: o cadastro que o modelo usa é o de 2 dias antes, então ele erra mais quando entram clientes novos.
Estaria errado se, nos dias 1 e 2 do mês, os grupos que não mudaram piorassem tanto quanto os que mudaram.
Precisa de dados/processados/previsoes_teste.parquet (scripts/medir_tudo.py).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ler import ler  # noqa: E402
from enefit.montar import GRUPO, PROCESSADOS  # noqa: E402

ATRASO = pd.Timedelta(days=2)
LADO = {0: "produção", 1: "consumo"}
GRUPO_QUE_CRESCEU = (13, 1, 3)  # condado, empresa, contrato


def leitura(c: pd.DataFrame, consumo: pd.DataFrame):
    total = c.groupby("date")[["eic_count", "installed_capacity"]].sum()
    salto = c.sort_values("date").groupby(GRUPO).date.diff().dt.days
    print(f"1. {len(c):,} linhas, {c.groupby(GRUPO).ngroups} grupos, sem vazio")
    print(f"  pontos de consumo: {total.eic_count.iloc[0]:,} -> {total.eic_count.iloc[-1]:,} | MW: {total.installed_capacity.iloc[0] / 1000:.0f} -> {total.installed_capacity.iloc[-1] / 1000:.0f}")
    print(f"  menor grupo: {c.eic_count.min()} pontos | vezes em que um grupo some e volta: {(salto > 1).sum()}")
    t = consumo.merge(c[[*GRUPO, "data_block_id", "installed_capacity"]], on=[*GRUPO, "data_block_id"], how="left")
    teste = t[t.datetime >= "2022-06-01"]
    sem = teste.installed_capacity.isna()
    print(f"  no ano de teste, linhas sem cadastro: {sem.sum():,} de {len(teste):,} ({teste.target[sem].sum() / teste.target.sum():.3%} da energia)")
    p = t[(t.is_consumption == 0) & (t.target > t.installed_capacity)]
    print(f"  horas em que a produção passou da potência do cadastro: {len(p)}, em {p.groupby(GRUPO).ngroups} grupos")


def com_cadastro_real(c: pd.DataFrame) -> pd.DataFrame:
    """Junta o cadastro que o modelo viu (D-2) e o do próprio dia, que só chega depois."""
    p = pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna()
    p = p.assign(dia=p.datetime.dt.normalize(), erro=(p.previsto - p.target).abs())
    visto = c.assign(dia=c.date + ATRASO).rename(columns={"installed_capacity": "visto"})[[*GRUPO, "dia", "visto"]]
    real = c.rename(columns={"date": "dia", "installed_capacity": "real"})[[*GRUPO, "dia", "real"]]
    p = p.merge(visto, on=[*GRUPO, "dia"], validate="many_to_one").merge(real, on=[*GRUPO, "dia"], validate="many_to_one")
    return p.assign(mudou=(p.real / p.visto - 1).abs(), lado=p.lado.map(LADO))


def erro_relativo(g) -> pd.Series:
    s = g[["erro", "target"]].sum()
    return s.erro / s.target * 100


def atraso(p: pd.DataFrame):
    print("\n2. O ATRASO CUSTA QUANTO? Por quanto a potência mudou nos 2 dias que o modelo não viu")
    faixa = pd.cut(p.mudou, [-1, 0.05, 0.2, 99], labels=["até 5%", "5 a 20%", "mais de 20%"])
    g = p.groupby(["lado", faixa], observed=True)
    partes = g[["erro", "target"]].sum()
    print(pd.DataFrame({"erro (% da energia)": erro_relativo(g), "parte do erro (%)": partes.erro / partes.erro.groupby("lado").transform("sum") * 100,
                        "parte da energia (%)": partes.target / partes.target.groupby("lado").transform("sum") * 100}).round(1).to_string())

    print("\n3. INÍCIO DO MÊS: o grupo que mudou piora mais que o que não mudou?")
    p = p.assign(mes=p.dia.dt.to_period("M"), quando=pd.cut(p.dia.dt.day, [0, 2, 9], labels=["dias 1 e 2", "dias 3 a 9"]))
    no_inicio = p[p.quando == "dias 1 e 2"].groupby([*GRUPO, "mes"]).mudou.max().gt(0.05).rename("grupo").reset_index()
    p = p.merge(no_inicio, on=[*GRUPO, "mes"]).dropna(subset=["quando"])
    p["grupo"] = p.grupo.map({True: "mudou mais de 5%", False: "não mudou"})
    print(erro_relativo(p.groupby(["lado", "grupo", "quando"], observed=True)).unstack().round(1).to_string())


def o_grupo_que_cresceu(c: pd.DataFrame, p: pd.DataFrame):
    condado, empresa, contrato = GRUPO_QUE_CRESCEU
    filtro = "county == @condado and is_business == @empresa and product_type == @contrato"
    cadastro = c.query(filtro).set_index("date").loc["2023-05-14":"2023-05-29", ["eic_count", "installed_capacity"]]
    todas = p[p.lado == "produção"]
    g = todas.query(filtro)
    dia = g.groupby("dia")[["target", "previsto"]].sum().join(cadastro).dropna()
    dia["kWh por kW"] = dia.target / dia.installed_capacity
    print("\n4. O GRUPO QUE CRESCEU 6 VEZES EM TRÊS DIAS (condado 13, empresas, contrato 3), produção")
    print(dia.loc["2023-05-14":].round(1).to_string())
    outros = todas.query("is_business == @empresa and product_type == @contrato and county != @condado")
    print("  kWh por kW instalado, por dia:")
    for nome, x in {"este grupo": g, "as outras empresas do mesmo contrato": outros}.items():
        por_dia = x.groupby("dia").target.sum() / x.drop_duplicates(["county", "dia"]).groupby("dia").real.sum()
        print(f"    {nome}: {por_dia['2023-05-01':'2023-05-15'].mean():.1f} de 1 a 15/05, {por_dia['2023-05-20':].mean():.1f} de 20 a 29/05")
    g = g[g.dia >= "2023-05-17"]
    print(f"  de 17 a 29/05: {g.erro.sum() / todas.erro.sum():.1%} do erro da produção no ano, {g.erro.sum() / todas[todas.dia >= '2023-05-17'].erro.sum():.0%} do erro desses dias")


def main():
    clientes, consumo = ler("clientes"), ler("consumo").dropna(subset=["target"])
    leitura(clientes, consumo)
    p = com_cadastro_real(clientes)
    atraso(p)
    o_grupo_que_cresceu(clientes, p)


if __name__ == "__main__":
    main()
