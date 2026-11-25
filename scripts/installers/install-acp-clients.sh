#!/bin/bash

# ant cli
# https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart#installation
VERSION=2.12.1

OS=$(uname -s | tr '[:upper:]' '[:lower:]')
case $(uname -m) in
  x86_64) ARCH=amd64 ;;
  aarch64) ARCH=arm64 ;;
esac
curl -fsSL "https://github.com/anthropics/anthropic-cli/releases/download/v${VERSION}/ant_${VERSION}_${OS}_${ARCH}.tar.gz" \
  | sudo tar -xz -C /usr/local/bin ant
ant --version

# Claude Code
npm install -g @agentclientprotocol/claude-agent-acp

# Codex
# https://github.com/agentclientprotocol/codex-acp
npm install -g @agentclientprotocol/codex-acp
