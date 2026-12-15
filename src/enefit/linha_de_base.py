"""Linha de base: prever copiando o valor de um dia do passado, na mesma hora."""
import pandas as pd

SERIE = ["prediction_unit_id", "is_consumption", "datetime"]
ATRASO_MINIMO = 2  # às 11h de hoje, o último dia completo conhecido é ontem: 2 dias antes do previsto
INICIO_DO_TESTE = pd.Timestamp("2022-06-01")  # daqui em diante só se mede, não se escolhe nada

# Linha de base: quantos dias voltar até o último dia conhecido do mesmo tipo (útil ou fim de semana).
# Segunda = 0. Segunda e terça copiam a sexta; sábado copia o domingo; domingo copia o domingo anterior.
DIAS_ATE_O_MESMO_TIPO = {0: 3, 1: 4, 2: 2, 3: 2, 4: 2, 5: 6, 6: 7}


def copiar(consumo: pd.DataFrame, dias: int) -> pd.Series:
    """Valor da mesma série e da mesma hora, `dias` antes. Vazio se esse dia não existe na base."""
    if dias < ATRASO_MINIMO:
        raise ValueError(f"Copiar de {dias} dia(s) antes é vazamento: o valor ainda não existe às 11h.")
    passado = consumo[[*SERIE, "target"]].rename(columns={"target": "copia"})
    passado["datetime"] = passado.datetime + pd.Timedelta(days=dias)
    return consumo[SERIE].merge(passado, on=SERIE, how="left", validate="one_to_one").copia.set_axis(consumo.index)


def regua(consumo: pd.DataFrame) -> pd.Series:
    """Copia o último dia conhecido do mesmo tipo."""
    dias = consumo.datetime.dt.day_of_week.map(DIAS_ATE_O_MESMO_TIPO)
    previsto = pd.Series(float("nan"), index=consumo.index)
    for n in sorted(set(DIAS_ATE_O_MESMO_TIPO.values())):
        previsto = previsto.where(dias != n, copiar(consumo, n))
    return previsto
