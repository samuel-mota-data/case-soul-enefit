"""Linha de base: prever copiando o valor de um dia do passado, na mesma hora."""
import pandas as pd

SERIE = ["prediction_unit_id", "is_consumption", "datetime"]
ATRASO_MINIMO = 2  # às 11h de hoje, o último dia completo conhecido é ontem: 2 dias antes do previsto


def copiar(consumo: pd.DataFrame, dias: int) -> pd.Series:
    """Valor da mesma série e da mesma hora, `dias` antes. Vazio se esse dia não existe na base."""
    if dias < ATRASO_MINIMO:
        raise ValueError(f"Copiar de {dias} dia(s) antes é vazamento: o valor ainda não existe às 11h.")
    passado = consumo[[*SERIE, "target"]].rename(columns={"target": "copia"})
    passado["datetime"] = passado.datetime + pd.Timedelta(days=dias)
    return consumo[SERIE].merge(passado, on=SERIE, how="left", validate="one_to_one").copia.set_axis(consumo.index)
