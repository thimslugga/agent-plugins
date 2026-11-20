#!/usr/bin/env bash

#uv tool install uv
uv tool install ruff
uv tool install mypy
uv tool install black
uv tool install isort
uv tool install --with mccabe flake8
uv tool install pycodestyle
uv tool install bandit

