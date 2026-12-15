import pandas as pd
import pytest

from enefit.linha_de_base import copiar


@pytest.fixture
def consumo():
    horas = pd.date_range("2022-01-01", periods=24 * 9, freq="h")
    um = pd.DataFrame({"prediction_unit_id": 1, "is_consumption": 1, "datetime": horas, "target": range(len(horas))})
    return pd.concat([um, um.assign(is_consumption=0, target=-1.0)], ignore_index=True).sample(frac=1, random_state=0)


@pytest.mark.parametrize("dias", [2, 7])
def test_copia_a_mesma_hora_da_mesma_serie(consumo, dias):
    puxa = consumo.assign(copia=copiar(consumo, dias)).query("is_consumption == 1").dropna()
    assert len(puxa) == 24 * (9 - dias)
    assert (puxa.target - puxa.copia == 24 * dias).all()


@pytest.mark.parametrize("dias", [0, 1])
def test_recusa_copiar_o_que_ainda_nao_existe(consumo, dias):
    with pytest.raises(ValueError, match="vazamento"):
        copiar(consumo, dias)
