import pandas as pd
import pytest

from enefit.linha_de_base import ATRASO_MINIMO, DIAS_ATE_O_MESMO_TIPO, copiar, linha_base, ultimo_do_mesmo_tipo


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


def test_o_mesmo_tipo_usa_o_ultimo_dia_conhecido():
    fim_de_semana = lambda dia: dia % 7 >= 5  # noqa: E731
    for dia, volta in DIAS_ATE_O_MESMO_TIPO.items():
        assert fim_de_semana(dia) == fim_de_semana(dia - volta)
        mais_novos = range(ATRASO_MINIMO, volta)
        assert all(fim_de_semana(dia) != fim_de_semana(dia - n) for n in mais_novos)


def test_o_mesmo_tipo_na_segunda_copia_a_sexta():
    horas = pd.date_range("2022-01-01", "2022-01-31 23:00", freq="h")
    consumo = pd.DataFrame({"prediction_unit_id": 1, "is_consumption": 1, "datetime": horas, "target": horas.day * 1.0})
    previsto = ultimo_do_mesmo_tipo(consumo)[consumo.datetime == "2022-01-17 14:00"]  # segunda
    assert previsto.tolist() == [14.0]  # sexta


@pytest.mark.parametrize("lado, empresa, copia", [
    (1, 0, [13, 14, 15]),  # casa: quinta, sexta e sábado. O domingo 16 ainda não acabou às 11h
    (1, 1, [12, 13, 14]),  # empresa: quarta, quinta e sexta
    (0, 0, range(9, 16)),  # sol na casa: os 7 dias até sábado
    (0, 1, [11, 12, 13, 14]),  # sol na empresa: terça a sexta
])
def test_na_segunda_cada_um_copia_do_seu_jeito(lado, empresa, copia):
    horas = pd.date_range("2022-01-03", "2022-01-31 23:00", freq="h")
    tudo = pd.concat([pd.DataFrame({"prediction_unit_id": 10 * l + e, "is_consumption": l, "is_business": e, "datetime": horas, "target": horas.day * 1.0})
                      for l in (0, 1) for e in (0, 1)], ignore_index=True)
    alvo = (tudo.datetime == "2022-01-17 14:00") & (tudo.is_consumption == lado) & (tudo.is_business == empresa)
    assert linha_base(tudo)[alvo].tolist() == [pytest.approx(sum(copia) / len(copia))]
