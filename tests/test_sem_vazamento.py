"""A prova de que o modelo não espia: estraga o que ainda não existia às 11h da véspera e confere que nada muda."""
import pandas as pd
import pytest

from enefit.consumo import mesma_hora, nivel_recente
from enefit.ler import BRUTOS, ler
from enefit.linha_de_base import linha_base
from enefit.passado import colunas_do_passado
from enefit.producao import DIAS_DE_MEMORIA, carregar, rendimento_recente

pytestmark = pytest.mark.skipif(not (BRUTOS / "train.csv").exists(), reason="precisa dos dados do Kaggle")
ABSURDO = 1e9


@pytest.fixture(scope="module")
def producao():
    d = carregar()
    return d.assign(dia=d.datetime.dt.normalize())


@pytest.mark.parametrize("dia", pd.to_datetime(["2021-12-15", "2022-06-20", "2022-11-07", "2023-03-31"]))
@pytest.mark.parametrize("conta", [lambda d: rendimento_recente(d, DIAS_DE_MEMORIA), linha_base, lambda d: mesma_hora(d, 3), lambda d: nivel_recente(d, 7)],
                         ids=["memoria", "linha_base", "mesma_hora", "nivel"])
def test_estragar_a_vespera_nao_muda_a_previsao(producao, dia, conta):
    previsto = producao.dia == dia
    certo = conta(producao)[previsto]

    vespera = producao.dia >= dia - pd.Timedelta(days=1)
    assert conta(producao.assign(target=producao.target.mask(vespera, ABSURDO)))[previsto].equals(certo)

    # Controle: estragando também o que podia ser visto, a conta tem que mudar.
    passado = producao.dia >= dia - pd.Timedelta(days=7)
    assert not conta(producao.assign(target=producao.target.mask(passado, ABSURDO)))[previsto].equals(certo)


def test_muitas_colunas_de_passado_tambem_nao_espiam(producao):
    dia = pd.Timestamp("2022-06-20")
    perto = producao[producao.dia.between(dia - pd.Timedelta(days=30), dia)]
    medicoes = ler("consumo").dropna(subset=["target"])
    medicoes = medicoes[medicoes.datetime.between(dia - pd.Timedelta(days=45), dia + pd.Timedelta(days=2))]

    def colunas(estragar_desde):
        estragada = medicoes.assign(target=medicoes.target.mask(medicoes.datetime >= estragar_desde, ABSURDO))
        return colunas_do_passado(perto, 0, estragada)[perto.dia == dia]

    certo = colunas(dia + pd.Timedelta(days=1))
    assert colunas(dia - pd.Timedelta(days=1)).equals(certo)
    assert not colunas(dia - pd.Timedelta(days=2)).equals(certo)
