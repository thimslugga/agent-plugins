#!/bin/bash

# https://dev.to/akaranjkar08/codex-cli-daemon-what-it-does-and-how-to-turn-it-off-kk

# Disable feature and stop current daemon
codex features disable daemon_auto_start
codex app-server daemon stop
# Cleanup
pkill -f 'app-server daemon pid-update-loop'
rm -rf -- "$HOME/.codex/packages/app-server-daemon"
