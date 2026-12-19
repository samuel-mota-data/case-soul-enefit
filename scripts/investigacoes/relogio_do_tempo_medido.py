"""O tempo medido é confiável? Dois palpites, cada um com o que o derrubaria.

1. Há pontos com tempo de outro lugar. Estaria errado se o sol de madrugada aparecesse espalhado por todos os pontos.
2. O relógio dele não segue o horário de verão. Estaria errado se o melhor encaixe com a produção fosse o mesmo no
   verão e no inverno, ou se a previsão do tempo mostrasse o mesmo desvio.
3. Corrigir o relógio muda alguma conclusão ou o modelo?

Com `--modelo`, treina a produção de novo, mês a mês, com a neve corrigida (demora) e compara com a versão sem correção.
Com `--neve`, repete `neve.py` com o relógio corrigido.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, montar, producao  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, ultimo_do_mesmo_tipo as linha_base  # noqa: E402
from enefit.tratar import UNKNOWN  # noqa: E402

MEDIDO = "shortwave_radiation"
tempo_original = montar.tempo_medido


def tempo_corrigido() -> pd.DataFrame:
    """No inverno, o tempo medido volta 1 hora. Na hora que se repete em outubro, fica a primeira."""
    t = tempo_original()
    relogio = t.datetime.dt.tz_localize("Europe/Tallinn", ambiguous=False, nonexistent="shift_forward")
    inverno = relogio.map(lambda x: x.dst().total_seconds() == 0)
    t = t.assign(datetime=t.datetime - pd.to_timedelta(inverno.astype(int), unit="h"))
    return t.drop_duplicates(["county", "datetime"]).reset_index(drop=True)


def sol_de_madrugada():
    t = ler("tempo_medido", usecols=["datetime", "latitude", "longitude", MEDIDO])
    t[["latitude", "longitude"]] = t[["latitude", "longitude"]].round(1)
    madrugada = t[t.datetime.dt.month.isin([11, 12, 1, 2]) & (t.datetime.dt.hour < 6)]
    com_sol = (madrugada[MEDIDO] > 0).groupby([madrugada.latitude, madrugada.longitude]).mean()
    ruins = com_sol[com_sol > 0]
    print("1. SOL ENTRE 0h E 5h, DE NOVEMBRO A FEVEREIRO")
    print(f"  pontos com sol: {len(ruins)} de {len(com_sol)}")
    usados = ler("pontos").dropna(subset=["county"]).round(1).set_index(["latitude", "longitude"]).index
    for ponto, parte in ruins.items():
        print(f"  {ponto}: em {parte:.0%} das horas | usado no projeto: {'sim' if ponto in usados else 'não'}")


def melhor_encaixe():
    consumo = ler("consumo").dropna(subset=["target"])
    produziu = consumo[consumo.is_consumption == 0].groupby("datetime").target.sum()
    previsto = montar.tempo_previsto().drop_duplicates(["county", "forecast_datetime"]).rename(columns={"forecast_datetime": "datetime"})
    series = {
        "medido": tempo_original().query("county != @UNKNOWN").groupby("datetime")[MEDIDO].mean(),
        "previsto": previsto.query("county != @UNKNOWN").groupby("datetime")[producao.SOL].mean(),
    }
    linhas = {}
    for nome, sol in series.items():
        ligacao = pd.DataFrame({h: produziu.to_frame("p").join(sol.shift(h, freq="h").rename("s")).dropna()
                                .groupby(lambda d: d.to_period("M"))[["p", "s"]].apply(lambda x: x.p.corr(x.s)) for h in (-2, -1, 0, 1)})
        linhas[nome] = ligacao.idxmax(axis=1)
    print("\n2. QUANTAS HORAS MOVER O SOL PARA ELE ENCAIXAR NA PRODUÇÃO")
    print(pd.DataFrame(linhas).T.to_string())


def muda_a_neve():
    a, b = [montar.neve_acumulada(t, montar.HORAS_DE_NEVE) for t in (tempo_original(), tempo_corrigido())]
    x = a.merge(b, on=["county", "dia"])
    x = x[x.neve_x > 0]
    print("\n3. O QUE MUDA SE CORRIGIR")
    print(f"  neve em 96 horas: média {x.neve_x.mean():.2f} cm, diferença média {(x.neve_x - x.neve_y).abs().mean():.2f} cm")


def muda_a_regressao():
    d = montar.montar(0)
    d["linha_base"] = linha_base(d)
    for nome, tempo in {"como veio": tempo_original, "corrigido": tempo_corrigido}.items():
        x = d.merge(tempo()[["county", "datetime", MEDIDO]], on=["county", "datetime"], how="left", validate="many_to_one")
        x = x.dropna(subset=[producao.SOL, MEDIDO, "installed_capacity"])
        treino, teste = x[x.datetime < INICIO_DO_TESTE], x[x.datetime >= INICIO_DO_TESTE].dropna(subset=["linha_base"])
        erros = [(teste.target - producao.prever(treino, teste, MEDIDO, s, neve=None, memoria=None)).abs().mean() for s in (producao.SOL, MEDIDO)]
        print(f"  regressão, relógio {nome}: aprende com o medido {erros[0]:.1f} | medido nos dois {erros[1]:.1f}")


def muda_o_modelo():
    """Só a produção: o consumo não usa o tempo medido."""
    previsto = {}
    for nome, tempo in {"como veio": tempo_original, "corrigido": tempo_corrigido}.items():
        montar.tempo_medido = tempo
        d = producao.carregar()
        d["linha_base"] = linha_base(d)
        partes = []
        for mes in pd.period_range("2022-06", "2023-05", freq="M"):
            treino = d[d.datetime < mes.start_time]
            alvo = d[(d.datetime >= mes.start_time) & (d.datetime < (mes + 1).start_time)].dropna(subset=["linha_base"])
            modelo = arvores.treinar(treino, producao.COLUNAS)
            partes.append(alvo.assign(erro=(arvores.prever(modelo, alvo) - alvo.target).abs()))
        previsto[nome] = pd.concat(partes)
    montar.tempo_medido = tempo_original
    inverno = {n: p[p.datetime.dt.month.isin([11, 12, 1, 2, 3])] for n, p in previsto.items()}
    print("\n4. MODELO DA PRODUÇÃO, TREINADO A CADA MÊS")
    print(pd.DataFrame({"ano de teste": {n: p.erro.mean() for n, p in previsto.items()}, "nov a mar": {n: p.erro.mean() for n, p in inverno.items()}}).round(2).to_string())


def muda_o_teste_da_neve():
    import neve  # fica na mesma pasta

    print("\nNEVE.PY COM O RELÓGIO CORRIGIDO")
    neve.tempo_medido = tempo_corrigido
    neve.main()


def main():
    sol_de_madrugada()
    melhor_encaixe()
    muda_a_neve()
    muda_a_regressao()
    if "--modelo" in sys.argv:
        muda_o_modelo()
    if "--neve" in sys.argv:
        muda_o_teste_da_neve()


if __name__ == "__main__":
    main()
