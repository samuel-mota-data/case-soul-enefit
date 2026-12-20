"""O serviço que roda fora do notebook: treina, prevê e mostra o resultado num painel. É o que o `docker compose up` chama.

    python -m enefit.servico treinar            treina com tudo antes de ATE e guarda em modelos/
    python -m enefit.servico prever 2023-05-10  previsão de um dia, hora a hora, em saidas/
    python -m enefit.servico painel             página em http://localhost:8000

A base é histórica. "Hoje" é qualquer dia do ano de teste (junho de 2022 a maio de 2023), que o modelo nunca viu:
ele treina só com o que veio antes de ATE. O painel compara a previsão com o que aconteceu e com a linha de base.
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd
import torch

from enefit import previsao
from enefit.ajuste import saldo
from enefit.confianca import CONFIANCA
from enefit.linha_de_base import ATRASO_MINIMO, INICIO_DO_TESTE
from enefit.montar import PROCESSADOS

RAIZ = Path(__file__).resolve().parents[2]
ARQUIVO_DO_MODELO = RAIZ / "modelos" / "conjunto.pt"
SAIDAS = RAIZ / "saidas"
ATE = os.environ.get("ATE", str(INICIO_DO_TESTE.date()))  # o modelo aprende com tudo antes deste dia
FIM = "2023-06-01"  # a base acaba em 31/05/2023


def tabelas(refazer: bool = False) -> dict[int, pd.DataFrame]:
    """As tabelas do modelo. Montar a partir das bases cruas leva alguns minutos; depois fica guardado."""
    guardadas = {lado: PROCESSADOS / f"tabela_{lado}.parquet" for lado in previsao.MODELOS}
    if refazer or not all(a.exists() for a in guardadas.values()):
        montadas = previsao.carregar()
        for lado, arquivo in guardadas.items():
            montadas[lado].to_parquet(arquivo)
    return {lado: pd.read_parquet(arquivo) for lado, arquivo in guardadas.items()}


def treinar(forcar: bool = False) -> None:
    if ARQUIVO_DO_MODELO.exists() and not forcar:
        print(f"Modelo já treinado em {ARQUIVO_DO_MODELO.relative_to(RAIZ)}. Para treinar de novo: treinar --forcar")
        return
    inicio = time.time()
    print(f"Treinando LightGBM + {previsao.REDES} redes GRU, nos dois lados, com os dados antes de {ATE}...", flush=True)
    modelos = previsao.treinar(tabelas(), ATE)
    ARQUIVO_DO_MODELO.parent.mkdir(exist_ok=True)
    torch.save({"ate": ATE, "modelos": modelos}, ARQUIVO_DO_MODELO)
    print(f"Pronto em {(time.time() - inicio) / 60:.0f} min: {ARQUIVO_DO_MODELO.relative_to(RAIZ)}")


def carregar_modelo() -> dict:
    if not ARQUIVO_DO_MODELO.exists():
        raise SystemExit("Falta o modelo. Rode antes: python -m enefit.servico treinar")
    return torch.load(ARQUIVO_DO_MODELO, weights_only=False)  # arquivo gerado aqui mesmo, por treinar()


class Ano:
    """As previsões do período depois do treino, já somadas no saldo do grupo de clientes, corrigido e com a faixa de confiança."""

    def __init__(self):
        guardado = carregar_modelo()
        self.ate = guardado["ate"]
        inicio = time.time()
        self.p = previsao.prever(guardado["modelos"], tabelas(), self.ate, FIM)
        self.segundos = time.time() - inicio
        s = self.saldo = saldo(self.p)
        lados = self.p.pivot_table(index="datetime", columns="lado", values=["target", "previsto"], aggfunc="sum") / 1000
        self.lados = lados
        erro = pd.DataFrame({"modelo": (s.previsto - s.target).abs(), "linha_base": (s.linha_base - s.target).abs()})
        self.por_dia = erro.groupby(erro.index.normalize()).mean()
        # alarme: o real chega 2 dias depois; o que se sabe no dia D é a média dos 7 dias até D-2
        semana = self.por_dia.rolling(7).mean().shift(ATRASO_MINIMO)
        self.alarme = semana.modelo > semana.linha_base

    def resumo(self) -> dict:
        """O erro do ano inteiro por unidade e hora, em kWh: o mesmo número do README."""
        p = self.p.dropna(subset=["target", "linha_base"])
        erro = {"modelo": (p.previsto - p.target).abs().mean(), "linha_base": (p.linha_base - p.target).abs().mean()}
        menos = round(float(1 - erro["modelo"] / erro["linha_base"]) * 100, 1)  # antes de arredondar os erros
        return {"menos": menos} | {k: round(float(v), 1) for k, v in erro.items()}

    def dias(self) -> list[dict]:
        return [{"dia": str(d.date()), "modelo": round(r.modelo, 2), "linha_base": round(r.linha_base, 2)} for d, r in self.por_dia.iterrows()]

    def dia(self, dia: str) -> dict:
        d = pd.Timestamp(dia)
        s = self.saldo[self.saldo.index.normalize() == d]
        if s.empty:
            raise KeyError(dia)
        l = self.lados[self.lados.index.normalize() == d]
        dentro = ((s.target - s.previsto).abs() <= s.largura)[s.largura.notna()]
        n = lambda v: None if pd.isna(v) else round(float(v), 2)  # noqa: E731
        return {
            "dia": dia,
            "horas": [{
                "hora": t.hour, "previsto": n(r.previsto), "real": n(r.target), "linha_base": n(r.linha_base),
                "baixo": n(r.previsto - r.largura), "alto": n(r.previsto + r.largura),
                "consumo_previsto": n(l.loc[t, ("previsto", 1)]), "consumo_real": n(l.loc[t, ("target", 1)]),
                "producao_previsto": n(l.loc[t, ("previsto", 0)]), "producao_real": n(l.loc[t, ("target", 0)]),
            } for t, r in s.iterrows()],
            "erro_modelo": n(self.por_dia.modelo.get(d)), "erro_linha_base": n(self.por_dia.linha_base.get(d)),
            "horas_vendendo_previstas": int((s.previsto < 0).sum()), "horas_vendendo_reais": int((s.target < 0).sum()),
            "faixa_acertou": None if dentro.empty else round(float(dentro.mean()) * 100),
            "confianca": round(CONFIANCA * 100), "alarme": bool(self.alarme.get(d, False)),
            "corrigiu": n(s.corrigiu.mean()), "festas": bool(s.festas.any()),
            "treinado_ate": self.ate,
        }


def prever(dia: str) -> None:
    """O job do dia: a previsão de cada unidade e hora, e o saldo com a faixa. Grava em saidas/."""
    ano = Ano()
    p = ano.p[ano.p.datetime.dt.normalize() == pd.Timestamp(dia)]
    SAIDAS.mkdir(exist_ok=True)
    unidades = p.assign(lado=p.lado.map({0: "produção", 1: "consumo"}))[["datetime", "prediction_unit_id", "lado", "previsto", "lightgbm", "gru"]]
    unidades.round(2).to_csv(SAIDAS / f"previsao_{dia}_unidades.csv", index=False)
    resumo = pd.DataFrame(ano.dia(dia)["horas"])
    resumo.to_csv(SAIDAS / f"previsao_{dia}_saldo.csv", index=False)
    print(resumo[["hora", "previsto", "baixo", "alto", "real", "linha_base"]].to_string(index=False))
    print(f"\nArquivos em {SAIDAS.relative_to(RAIZ)}. Previsão do ano feita em {ano.segundos:.0f} s.")


def painel(porta: int) -> None:
    print("Preparando as previsões do ano de teste...", flush=True)
    ano = Ano()
    pagina = (Path(__file__).with_name("painel.html")).read_bytes()

    class Pedido(BaseHTTPRequestHandler):
        def _responder(self, corpo: bytes, tipo: str, codigo: int = 200):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)

        def do_GET(self):
            url = urlparse(self.path)
            try:
                if url.path == "/":
                    return self._responder(pagina, "text/html; charset=utf-8")
                if url.path == "/api/ano":
                    corpo = ano.resumo()
                elif url.path == "/api/dias":
                    corpo = ano.dias()
                elif url.path == "/api/dia":
                    corpo = ano.dia(parse_qs(url.query)["d"][0])
                else:
                    return self._responder(b"{}", "application/json", 404)
                self._responder(json.dumps(corpo).encode(), "application/json")
            except (KeyError, ValueError):
                self._responder(b'{"erro": "dia fora do periodo"}', "application/json", 404)

        do_HEAD = do_GET  # quem só confere se o link abre (prévia de e-mail e de mensagem) recebe 200

        def log_message(self, *_):
            pass

    print(f"Painel em http://localhost:{porta} (previsões prontas em {ano.segundos:.0f} s)", flush=True)
    ThreadingHTTPServer(("0.0.0.0", porta), Pedido).serve_forever()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = a.add_subparsers(dest="comando", required=True)
    sub.add_parser("treinar").add_argument("--forcar", action="store_true")
    sub.add_parser("prever").add_argument("dia", help="AAAA-MM-DD, de junho de 2022 a maio de 2023")
    sub.add_parser("painel").add_argument("--porta", type=int, default=8000)
    args = a.parse_args()
    if args.comando == "treinar":
        treinar(args.forcar)
    elif args.comando == "prever":
        prever(args.dia)
    else:
        painel(args.porta)


if __name__ == "__main__":
    main()
