#!/usr/bin/env bash

# https://docs.astral.sh/uv/concepts/tools/#upgrading-tools

uv tool install --with-executables-from ansible-core,ansible-lint ansible
