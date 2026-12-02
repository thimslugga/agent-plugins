#!/bin/bash
# macOS 개발 환경 설치 스크립트
#
# 설치 항목: Homebrew, Git, Node.js LTS, Python(최신 stable), bun, uv,
#            GitHub CLI (gh), GitLab CLI (glab), VS Code, Claude Desktop,
#            Claude Code CLI + VS Code 확장, Vercel CLI, Codex CLI,
#            Git 전역 기본값, VS Code 설정.
#
# 실행 방법:
#   방법 1 (권장): Finder에서 setup-mac.command 파일을 더블클릭
#   방법 2: 터미널에서 chmod +x setup-mac.command && ./setup-mac.command
#
# 모든 설치는 공식 권장 경로(Homebrew / 공식 curl installer / npm)를 사용합니다.

set -u
set -o pipefail

# Finder 더블클릭 실행 시 cwd가 $HOME으로 잡히므로 스크립트 경로로 고정
cd "$(dirname "$0")" || exit 1

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BOLD='\033[1m'
NC='\033[0m'

FAILED_ITEMS=()
LOG="/tmp/ax-setup-mac.log"
: > "$LOG"
echo "=== $(date '+%Y-%m-%d %H:%M:%S') ===" >> "$LOG"

step() { echo -e "\n${BOLD}$1${NC}"; }
ok() { echo -e "  ${GREEN}✓${NC} $1"; }
warn() { echo -e "  ${YELLOW}!${NC} $1"; }
fail() {
  echo -e "  ${RED}✗${NC} $1"
  FAILED_ITEMS+=("$1")
}

has_command() {
  command -v "$1" >/dev/null 2>&1
}

path_prepend() {
  local dir="$1"
  [[ -d "$dir" ]] || return 0
  case ":${PATH:-}:" in
    *":$dir:"*) ;;
    *) export PATH="$dir:${PATH:-}" ;;
  esac
}

append_block_once() {
  local file="$1"
  local marker="$2"
  shift 2

  mkdir -p "$(dirname "$file")"
  touch "$file"
  if grep -Fq "$marker" "$file" 2>/dev/null; then
    return 0
  fi

  {
    echo ""
    echo "$marker"
    for line in "$@"; do
      echo "$line"
    done
  } >> "$file"
}

persist_login_path() {
  local dir="$1"
  local marker="$2"
  [[ -d "$dir" ]] || return 0

  local rc
  for rc in "$HOME/.zprofile" "$HOME/.bash_profile"; do
    if [[ "$rc" == "$HOME/.bash_profile" && ! -f "$rc" && "${SHELL:-}" != */bash ]]; then
      continue
    fi
    append_block_once "$rc" "$marker" "export PATH=\"$dir:\$PATH\""
  done
}

refresh_path() {
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [[ -x /usr/local/bin/brew ]]; then
    eval "$(/usr/local/bin/brew shellenv)"
  elif has_command brew; then
    eval "$(brew shellenv)"
  fi

  path_prepend "/opt/homebrew/bin"
  path_prepend "/opt/homebrew/sbin"
  path_prepend "/usr/local/bin"
  path_prepend "/usr/local/sbin"
  path_prepend "$HOME/.bun/bin"
  path_prepend "$HOME/.local/bin"
  path_prepend "/Applications/Visual Studio Code.app/Contents/Resources/app/bin"
  path_prepend "$HOME/Applications/Visual Studio Code.app/Contents/Resources/app/bin"

  if has_command npm; then
    local npm_prefix
    npm_prefix="$(npm prefix -g 2>/dev/null || true)"
    if [[ -n "$npm_prefix" ]]; then
      path_prepend "$npm_prefix/bin"
      path_prepend "$npm_prefix"
    fi
  fi
}

kill_tree() {
  local pid="$1"
  pkill -TERM -P "$pid" 2>/dev/null || true
  kill -TERM "$pid" 2>/dev/null || true
  sleep 5
  pkill -KILL -P "$pid" 2>/dev/null || true
  kill -KILL "$pid" 2>/dev/null || true
}

run_with_timeout() {
  local desc="$1"
  local timeout_sec="$2"
  shift 2

  local marker="${TMPDIR:-/tmp}/ax-setup-timeout-$$-$RANDOM"
  echo ">>> $desc: $*" >> "$LOG"

  ( "$@" ) >> "$LOG" 2>&1 &
  local cmd_pid=$!

  (
    sleep "$timeout_sec"
    if kill -0 "$cmd_pid" 2>/dev/null; then
      echo "[timeout] $desc after ${timeout_sec}s" >> "$LOG"
      : > "$marker"
      kill_tree "$cmd_pid"
    fi
  ) &
  local timer_pid=$!

  local code=0
  wait "$cmd_pid" || code=$?
  kill "$timer_pid" 2>/dev/null || true
  wait "$timer_pid" 2>/dev/null || true

  if [[ -f "$marker" ]]; then
    rm -f "$marker"
    return 124
  fi

  return "$code"
}

brew_install_formula() {
  local label="$1"
  local formula="$2"
  local command_name="$3"
  local timeout_sec="${4:-600}"

  refresh_path
  if has_command "$command_name"; then
    ok "$label 설치됨 ($($command_name --version 2>/dev/null | head -1))"
    return 0
  fi

  if ! has_command brew; then
    fail "$label 설치 실패 - Homebrew 없음"
    return 1
  fi

  if run_with_timeout "brew install $formula" "$timeout_sec" brew install "$formula"; then
    refresh_path
    if has_command "$command_name"; then
      ok "$label 설치 완료 ($($command_name --version 2>/dev/null | head -1))"
      return 0
    fi
  else
    local code=$?
    [[ "$code" -eq 124 ]] && warn "$label 설치 시간 초과 - 다음 단계로 진행"
  fi

  refresh_path
  if has_command "$command_name"; then
    ok "$label 설치 완료 ($($command_name --version 2>/dev/null | head -1))"
    return 0
  fi

  fail "$label 설치 실패"
  return 1
}

app_exists() {
  local app_name="$1"
  [[ -d "/Applications/$app_name" || -d "$HOME/Applications/$app_name" ]]
}

find_vscode_cli() {
  if has_command code; then
    VSCODE_CMD="$(command -v code)"
    return 0
  fi

  local candidate
  for candidate in \
    "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code" \
    "$HOME/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"; do
    if [[ -x "$candidate" ]]; then
      VSCODE_CMD="$candidate"
      path_prepend "$(dirname "$candidate")"
      persist_login_path "$(dirname "$candidate")" "# AX Gateway - VS Code CLI"
      return 0
    fi
  done

  VSCODE_CMD=""
  return 1
}

npm_install_global() {
  local label="$1"
  local package_name="$2"
  local command_name="$3"
  local timeout_sec="${4:-180}"

  refresh_path
  if has_command "$command_name"; then
    ok "$label 설치됨 ($($command_name --version 2>/dev/null | head -1))"
    return 0
  fi

  if ! has_command npm; then
    fail "$label 설치 실패 - npm 없음"
    return 1
  fi

  local attempt
  local code=1
  for attempt in 1 2; do
    if run_with_timeout "npm install -g $package_name attempt=$attempt" "$timeout_sec" npm install -g "$package_name"; then
      code=0
    else
      code=$?
    fi

    refresh_path
    if has_command "$command_name"; then
      local npm_prefix
      npm_prefix="$(npm prefix -g 2>/dev/null || true)"
      [[ -n "$npm_prefix" ]] && persist_login_path "$npm_prefix/bin" "# AX Gateway - npm global PATH"
      ok "$label 설치 완료 ($($command_name --version 2>/dev/null | head -1))"
      return 0
    fi

    [[ "$attempt" -lt 2 ]] && sleep 3
  done

  [[ "$code" -eq 124 ]] && warn "$label 설치 시간 초과 - 다음 단계로 진행"
  fail "$label 설치 실패"
  return 1
}

echo ""
echo -e "${BOLD}AX Gateway 개발 환경 설정 (macOS)${NC}"
echo "설치 로그: $LOG"
echo ""

if [[ "$(uname -s)" != "Darwin" ]]; then
  fail "이 스크립트는 macOS 전용입니다."
  exit 1
fi

refresh_path

# --- [1/16] Homebrew ---
step "[1/16] Homebrew"
if has_command brew; then
  ok "Homebrew 설치됨 ($(brew --version | head -1))"
else
  warn "Homebrew 설치 시작 (sudo 암호 입력 요청될 수 있습니다)"
  if run_with_timeout "Homebrew installer" 900 /bin/bash -c 'installer="$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" && /bin/bash -c "$installer"'; then
    refresh_path
  else
    fail "Homebrew 설치 실패 - https://brew.sh 참조"
    echo -e "${RED}Homebrew 없이는 이후 brew 기반 설치를 진행할 수 없습니다.${NC}"
    exit 1
  fi

  if has_command brew; then
    ok "Homebrew 설치 완료 ($(brew --version | head -1))"
  else
    fail "Homebrew 설치 실패 - https://brew.sh 참조"
    echo -e "${RED}Homebrew 없이는 이후 brew 기반 설치를 진행할 수 없습니다.${NC}"
    exit 1
  fi
fi

BREW_PREFIX="$(brew --prefix)"
for rc in "$HOME/.zprofile" "$HOME/.bash_profile"; do
  if [[ "$rc" == "$HOME/.bash_profile" && ! -f "$rc" && "${SHELL:-}" != */bash ]]; then
    continue
  fi
  append_block_once "$rc" "# AX Gateway - Homebrew PATH" "eval \"\$($BREW_PREFIX/bin/brew shellenv)\""
done

# --- [2/16] Git ---
step "[2/16] Git"
brew_install_formula "Git" "git" "git" 600 || true

# --- [3/16] Node.js ---
step "[3/16] Node.js LTS"
brew_install_formula "Node.js" "node" "node" 600 || true

# --- [4/16] Python ---
step "[4/16] Python (최신 stable)"
if has_command python3 && python3 --version 2>&1 | grep -Eq "Python 3\.(1[2-9]|[2-9][0-9])"; then
  ok "Python 설치됨 ($(python3 --version 2>&1))"
else
  brew_install_formula "Python" "python" "python3" 600 || true
fi

# --- [5/16] bun ---
step "[5/16] bun"
refresh_path
if has_command bun; then
  ok "bun 설치됨 ($(bun --version 2>/dev/null | head -1))"
elif [[ -x "$HOME/.bun/bin/bun" ]]; then
  export BUN_INSTALL="$HOME/.bun"
  path_prepend "$BUN_INSTALL/bin"
  ok "bun 설치됨 ($("$HOME/.bun/bin/bun" --version 2>/dev/null), PATH 갱신)"
else
  if run_with_timeout "bun installer" 180 /bin/bash -c "curl -fsSL https://bun.sh/install | bash"; then
    export BUN_INSTALL="$HOME/.bun"
    path_prepend "$BUN_INSTALL/bin"
  else
    local_code=$?
    [[ "$local_code" -eq 124 ]] && warn "bun 설치 시간 초과 - 다음 단계로 진행"
  fi

  if has_command bun || [[ -x "$HOME/.bun/bin/bun" ]]; then
    export BUN_INSTALL="$HOME/.bun"
    path_prepend "$BUN_INSTALL/bin"
    append_block_once "$HOME/.zprofile" "# AX Gateway - bun PATH" 'export BUN_INSTALL="$HOME/.bun"' 'export PATH="$BUN_INSTALL/bin:$PATH"'
    ok "bun 설치 완료 ($(bun --version 2>/dev/null | head -1))"
  else
    fail "bun 설치 실패 - https://bun.sh"
  fi
fi

# --- [6/16] uv ---
step "[6/16] uv (Python 패키지 매니저)"
refresh_path
if has_command uv; then
  ok "uv 설치됨 ($(uv --version 2>/dev/null | head -1))"
elif [[ -x "$HOME/.local/bin/uv" ]]; then
  path_prepend "$HOME/.local/bin"
  ok "uv 설치됨 ($("$HOME/.local/bin/uv" --version 2>/dev/null), PATH 갱신)"
else
  if run_with_timeout "uv installer" 180 /bin/bash -c "curl -LsSf https://astral.sh/uv/install.sh | sh"; then
    path_prepend "$HOME/.local/bin"
  else
    local_code=$?
    [[ "$local_code" -eq 124 ]] && warn "uv 설치 시간 초과 - 다음 단계로 진행"
  fi

  if has_command uv || [[ -x "$HOME/.local/bin/uv" ]]; then
    path_prepend "$HOME/.local/bin"
    persist_login_path "$HOME/.local/bin" "# AX Gateway - uv PATH"
    ok "uv 설치 완료 ($(uv --version 2>/dev/null | head -1))"
  else
    fail "uv 설치 실패 - https://docs.astral.sh/uv"
  fi
fi

# --- [7/16] Git config ---
step "[7/16] Git config"
if has_command git; then
  existing_name="$(git config --global user.name 2>/dev/null || true)"
  existing_email="$(git config --global user.email 2>/dev/null || true)"
  if [[ -n "$existing_name" && -n "$existing_email" ]]; then
    ok "Git 사용자 정보 설정됨 ($existing_name)"
  else
    git config --global user.name "Claude Code" >> "$LOG" 2>&1 || true
    git config --global user.email "noreply@anthropic.com" >> "$LOG" 2>&1 || true
    ok "Git 사용자 정보 기본값 설정 (Claude Code / noreply@anthropic.com)"
    warn "본인 정보로 변경하려면 git config --global user.name 과 user.email 을 수정하세요"
  fi
else
  warn "Git이 없어 config 설정을 건너뜁니다"
fi

# --- [8/16] GitHub CLI ---
step "[8/16] GitHub CLI"
brew_install_formula "GitHub CLI" "gh" "gh" 600 || true

# --- [9/16] GitLab CLI ---
step "[9/16] GitLab CLI"
brew_install_formula "GitLab CLI" "glab" "glab" 600 || true

# --- [10/16] VS Code ---
step "[10/16] VS Code"
refresh_path
if find_vscode_cli || app_exists "Visual Studio Code.app"; then
  ok "VS Code 설치됨"
else
  if run_with_timeout "brew install --cask visual-studio-code" 600 brew install --cask visual-studio-code; then
    refresh_path
  else
    local_code=$?
    [[ "$local_code" -eq 124 ]] && warn "VS Code 설치 시간 초과 - 다음 단계로 진행"
  fi

  if find_vscode_cli || app_exists "Visual Studio Code.app"; then
    ok "VS Code 설치 완료"
  else
    fail "VS Code 설치 실패 - https://code.visualstudio.com"
  fi
fi

find_vscode_cli || true

# --- [11/16] Claude Desktop ---
step "[11/16] Claude Desktop"
if app_exists "Claude.app"; then
  ok "Claude Desktop 설치됨"
else
  if run_with_timeout "brew install --cask claude" 600 brew install --cask claude; then
    refresh_path
  else
    local_code=$?
    [[ "$local_code" -eq 124 ]] && warn "Claude Desktop 설치 시간 초과 - 다음 단계로 진행"
  fi

  if app_exists "Claude.app"; then
    ok "Claude Desktop 설치 완료"
  else
    fail "Claude Desktop 설치 실패 - https://claude.ai/download"
  fi
fi

# --- [12/16] Claude Code CLI ---
step "[12/16] Claude Code CLI"
refresh_path
if has_command claude; then
  ok "Claude Code 설치됨 ($(claude --version 2>/dev/null | head -1))"
else
  if run_with_timeout "brew install --cask claude-code" 600 brew install --cask claude-code; then
    refresh_path
  else
    warn "Homebrew cask 설치 실패 - npm 폴백 시도"
  fi

  if has_command claude; then
    ok "Claude Code CLI 설치 완료 ($(claude --version 2>/dev/null | head -1))"
  else
    npm_install_global "Claude Code CLI" "@anthropic-ai/claude-code" "claude" 180 || true
  fi
fi

# --- [13/16] Vercel CLI ---
step "[13/16] Vercel CLI"
npm_install_global "Vercel CLI" "vercel" "vercel" 180 || true

# --- [14/16] Codex CLI ---
step "[14/16] Codex CLI"
npm_install_global "Codex CLI" "@openai/codex" "codex" 180 || true

# --- [15/16] Claude Code VS Code 확장 ---
step "[15/16] Claude Code VS Code 확장"
if find_vscode_cli; then
  if "$VSCODE_CMD" --list-extensions 2>/dev/null | grep -qi "anthropic\.claude-code"; then
    ok "Claude Code 확장 설치됨"
  else
    if run_with_timeout "code --install-extension anthropic.claude-code" 120 "$VSCODE_CMD" --install-extension anthropic.claude-code --force; then
      ok "Claude Code 확장 설치 완료"
    else
      local_code=$?
      [[ "$local_code" -eq 124 ]] && warn "Claude Code 확장 설치 시간 초과 - 다음 단계로 진행"
      fail "Claude Code 확장 설치 실패"
    fi
  fi
else
  warn "code CLI를 찾을 수 없어 확장 설치를 건너뜁니다"
fi

# --- [16/16] VS Code settings ---
step "[16/16] VS Code 설정"
VSCODE_SETTINGS_DIR="$HOME/Library/Application Support/Code/User"
VSCODE_SETTINGS_PATH="$VSCODE_SETTINGS_DIR/settings.json"
mkdir -p "$VSCODE_SETTINGS_DIR"

if has_command python3; then
  if python3 - "$VSCODE_SETTINGS_PATH" >> "$LOG" 2>&1 <<'PY'
import datetime
import pathlib
import re
import shutil
import sys

path = pathlib.Path(sys.argv[1])
key = '"claudeCode.disableLoginPrompt"'
line = '  "claudeCode.disableLoginPrompt": true'

if not path.exists() or not path.read_text(encoding="utf-8-sig").strip():
    path.write_text("{\n" + line + "\n}\n", encoding="utf-8")
    raise SystemExit(0)

raw = path.read_text(encoding="utf-8-sig")
if key in raw:
    raise SystemExit(0)

stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
shutil.copy2(path, path.with_name(path.name + f".ax-setup-pre-{stamp}.bak"))

close_idx = raw.rfind("}")
if close_idx < 0:
    raise RuntimeError("settings.json does not contain a closing object brace")

prefix = raw[:close_idx]
suffix = raw[close_idx:]

# Preserve JSONC comments and user formatting. Move trailing end-of-file comments
# after the inserted setting instead of parsing/reformatting the whole file.
match = re.search(r"(?s)(\s*(?:(?:/\*.*?\*/)|(?://[^\r\n]*(?:\r?\n|$)))\s*)$", prefix)
comment_tail = match.group(1) if match else ""
body = prefix[: len(prefix) - len(comment_tail)] if comment_tail else prefix
body_rstripped = body.rstrip()

comma = "" if body_rstripped.endswith("{") else ","
new_raw = body_rstripped + comma + "\n" + line + comment_tail + suffix
path.write_text(new_raw, encoding="utf-8")
PY
  then
    ok "VS Code 설정 완료"
  else
    fail "VS Code 설정 실패"
  fi
else
  fail "VS Code 설정 실패 - python3 없음"
fi

# --- 결과 요약 ---
echo ""
echo -e "${BOLD}=== 설치 결과 ===${NC}"
if [[ ${#FAILED_ITEMS[@]} -eq 0 ]]; then
  echo -e "${GREEN}${BOLD}모든 항목 설치 완료!${NC}"
  echo ""
  echo -e "${YELLOW}터미널을 새로 열어서 PATH 갱신을 적용하세요.${NC}"
  echo -e "로그: ${BOLD}$LOG${NC}"
else
  echo -e "${RED}${BOLD}실패한 항목:${NC}"
  for item in "${FAILED_ITEMS[@]}"; do
    echo -e "  ${RED}✗${NC} $item"
  done
  echo ""
  echo -e "로그 확인: ${BOLD}$LOG${NC}"
  echo "실패 항목은 위 로그를 확인한 뒤 스크립트를 재실행해도 안전합니다."
  exit 1
fi
