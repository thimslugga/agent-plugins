# Supervisor 2026.04+ no longer passes BUILD_FROM: keep the default.
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.24
FROM ${BUILD_FROM}

# CHANGEME: install what the app needs
# RUN apk add --no-cache <package>

# s6-overlay services and other files for the image
COPY rootfs /
