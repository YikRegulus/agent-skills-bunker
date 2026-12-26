FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml skill_bunker.py README.md LICENSE ./
COPY src/ ./src/

RUN pip install --no-cache-dir ".[web]" \
    && useradd -m -u 1000 bunker \
    && mkdir -p /data/vault \
    && chown -R bunker:bunker /data /app

USER bunker

ENV SKILL_BUNKER_HOME=/data/vault \
    SKILL_BUNKER_ADMIN_TOKEN=""

EXPOSE 8765

VOLUME ["/data/vault"]

CMD ["sh", "-c", "if [ ! -f /data/vault/.skill-bunker-root ]; then skill-bunker init /data/vault; skill-bunker profile init-enterprise; fi && exec skill-bunker web --mode team --host 0.0.0.0 --port 8765 --no-open"]
