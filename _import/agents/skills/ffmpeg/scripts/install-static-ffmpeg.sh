#!/usr/bin/env bash
# Install a static FFmpeg build for the ffmpeg skill and link ffmpeg/ffprobe into a PATH directory.
#
# Local addition, not part of upstream kajisho5/ffmpeg-skill. The skill finds ffmpeg only on
# PATH, so this script places symlinks in --bin-dir (default ~/.local/bin).
#
# Sources:
#   ffmpeg-builds (default)  https://github.com/FFmpeg-Builds/FFmpeg-Builds  GPL static build,
#                            includes libx264, libass, vidstab, zimg, fontconfig
#   eugeneware               https://github.com/eugeneware/ffmpeg-static     FFmpeg 6.1.x only
#
# Every download is checked against the SHA-256 digest GitHub publishes for the release asset.

set -euo pipefail

readonly PROG=${0##*/}
DATA_DIR="${XDG_DATA_HOME:-${HOME}/.local/share}/ffmpeg-static"
BIN_DIR="${HOME}/.local/bin"
SOURCE="ffmpeg-builds"
VERSION="9.1"
FORCE=0

usage() {
  cat << EOF
Usage: ${PROG} [options]

Download a static FFmpeg, verify its SHA-256, install it under
${DATA_DIR} and link ffmpeg and ffprobe into a PATH directory.

Options:
  --source NAME    ffmpeg-builds (default) or eugeneware
  --version VER    ffmpeg-builds release branch: 9.1 (default), 8.1 or master
  --bin-dir DIR    where to put the ffmpeg/ffprobe symlinks (default: ${BIN_DIR})
  --force          reinstall even if this build is already installed
  -h, --help       show this help

Exit status: 0 on success, 1 on failure, 2 on bad usage.
EOF
}

die() {
  printf '%s: error: %s\n' "${PROG}" "$1" >&2
  exit "${2:-1}"
}
log() { printf '%s: %s\n' "${PROG}" "$1" >&2; }

while (($#)); do
  case $1 in
    --source)
      SOURCE=${2:?}
      shift 2
      ;;
    --version)
      VERSION=${2:?}
      shift 2
      ;;
    --bin-dir)
      BIN_DIR=${2:?}
      shift 2
      ;;
    --force)
      FORCE=1
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *) die "unknown option: $1 (see --help)" 2 ;;
  esac
done

for tool in curl python3 sha256sum tar gzip; do
  command -v "${tool}" > /dev/null || die "${tool} is required"
done

machine=$(uname -m)
case ${machine} in
  x86_64) fb_arch=linux64 eu_arch=x64 ;;
  aarch64 | arm64) fb_arch=linuxarm64 eu_arch=arm64 ;;
  *) die "unsupported architecture: ${machine}" ;;
esac

case ${SOURCE} in
  ffmpeg-builds)
    api="https://api.github.com/repos/FFmpeg-Builds/FFmpeg-Builds/releases/tags/latest"
    if [[ ${VERSION} == master ]]; then
      assets=("ffmpeg-master-latest-${fb_arch}-gpl.tar.xz")
    else
      assets=("ffmpeg-n${VERSION}-latest-${fb_arch}-gpl-${VERSION}.tar.xz")
    fi
    ;;
  eugeneware)
    api="https://api.github.com/repos/eugeneware/ffmpeg-static/releases/latest"
    assets=("ffmpeg-linux-${eu_arch}.gz" "ffprobe-linux-${eu_arch}.gz")
    ;;
  *) die "unknown source: ${SOURCE} (use ffmpeg-builds or eugeneware)" 2 ;;
esac

work=$(mktemp -d)
trap 'rm -rf "${work}"' EXIT

log "querying ${api}"
curl -fsSL --retry 3 -H 'Accept: application/vnd.github+json' "${api}" -o "${work}/release.json" \
  || die "could not read the release list from GitHub"

# Write "<url> <sha256> <updated_at>" for each wanted asset, in order; fail if one is missing.
python3 -I - "${work}/release.json" "${assets[@]}" > "${work}/assets.txt" << 'PY' || die "could not resolve the release assets"
import json, sys
rel = json.load(open(sys.argv[1]))
by_name = {a["name"]: a for a in rel.get("assets", [])}
for name in sys.argv[2:]:
    a = by_name.get(name)
    if a is None:
        sys.exit(f"asset not found in release: {name}")
    digest = a.get("digest") or ""
    if not digest.startswith("sha256:"):
        sys.exit(f"no sha256 digest published for: {name}")
    print(a["browser_download_url"], digest[7:], a["updated_at"])
PY
mapfile -t infos < "${work}/assets.txt"

# Install directory name: source + first asset's sha prefix, so a new upstream build gets a new dir.
read -r _ first_sha _ <<< "${infos[0]}"
base=${assets[0]%.tar.xz}
base=${base%.gz}
build_id="${base}-${first_sha:0:12}"
target="${DATA_DIR}/${build_id}"

if [[ -x ${target}/bin/ffmpeg && ${FORCE} -eq 0 ]]; then
  log "already installed: ${target}"
else
  mkdir -p "${work}/stage/bin"
  for i in "${!assets[@]}"; do
    name=${assets[${i}]}
    read -r url sha updated <<< "${infos[${i}]}"
    file="${work}/${name}"
    log "downloading ${name} (built ${updated})"
    curl -fL --retry 3 --progress-bar "${url}" -o "${file}" || die "download failed: ${url}"
    echo "${sha}  ${file}" | sha256sum -c --status - || die "SHA-256 mismatch for ${name}"
    log "sha256 ok"
    case ${name} in
      *.tar.xz) tar -xJf "${file}" -C "${work}/stage" --strip-components=1 ;;
      ffmpeg-*.gz) gzip -dc "${file}" > "${work}/stage/bin/ffmpeg" ;;
      ffprobe-*.gz) gzip -dc "${file}" > "${work}/stage/bin/ffprobe" ;;
      *) die "do not know how to unpack ${name}" ;;
    esac
  done
  chmod 755 "${work}/stage/bin/ffmpeg" "${work}/stage/bin/ffprobe"
  "${work}/stage/bin/ffmpeg" -hide_banner -version > /dev/null \
    || die "downloaded ffmpeg does not run here"
  mkdir -p "${DATA_DIR}"
  rm -rf "${target}"
  mv "${work}/stage" "${target}"
  log "installed to ${target}"
fi

# Point ${DATA_DIR}/current at this build, then link the tools into BIN_DIR.
ln -sfn "${build_id}" "${DATA_DIR}/current"
mkdir -p "${BIN_DIR}"
for tool in ffmpeg ffprobe; do
  link="${BIN_DIR}/${tool}"
  if [[ -e ${link} && ! -L ${link} ]]; then
    die "${link} exists and is not a symlink; remove it or pass --bin-dir"
  fi
  ln -sfn "${DATA_DIR}/current/bin/${tool}" "${link}"
done

resolved=$(command -v ffmpeg || true)
if [[ ${resolved} != "${BIN_DIR}/ffmpeg" ]]; then
  log "warning: 'ffmpeg' on PATH resolves to '${resolved:-nothing}', not ${BIN_DIR}/ffmpeg"
fi
"${BIN_DIR}/ffmpeg" -hide_banner -version | head -n1
