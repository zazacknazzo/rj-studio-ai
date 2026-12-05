ARG WAHA_BASE=devlikeapro/waha:arm-2026.11.1@sha256:1c2fa502d42b62ba10ee9b623a8090469d6baa47b82b8d6ba23b2f9f8e39341e
FROM ${WAHA_BASE}
COPY safe-events.cjs /opt/waha-safe-events.cjs
COPY socket-patch.json apply-patch.cjs verify-patch.cjs verify-logout.cjs /tmp/waha-socket-patch/
RUN node /tmp/waha-socket-patch/apply-patch.cjs \
    && node --check /app/node_modules/whatsapp-web.js/src/Client.js \
    && node /tmp/waha-socket-patch/verify-patch.cjs \
    && node /tmp/waha-socket-patch/verify-logout.cjs \
    && rm -r /tmp/waha-socket-patch
