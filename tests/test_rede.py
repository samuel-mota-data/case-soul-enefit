import numpy as np
import pandas as pd
import pytest

pytest.importorskip("torch", reason="a rede é um estudo à parte: pip install -r requirements-rede.txt")
from enefit.rede import Modelo  # noqa: E402

COLUNAS = ["sol", "hora", "prediction_unit_id"]
RAPIDO = {"voltas": 15, "neuronios": 16, "dropout": 0.0, "dias_por_vez": 8}


@pytest.fixture(scope="module")
def painel():
    """Duas unidades de tamanhos bem diferentes. As duas rendem metade do sol, por kW."""
    horas = pd.date_range("2022-05-01", periods=24 * 40, freq="h")
    partes = [pd.DataFrame({"prediction_unit_id": u, "datetime": horas, "potencia": kw}) for u, kw in ((1, 10.0), (2, 1000.0))]
    d = pd.concat(partes, ignore_index=True)
    d["hora"] = d.datetime.dt.hour
    d["sol"] = np.clip(np.sin((d.hora - 6) / 12 * np.pi), 0, None) * (0.5 + 0.5 * np.sin(d.datetime.dt.day))
    return d.assign(target=0.5 * d.sol * d.potencia)


@pytest.mark.parametrize("formato", ["simples", "gru"])
def test_aprende_o_rendimento_nas_duas_escalas(painel, formato):
    modelo = Modelo(painel, COLUNAS, "potencia", formato=formato, **RAPIDO)
    previsto = modelo.prever(painel)
    assert modelo.historico[-1] < modelo.historico[0] / 2  # o erro cai a cada volta
    for _, g in painel.groupby("prediction_unit_id"):
        assert (previsto[g.index] - g.target).abs().mean() < 0.25 * g.target.mean()


def test_a_ordem_das_linhas_e_a_hora_que_falta_nao_atrapalham(painel):
    modelo = Modelo(painel, COLUNAS, "potencia", formato="gru", **RAPIDO)
    sem_3h = painel[painel.hora != 3]  # o dia da mudança de horário tem uma hora a menos
    inteiro, baralhado = modelo.prever(sem_3h), modelo.prever(sem_3h.sample(frac=1, random_state=0))
    assert len(inteiro) == len(sem_3h)
    pd.testing.assert_series_equal(inteiro, baralhado.sort_index())


def test_unidade_nova_recebe_previsao(painel):
    modelo = Modelo(painel, COLUNAS, "potencia", formato="simples", **RAPIDO)
    previsto = modelo.prever(painel[painel.prediction_unit_id == 1].assign(prediction_unit_id=99))
    assert previsto.notna().all() and (previsto >= 0).all()
