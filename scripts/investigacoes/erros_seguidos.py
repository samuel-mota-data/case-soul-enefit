"""O modelo erra dias seguidos para o mesmo lado. Dá para ver isso dois dias depois e corrigir? E a faixa, chega aos 80%?

A escolha é feita nas seis rodadas (dez/2021 a mai/2022). O ano de teste só mede o que foi escolhido.
Precisa de dados/processados/ideias_escolha.parquet (ideias_do_primeiro_lugar.py escolha) e previsoes_teste.parquet (medir_tudo.py).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit.ajuste import correcao, saldo  # noqa: E402
from enefit.confianca import CONFIANCA, PEDIDO, largura_da_faixa  # noqa: E402
from enefit.linha_de_base import ATRASO_MINIMO  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402

ONDE = {"tudo": lambda p: p.lado >= 0, "consumo das empresas": lambda p: (p.lado == 1) & (p.is_business == 1),
        "consumo das casas": lambda p: (p.lado == 1) & (p.is_business == 0), "produção": lambda p: p.lado == 0}


def por_hora(p: pd.DataFrame) -> pd.DataFrame:
    sinal = np.where(p.lado == 1, 1, -1) / 1000
    return p[["target", "linha_base", "previsto"]].mul(sinal, axis=0).groupby(p.datetime).sum()


def por_dia(x: pd.Series) -> pd.Series:
    return x.groupby(x.index.normalize()).mean()


def dentro(s: pd.DataFrame, previsto: pd.Series, **opcoes) -> tuple[float, float]:
    """% das horas dentro da faixa e a largura média. O primeiro mês fica de fora: a faixa ainda está juntando erros."""
    largura = largura_da_faixa(s.target, previsto, **opcoes)
    vale = largura.notna() & (s.index >= s.index[0] + pd.Timedelta(days=31))
    return ((s.target - previsto).abs() <= largura)[vale].mean() * 100, largura[vale].mean()


def sorte(antes: pd.Series, depois: pd.Series, sorteios: int = 4000) -> np.ndarray:
    """Onde o ganho médio fica em 95% dos sorteios. Sorteia semanas inteiras, porque dias vizinhos se parecem."""
    ganho = por_dia(antes - depois).to_numpy()
    n, r = len(ganho), np.random.default_rng(0)
    dias = (r.integers(0, n - 7, (sorteios, n // 7 + 1))[:, :, None] + np.arange(7)).reshape(sorteios, -1)[:, :n]
    return np.quantile(ganho[dias].mean(axis=1), [0.025, 0.975])


def trocar_no_alarme(s: pd.DataFrame) -> tuple[float, float, float]:
    """Nos dias em que a linha de base ganha na média de 7 dias, usar a linha de base: erro no período, e nesses dias antes e depois."""
    semana = pd.DataFrame({"m": por_dia((s.previsto - s.target).abs()), "b": por_dia((s.linha_base - s.target).abs())}).rolling(7).mean()
    aceso = (semana.m > semana.b).shift(ATRASO_MINIMO, fill_value=False).reindex(s.index.normalize()).to_numpy()
    trocado = (s.previsto.where(~aceso, s.linha_base) - s.target).abs()
    return trocado.mean(), (s.previsto - s.target).abs()[aceso].mean(), trocado[aceso].mean()


def main():
    escolha = pd.read_parquet(PROCESSADOS / "ideias_escolha.parquet").rename(columns={"nossas árvores e a rede": "previsto"})
    escolha = escolha.dropna(subset=["target", "linha_base"])
    teste = pd.read_parquet(PROCESSADOS / "previsoes_teste.parquet").dropna()
    s = por_hora(escolha)
    sem = (s.previsto - s.target).abs()

    print("1. O erro de um dia se repete? Correlação do erro médio do dia com o de dois dias antes, nas seis rodadas")
    partes = {nome: por_hora(escolha[filtro(escolha)]) for nome, filtro in ONDE.items()}
    print(pd.Series({nome: por_dia(x.previsto - x.target).asfreq("D").autocorr(2) for nome, x in partes.items()}).round(2).to_string())

    print(f"\n2. Erro do saldo nas seis rodadas (MWh por hora). Sem corrigir: {sem.mean():.3f}")
    linhas = {}
    for nome, x in partes.items():
        for dias in (2, 3, 4, 5):
            linhas[(nome, f"{dias} dias")] = {f"desconta {parte:.0%}": (s.previsto - correcao(x.target, x.previsto, dias, parte).reindex(s.index).fillna(0) - s.target).abs().mean()
                                             for parte in (0.25, 0.5, 0.75, 1)}
    print(pd.DataFrame(linhas).T.round(3).to_string())
    print("trocar pela linha de base quando o alarme acende: %.3f; nesses dias, de %.2f para %.2f" % trocar_no_alarme(s))

    c = saldo(escolha)
    print("\n3. A faixa nas seis rodadas: % dentro e largura média")
    print(f"como era, 30 dias pedindo 80%: {dentro(s, s.previsto, pedido=CONFIANCA)}")
    for dias in (45, 60):
        print(f"como era, {dias} dias: {dentro(s, s.previsto, dias=dias, pedido=CONFIANCA)}")
    for pedido in (0.80, 0.82, 0.83, 0.84, 0.85, 0.86):
        print(f"com a correção, 30 dias pedindo {pedido:.0%}: {dentro(s, c.previsto, pedido=pedido)}")

    t = saldo(teste)
    antes, depois, base = (t.sem_correcao - t.target).abs(), (t.previsto - t.target).abs(), (t.linha_base - t.target).abs()
    print(f"\n4. Ano de teste, com o que foi escolhido. Erro do saldo: {antes.mean():.3f} sem corrigir, {depois.mean():.3f} corrigindo")
    print(f"ganho em 95% dos sorteios: {sorte(antes, depois).round(3)}; dias com correção: {por_dia(t.corrigiu).ne(0).sum()} de {len(por_dia(t.corrigiu))}")
    bruto = t.assign(previsto=t.sem_correcao)
    tudo = (t.sem_correcao - correcao(t.target, t.sem_correcao, 4, 0.5) - t.target).abs().mean()
    print(f"primeira tentativa (o saldo inteiro, 4 dias seguidos): {tudo:.3f}")
    print("trocar pela linha de base quando o alarme acende: %.3f; nesses dias, de %.2f para %.2f" % trocar_no_alarme(bruto))
    for nome, previsto, pedido in (("como era", t.sem_correcao, CONFIANCA), ("agora", t.previsto, PEDIDO)):
        largura = largura_da_faixa(t.target, previsto, pedido=pedido)
        certo = ((t.target - previsto).abs() <= largura)[largura.notna()]
        print(f"faixa, {nome}: {certo.mean():.1%} dentro, largura média {largura.mean():.2f}; por mês {(certo.groupby(certo.index.to_period('M')).mean() * 100).round(0).astype(int).tolist()}")

    empresas = por_hora(teste[ONDE["consumo das empresas"](teste)])
    d = pd.DataFrame({"erro": por_dia(antes), "corrigindo": por_dia(depois), "linha de base": por_dia(base), "lado": por_dia(t.sem_correcao - t.target),
                      "empresas, real": por_dia(empresas.target), "empresas, previsto": por_dia(empresas.previsto), "corrigiu": por_dia(t.corrigiu)})
    print("\n5. 9 a 18 de dezembro de 2022, os dez dias seguidos de alarme\n" + d.loc["2022-12-09":"2022-12-18"].mean().round(2).to_string())
    print("\n6. A volta das festas, janeiro de 2023\n" + d.loc["2022-12-19":"2023-01-16"].round(2).to_string())
    print("média de 5 a 11 de janeiro\n" + d.loc["2023-01-05":"2023-01-11"].mean().round(2).to_string())
    e = partes["consumo das empresas"]
    print("\n7. O mesmo no inverno anterior: erro das empresas, por dia\n" + por_dia(e.previsto - e.target).loc["2021-12-31":"2022-01-12"].round(1).to_string())


if __name__ == "__main__":
    main()
