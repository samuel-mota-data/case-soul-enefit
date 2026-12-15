"""Confere o zip do Kaggle e extrai as bases em dados/brutos.

Uso: python scripts/preparar_dados.py "caminho/do/predict-energy-behavior-of-prosumers.zip"
"""
import sys
import zipfile
from pathlib import Path

DESTINO = Path(__file__).resolve().parents[1] / "dados" / "brutos"
BASES = [
    "train.csv", "client.csv", "electricity_prices.csv", "gas_prices.csv", "forecast_weather.csv",
    "historical_weather.csv", "weather_station_to_county_mapping.csv", "county_id_to_name_map.json",
]


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with zipfile.ZipFile(sys.argv[1]) as pacote:
        faltam = set(BASES) - set(pacote.namelist())
        if faltam:
            sys.exit(f"Zip incompleto. Faltam: {sorted(faltam)}")
        DESTINO.mkdir(parents=True, exist_ok=True)
        for base in BASES:  # o zipfile confere o CRC de cada arquivo ao extrair
            pacote.extract(base, DESTINO)
            print(f"{(DESTINO / base).stat().st_size / 1e6:9.2f} MB  {base}")
    print(f"Pronto: {len(BASES)} arquivos em {DESTINO}")


if __name__ == "__main__":
    main()
