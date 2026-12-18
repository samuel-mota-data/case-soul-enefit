# Uma imagem para tudo: treinar, prever e servir o painel.
FROM python:3.14-slim

WORKDIR /app
# O LightGBM precisa da biblioteca de paralelismo do compilador
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

# A rede roda em processador comum: a versão de torch sem placa de vídeo é bem menor
COPY requirements.txt .
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY scripts ./scripts
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["python", "-m", "enefit.servico", "painel"]
