# Build using the allowlisted archive from context.py, never the working tree.
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS dependencies
COPY linux-amd64.lock /tmp/requirements.txt
RUN python -m pip download --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes --dest /wheels --requirement /tmp/requirements.txt
ADD --checksum=sha256:0ccd9fa7885074a24603b051e01bf9bd8b5e45d6a1791e9d9887e9e9372107f7 https://github.com/restic/restic/releases/download/v0.20.0/restic_0.20.0_linux_amd64.bz2 /tmp/restic.bz2
RUN python -c 'import bz2,shutil; shutil.copyfileobj(bz2.open("/tmp/restic.bz2"),open("/restic","wb"))' && chmod 0555 /restic && /restic version

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /app
COPY --from=dependencies /restic /usr/local/bin/restic
COPY linux-amd64.lock ./
RUN --network=none --mount=type=bind,from=dependencies,source=/wheels,target=/wheels python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: --no-index --find-links /wheels --require-hashes -r linux-amd64.lock && python -m pip check
RUN mkdir -p .local /run/edge /run/tribel /var/lib/tribel /var/lib/observations /var/lib/notice /var/lib/spool /transfer
COPY src/ src/
COPY preview/ preview/
RUN chmod -R a+rX src preview
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 LIVIA_COMPOSE=1 TRIBEL_PACKAGED=1
ARG REVISION
LABEL org.opencontainers.image.revision=$REVISION
USER 10001:10001
RUN --network=none python -m rj_studio_ai.tribel schema && python -c 'from rj_studio_ai.tribel.surface import bundle; print(bundle()[0])'
ENTRYPOINT ["python","-m","rj_studio_ai.tribel"]
