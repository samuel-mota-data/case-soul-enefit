"""Duas perguntas sobre os dias de erro seguido, usando em cada dia só o que já existia às 11h da véspera.

1. Depois de dois dias de erro, vale trocar o modelo pela linha de base?
2. Dá para avisar o modelo das festas antes? A data está no calendário. O tamanho é aprendido no inverno de 2021 (seis rodadas)
   e medido no de 2022 (ano de teste), que não participou da conta.

Precisa de dados/processados/ideias_escolha.parquet (ideias_do_primeiro_lugar.py escolha) e previsoes_teste.parquet (medir_tudo.py).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ajuste import FESTAS, correcao, fator_das_festas, saldo  # noqa: E402
from enefit.linha_de_base import ATRASO_MINIMO  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402
from erros_seguidos import por_dia, por_hora, sorte  # noqa: E402

TODO_INVERNO = pd.Timestamp("2021-09-01")


def dois_seguidos(dias: pd.Series, horas: pd.DatetimeIndex) -> np.ndarray:
    """Verdadeiro nos dias em que a regra já sabe, às 11h da véspera, de dois dias seguidos com a marca: D-3 e D-2."""
    marca = dias.astype(float).asfreq("D").rolling(2).sum() == 2
    return marca.shift(ATRASO_MINIMO, freq="D").reindex(horas.normalize(), fill_value=False).to_numpy()


def trocar_pela_linha_de_base(p: pd.DataFrame) -> pd.DataFrame:
    s, e = por_hora(p), por_hora(p[(p.lado == 1) & (p.is_business == 1)])
    e = e.reindex(s.index).fillna(0)
    erro, lado = (s.previsto - s.target).abs(), por_dia(e.previsto - e.target)
    perdeu = por_dia(erro) > por_dia((s.linha_base - s.target).abs())
    seguidos = dois_seguidos(lado > 0, s.index) | dois_seguidos(lado < 0, s.index)
    casos = {
        "o modelo perde da linha de base: troca o saldo todo": (dois_seguidos(perdeu, s.index), s.linha_base),
        "as empresas erram para o mesmo lado: troca as empresas": (seguidos, s.previsto - e.previsto + e.linha_base),
        "as empresas erram para o mesmo lado: desconta metade": (seguidos, s.previsto - correcao(e.target, e.previsto)),
    }
    linhas = {"só o modelo": {"erro no período": erro.mean()}}
    for nome, (liga, outro) in casos.items():
        novo = (s.previsto.where(~liga, outro) - s.target).abs()
        linhas[nome] = {"erro no período": novo.mean(), "dias": liga.sum() / 24, "nesses dias, o modelo": erro[liga].mean(), "nesses dias, a troca": novo[liga].mean(),
                        "5 a 11 de janeiro": novo[(novo.index.month == 1) & (novo.index.day >= 5) & (novo.index.day <= 11)].mean()}
    linhas["só o modelo"]["5 a 11 de janeiro"] = erro[(erro.index.month == 1) & (erro.index.day >= 5) & (erro.index.day <= 11)].mean()
    return pd.DataFrame(linhas).T.round(3)


def main():
    escolha = pd.read_parquet(PROCESSADOS / "ideias_escolha.parquet").rename(columns={"nossas árvores e a rede": "previsto"}).dropna(subset=["target", "linha_base"])
    teste = pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna()
    for nome, p in (("seis rodadas", escolha), ("ano de teste", teste)):
        print(f"\n1. Trocar ou corrigir, {nome} (erro do saldo, MWh por hora)\n" + trocar_pela_linha_de_base(p).to_string())

    print("\n2. Quanto as empresas consumiram, em relação ao previsto")
    invernos = {}
    for nome, p in (("2021/22", escolha), ("2022/23", teste)):
        e = por_hora(p[(p.lado == 1) & (p.is_business == 1)])
        fase = fator_das_festas(e.index, desde=TODO_INVERNO)
        invernos[nome] = {f"{a[1]}/{a[0]} a {b[1]}/{b[0]}": e.target[fase == f].sum() / e.previsto[fase == f].sum() for a, b, f in FESTAS}
    print(pd.DataFrame(invernos).round(3).to_string())

    s = saldo(teste)
    e = por_hora(teste[(teste.lado == 1) & (teste.is_business == 1)])
    so_corrige = s.sem_correcao - correcao(e.target, e.previsto).reindex(s.index).fillna(0)
    erros = pd.DataFrame({"modelo": s.sem_correcao, "linha de base": s.linha_base, "só a correção": so_corrige, "aviso e correção": s.previsto}).sub(s.target, axis=0).abs()
    fator = fator_das_festas(s.index)
    print("\n3. Erro do saldo no inverno que não participou da conta (MWh por hora)")
    linhas = {f"{a[1]}/{a[0]} a {b[1]}/{b[0]}": erros[(fator == f).to_numpy()].mean() for a, b, f in FESTAS}
    linhas |= {"23/12 a 9/1": erros[s.festas].mean(), "10 a 16/1": erros.loc["2023-01-10":"2023-01-16"].mean(), "ano de teste": erros.mean()}
    print(pd.DataFrame(linhas).T.round(3).to_string())
    for antes in ("modelo", "só a correção"):
        print(f"ganho sobre '{antes}' em 95% dos sorteios:", sorte(erros[antes], erros["aviso e correção"]).round(3))
    dia = erros.groupby(erros.index.normalize()).mean().assign(**{"empresas, real": por_dia(e.target), "empresas, modelo": por_dia(e.previsto), "ajuste": por_dia(s.corrigiu)})
    print("\n4. Dia a dia\n" + dia.loc["2022-12-20":"2023-01-16"].round(1).to_string())


if __name__ == "__main__":
    main()
