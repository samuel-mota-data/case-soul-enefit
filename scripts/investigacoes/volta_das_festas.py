"""Por que o modelo prevê pouco consumo das empresas no começo de janeiro? A memória está cheia de dias de festa?

Teste: de 2 a 15 de janeiro, a memória pula os dias de 24 de dezembro a 1º de janeiro, e usa os de antes. Se o erro cair, era isso.
Só o LightGBM, no consumo. Leva uns 3 minutos. Precisa de dados/processados/tabela_1.parquet (enefit.servico).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, consumo  # noqa: E402
from enefit.calendario import dia_de_descanso  # noqa: E402
from enefit.linha_de_base import ATRASO_MINIMO, para_linhas, por_dia  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402
from enefit.producao import SOL  # noqa: E402

MEMORIA = [consumo.ESCALA, "ritmo", "mudou_frio", "mudou_sol"]
RODADAS = [(str(m.start_time), str((m + 1).start_time)) for m in pd.period_range("2021-12", "2022-05", freq="M")]


def e_festa(dias: pd.DatetimeIndex):
    return ((dias.month == 12) & (dias.day >= 24)) | ((dias.month == 1) & (dias.day == 1))


def lembrar(d: pd.DataFrame, coluna: str) -> pd.Series:
    """Como `mesma_hora`, mas sem os dias de festa."""
    dias = por_dia(d.assign(target=d[coluna]))
    tipo = pd.Series(dia_de_descanso(pd.Series(dias.index)).to_numpy(), index=dias.index)
    partes = []
    for t in (0, 1):
        medias = dias[(tipo == t) & ~e_festa(dias.index)].rolling(consumo.DIAS_LEMBRADOS, min_periods=1).mean()
        partes.append(medias.reindex(dias.index).ffill(limit=21).shift(ATRASO_MINIMO, freq="D").reindex(dias.index)[tipo == t])
    return para_linhas(d, pd.concat(partes).sort_index())


def nivel(d: pd.DataFrame) -> pd.Series:
    """Como `nivel_recente`, mas com os últimos 7 dias que não são de festa."""
    diario = por_dia(d).T.groupby("prediction_unit_id").mean().T
    medias = diario[~e_festa(diario.index)].rolling(7, min_periods=1).mean().reindex(diario.index).ffill(limit=21).shift(ATRASO_MINIMO, freq="D").stack()
    chave = pd.MultiIndex.from_arrays([d.datetime.dt.normalize(), d.prediction_unit_id])
    return pd.Series(medias.reindex(chave).to_numpy(), index=d.index)


def sem_festas(d: pd.DataFrame) -> pd.DataFrame:
    n = pd.DataFrame({consumo.ESCALA: nivel(d)})
    n["ritmo"] = lembrar(d, "target") / n[consumo.ESCALA].where(n[consumo.ESCALA] > 0)
    n["mudou_frio"], n["mudou_sol"] = d.temperature - lembrar(d, "temperature"), d[SOL] - lembrar(d, SOL)
    volta = (d.datetime.dt.month == 1) & d.datetime.dt.day.between(2, 15) & n.notna().all(axis=1)
    novo = d.copy()
    novo.loc[volta, MEMORIA] = n.loc[volta, MEMORIA]
    return novo


def prever(d: pd.DataFrame, periodos) -> pd.Series:
    partes = []
    for inicio, fim in periodos:
        alvo = d[(d.datetime >= inicio) & (d.datetime < fim)]
        modelo = arvores.treinar(d[d.datetime < inicio], consumo.COLUNAS, consumo.ESCALA)
        partes.append(pd.Series(arvores.prever(modelo, alvo, consumo.ESCALA), index=alvo.index))
    return pd.concat(partes)


def main():
    d = pd.read_parquet(PROCESSADOS / "tabela_1.parquet")
    for nome, periodos in (("seis rodadas", RODADAS), ("ano de teste", [("2022-06-01", "2023-06-01")])):
        linhas = {}
        for memoria, tabela in (("como é hoje", d), ("sem os dias de festa", sem_festas(d))):
            erro = (prever(tabela, periodos) - d.target).dropna()
            das_empresas = erro[d.is_business.reindex(erro.index) == 1]
            hora = das_empresas.groupby(d.datetime.reindex(das_empresas.index)).sum() / 1000
            volta = hora[(hora.index.month == 1) & (hora.index.day >= 2) & (hora.index.day <= 15)]
            linhas[memoria] = {"consumo, por unidade (kWh)": erro.abs().mean(), "empresas somadas (MWh)": hora.abs().mean(), "empresas, 2 a 15 de janeiro (MWh)": volta.abs().mean()}
        print(f"\n{nome}\n" + pd.DataFrame(linhas).round(2).to_string(), flush=True)


if __name__ == "__main__":
    main()
