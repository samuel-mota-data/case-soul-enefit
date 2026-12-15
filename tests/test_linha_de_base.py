import pandas as pd
import pytest

from enefit.linha_de_base import ATRASO_MINIMO, DIAS_ATE_O_MESMO_TIPO, copiar, regua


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


def test_regua_usa_o_ultimo_dia_conhecido_do_mesmo_tipo():
    fim_de_semana = lambda dia: dia % 7 >= 5  # noqa: E731
    for dia, volta in DIAS_ATE_O_MESMO_TIPO.items():
        assert fim_de_semana(dia) == fim_de_semana(dia - volta)
        mais_novos = range(ATRASO_MINIMO, volta)
        assert all(fim_de_semana(dia) != fim_de_semana(dia - n) for n in mais_novos)


def test_regua_na_segunda_copia_a_sexta():
    horas = pd.date_range("2022-01-01", "2022-01-31 23:00", freq="h")
    consumo = pd.DataFrame({"prediction_unit_id": 1, "is_consumption": 1, "datetime": horas, "target": horas.day * 1.0})
    previsto = regua(consumo)[consumo.datetime == "2022-01-17 14:00"]  # segunda
    assert previsto.tolist() == [14.0]  # sexta
