"""Linha de base: prever copiando dias que já passaram, na mesma hora."""
import pandas as pd

from enefit.calendario import dia_de_descanso

SERIE = ["prediction_unit_id", "is_consumption", "datetime"]
ATRASO_MINIMO = 2  # às 11h de hoje, o último dia completo conhecido é ontem: 2 dias antes do previsto
INICIO_DO_TESTE = pd.Timestamp("2022-06-01")  # daqui em diante só se mede, não se escolhe nada

# A linha de base: cada perfil copia os dias que mais se parecem com ele. (is_consumption, is_business): (só dias do mesmo tipo?, quantos dias)
# Escolhido em scripts/investigacoes/que_dia_copiar.py, só com set/2021 a mai/2022.
POR_PERFIL = {
    (1, 0): (False, 3),  # consumo da casa: ela não fecha na folga, então valem os dias mais perto
    (1, 1): (True, 3),  # consumo da empresa: útil copia útil, folga copia folga
    (0, 0): (False, 7),  # produção da casa: segue o sol, que não sabe que dia é
    (0, 1): (True, 4),  # produção da empresa: na folga sobra mais energia para a rede
}

# A primeira linha de base: quantos dias voltar até o último dia conhecido do mesmo tipo (útil ou fim de semana).
# Segunda = 0. Segunda e terça copiam a sexta; sábado copia o domingo; domingo copia o domingo anterior.
DIAS_ATE_O_MESMO_TIPO = {0: 3, 1: 4, 2: 2, 3: 2, 4: 2, 5: 6, 6: 7}


def copiar(consumo: pd.DataFrame, dias: int) -> pd.Series:
    """Valor da mesma série e da mesma hora, `dias` antes. Vazio se esse dia não existe na base."""
    if dias < ATRASO_MINIMO:
        raise ValueError(f"Copiar de {dias} dia(s) antes é vazamento: o valor ainda não existe às 11h.")
    passado = consumo[[*SERIE, "target"]].rename(columns={"target": "copia"})
    passado["datetime"] = passado.datetime + pd.Timedelta(days=dias)
    return consumo[SERIE].merge(passado, on=SERIE, how="left", validate="one_to_one").copia.set_axis(consumo.index)


def ultimo_do_mesmo_tipo(consumo: pd.DataFrame) -> pd.Series:
    """Copia o último dia conhecido do mesmo tipo. Foi a linha de base até 16/12/2026; as investigações antigas usam esta."""
    dias = consumo.datetime.dt.day_of_week.map(DIAS_ATE_O_MESMO_TIPO)
    previsto = pd.Series(float("nan"), index=consumo.index)
    for n in sorted(set(DIAS_ATE_O_MESMO_TIPO.values())):
        previsto = previsto.where(dias != n, copiar(consumo, n))
    return previsto


def por_dia(d: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por dia, uma coluna por unidade e hora. Só serve para um lado: ou consumo, ou produção."""
    chave = [d.datetime.dt.normalize().rename("dia"), d.prediction_unit_id, d.datetime.dt.hour.rename("hora")]
    return d.target.groupby(chave).first().unstack(["prediction_unit_id", "hora"]).asfreq("D")


def para_linhas(d: pd.DataFrame, tabela: pd.DataFrame) -> pd.Series:
    chave = pd.MultiIndex.from_arrays([d.datetime.dt.normalize(), d.prediction_unit_id, d.datetime.dt.hour])
    return pd.Series(tabela.stack(["prediction_unit_id", "hora"]).reindex(chave).to_numpy(), index=d.index)


def mesma_hora(d: pd.DataFrame, vezes: int, mesmo_tipo: bool = True) -> pd.Series:
    """Média da mesma hora nos últimos `vezes` dias já conhecidos, até D-2.

    Com `mesmo_tipo`, dia útil só olha dia útil, e descanso (fim de semana ou feriado) só olha descanso.
    """
    dias = por_dia(d)
    tipo = pd.Series(dia_de_descanso(pd.Series(dias.index)).to_numpy() if mesmo_tipo else 0, index=dias.index)
    partes = []
    for t in sorted(tipo.unique()):
        medias = dias[tipo == t].rolling(vezes, min_periods=1).mean()
        conhecidas = medias.reindex(dias.index).ffill(limit=10).shift(ATRASO_MINIMO, freq="D")
        partes.append(conhecidas.reindex(dias.index)[tipo == t])
    return para_linhas(d, pd.concat(partes).sort_index())


def linha_base(d: pd.DataFrame) -> pd.Series:
    """A previsão que o modelo tem que bater: cada lado e cada tipo de cliente copia os dias que mais se parecem com ele (`POR_PERFIL`)."""
    previsto = pd.Series(float("nan"), index=d.index)
    for (lado, empresa), (mesmo_tipo, vezes) in POR_PERFIL.items():
        parte = d[(d.is_consumption == lado) & (d.is_business == empresa)]
        if len(parte):
            previsto[parte.index] = mesma_hora(parte, vezes, mesmo_tipo)
    return previsto
