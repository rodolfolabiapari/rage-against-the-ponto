FROM python:3.12-slim

ENV PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
    PYTHONUNBUFFERED=1

WORKDIR /app

# install --with-deps instala as libs de sistema que o Chromium precisa
# (a lista manual esquecia libxfixes3 e o browser nao subia no ARM64).
COPY pyproject.toml .
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && pip install --no-cache-dir . \
    && python -m playwright install --with-deps chromium \
    && rm -rf /root/.cache /var/lib/apt/lists/*

COPY ponto_bot/ /app/ponto_bot/

VOLUME ["/data"]

CMD ["python", "-m", "ponto_bot.main"]
