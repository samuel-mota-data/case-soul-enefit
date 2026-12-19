"""O que o 1º lugar do Kaggle fez que nós não fizemos, e quanto cada ideia vale nos nossos dados?

Fonte: https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers/writeups/hyd-1st-place-solution
Cada linha acrescenta uma ideia à anterior:
1. as nossas árvores;
2. muitas colunas de passado (`enefit.passado`);
3. árvores maiores, para dar conta de tantas colunas;
4. dois alvos: quanto vai ser, e quanto vai mudar em relação a 2 dias antes. Vale a média dos dois;
5. a rede GRU junto, com peso igual ao de cada alvo.

Três provas: a escolha (dez/2021 a mai/2022, mês a mês), o ano de teste, e a prova que ele usou: treinar nos primeiros 500
dias e prever o resto, com todas as linhas. Só a última pode ser comparada com os números dele.

Uso: python scripts/investigacoes/ideias_do_primeiro_lugar.py [escolha] [teste] [500_dias]   (sem nada, roda as três)
As três juntas levam perto de 2 horas num processador comum.
"""
import sys
from pathlib import Path

import lightgbm as lgb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from enefit import arvores, previsao, rede  # noqa: E402
from enefit.ler import ler  # noqa: E402
from enefit.linha_de_base import INICIO_DO_TESTE, linha_base  # noqa: E402
from enefit.montar import PROCESSADOS  # noqa: E402
from enefit.passado import TEMPO, colunas_do_passado  # noqa: E402
from enefit.tratar import tirar_horas_vazias  # noqa: E402

MAIORES = {"arvores": 600, "num_leaves": 63, "learning_rate": 0.03, "feature_fraction": 0.5}
GRU = {"formato": "gru", "voltas": 10, "dias_por_vez": 128}
PRIMEIRO_LUGAR = {"só XGBoost": 41.59, "só GRU": 43.08, "os dois": 40.68}


def prever_mudanca(treino, teste, colunas, escala, **opcoes):
    """Segundo alvo: a diferença para 2 dias antes. Onde não há 2 dias antes, vale a linha de base."""
    def antes(x):
        return x.proprio_2d * x.installed_capacity
    treino = treino[treino.proprio_2d.notna()]
    n = opcoes.pop("arvores")
    dados = lgb.Dataset(arvores._entrada(treino, colunas), (treino.target - antes(treino)) / treino[escala], weight=treino[escala])
    modelo = lgb.train(arvores.PADRAO | opcoes, dados, num_boost_round=n)
    mudanca = pd.Series(modelo.predict(arvores._entrada(teste, colunas)), index=teste.index) * teste[escala]
    return (antes(teste).fillna(teste.linha_base).fillna(0) + mudanca).clip(lower=0)


def degraus(treino, teste, modulo, escala, novas, redes=1):
    muitas = list(dict.fromkeys([*modulo.COLUNAS, *TEMPO, "county", "product_type", "eic_count", "installed_capacity", "luz", "neve_96h", *novas]))
    p = pd.DataFrame(index=teste.index)
    p["1 nossas árvores"] = arvores.prever(arvores.treinar(treino, modulo.COLUNAS, escala), teste, escala)
    p["2 muitas colunas"] = arvores.prever(arvores.treinar(treino, muitas, escala), teste, escala)
    p["3 árvores maiores"] = arvores.prever(arvores.treinar(treino, muitas, escala, **MAIORES), teste, escala)
    mudanca = prever_mudanca(treino, teste, muitas, escala, **MAIORES)
    p["4 dois alvos"] = (p["3 árvores maiores"] + mudanca) / 2
    gru = rede.media_de_redes(treino, modulo.COLUNAS, escala, redes, **GRU)(teste)
    p["5 a rede junto"] = (p["3 árvores maiores"] + mudanca + gru) / 3
    p["só o alvo 2"], p["só a rede"], p["nossas árvores e a rede"] = mudanca, gru, (p["1 nossas árvores"] + gru) / 2
    return p


def erros(previsto, alvo):
    return previsto.sub(alvo, axis=0).abs()


def main(provas):
    tabelas, novas = previsao.carregar(), {}
    for lado, d in tabelas.items():
        c = colunas_do_passado(d, lado)
        tabelas[lado], novas[lado] = pd.concat([d, c], axis=1), list(c.columns)
    nomes = {0: "produção", 1: "consumo"}

    def rodar(prova, cortes, redes):
        """`cortes`: [(máscara de treino, máscara de teste)] para cada tabela."""
        partes = []
        for lado, (modulo, escala) in previsao.MODELOS.items():
            d = tabelas[lado]
            p = pd.concat([degraus(d[a], d[b], modulo, escala, novas[lado], redes) for a, b in cortes(d)])
            partes.append(pd.concat([d.loc[p.index, ["lado", "datetime", "prediction_unit_id", "is_business", "target", "linha_base"]], p], axis=1))
        t = pd.concat(partes, ignore_index=True)
        t.to_parquet(PROCESSADOS / f"ideias_{prova}.parquet")
        return t

    def mostrar(titulo, t):
        colunas = ["linha_base", *[c for c in t if c[0].isdigit() or c.startswith(("só", "nossas"))]]
        e = erros(t[colunas], t.target)
        print(f"\n{titulo}\n" + pd.concat([e.groupby(t.lado.map(nomes)).mean().T, e.mean().rename("juntos")], axis=1).round(2).to_string(), flush=True)

    meses = pd.period_range("2021-12", "2022-05", freq="M")
    if "escolha" in provas:
        t = rodar("escolha", lambda d: [(d.datetime < m.start_time, d.datetime.dt.to_period("M") == m) for m in meses], redes=1)
        mostrar("escolha", t[t.linha_base.notna()])
    if "teste" in provas:
        t = rodar("teste", lambda d: [(d.datetime < INICIO_DO_TESTE, d.datetime >= INICIO_DO_TESTE)], redes=3)
        mostrar("ano de teste", t[t.linha_base.notna()])
    if "500_dias" not in provas:
        return

    t = rodar("500_dias", lambda d: [(d.data_block_id < 500, d.data_block_id >= 500)], redes=3)
    # Todas as linhas entram, como na conta dele. Onde falta ingrediente vale a linha de base; sem passado nenhum, zero.
    tudo = tirar_horas_vazias(ler("consumo"))
    tudo["linha_base"] = linha_base(tudo).fillna(0)
    chave = ["prediction_unit_id", "is_consumption", "datetime"]
    t = t.rename(columns={"lado": "is_consumption"}).drop(columns=["target", "linha_base", "is_business"])
    t = tudo[tudo.data_block_id >= 500][[*chave, "is_business", "target", "linha_base"]].merge(t, on=chave, how="left", validate="one_to_one")
    for c in t.columns[len(chave) + 3:]:
        t[c] = t[c].fillna(t.linha_base)
    mostrar("500 dias, todas as linhas", t.rename(columns={"is_consumption": "lado"}))
    print("1º lugar, na mesma prova:", PRIMEIRO_LUGAR)


if __name__ == "__main__":
    main(sys.argv[1:] or ["escolha", "teste", "500_dias"])
