FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /app
COPY requirements/ci.lock requirements/pilot.txt ./
RUN python -m pip install --no-cache-dir -c ci.lock -r pilot.txt alembic anthropic fastapi pydantic-settings PyNaCl PyYAML python-multipart requests twilio 'uvicorn[standard]' httpx cryptography && python -m pip check
COPY src/ src/
COPY preview/pilot/ preview/pilot/
COPY preview/livia/style.css preview/livia/
COPY knowledge/rj_studio.yaml knowledge/tally_import_map.json knowledge/
RUN mkdir -p .local/online /run/secrets && touch .local/pg-owner /run/secrets/agenda.json
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 LIVIA_COMPOSE=1 LIVIA_ONLINE_CONFIG=/run/secrets/agenda.json
ARG REVISION
LABEL org.opencontainers.image.revision=$REVISION
USER 10001:10001
ENTRYPOINT ["python","-m","rj_studio_ai.livia_pg.online"]
