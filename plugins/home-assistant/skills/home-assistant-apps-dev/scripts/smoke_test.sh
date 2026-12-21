#!/usr/bin/env bash
# smoke_test.sh - build an HA OS app and run it under its real s6-overlay /init,
# without a Supervisor. Options reach bashio::config through bashio's cache.
#
# Usage: smoke_test.sh [options] APP_DIR
#   -o, --options FILE   options JSON (default: {} ); seeded as bashio's options
#                        cache and as /data/options.json
#   -a, --arch ARCH      BUILD_ARCH build argument (default: amd64)
#   -w, --wait SECONDS   time to let the services start (default: 8)
#   -p, --publish SPEC   port mapping passed to the engine, repeatable
#                        (for example 127.0.0.1:12947:2947)
#   -e, --engine NAME    podman or docker (default: podman if found)
#   -k, --keep           leave the container running for more checks
#   -h, --help           show this help
#
# Output: build result, the container log, then one line
#   RESULT running|exited <code>   container=<name> image=<tag>
# Exit status: 0 when the app is still running after --wait, 1 when it
# exited, 2 on bad usage or a failed build.
#
# Limits: only bashio::config gets data (from the cache). Other Supervisor API
# calls (bashio::app.*, services, ingress port) fail, and there is no ingress
# proxy, so requests to an ingress port come from the engine's gateway, not
# 172.30.32.2.

set -euo pipefail

usage() {
  sed -n '2,/^$/s/^# \{0,1\}//p' "$0"
  exit "${1:-2}"
}

options_file=""
arch=amd64
wait_seconds=8
engine=""
keep=false
declare -a publish=()

while [[ $# -gt 0 ]]; do
  case "$1" in
  -o | --options)
    options_file=${2:?}
    shift
    ;;
  -a | --arch)
    arch=${2:?}
    shift
    ;;
  -w | --wait)
    wait_seconds=${2:?}
    shift
    ;;
  -p | --publish)
    publish+=(-p "${2:?}")
    shift
    ;;
  -e | --engine)
    engine=${2:?}
    shift
    ;;
  -k | --keep) keep=true ;;
  -h | --help) usage 0 ;;
  -*)
    echo "error: unknown option $1" >&2
    usage 2
    ;;
  *) break ;;
  esac
  shift
done

[[ $# -eq 1 ]] || usage 2
app_dir=$(cd "$1" 2>/dev/null && pwd) || {
  echo "error: no such directory: $1" >&2
  exit 2
}
[[ -f "${app_dir}/Dockerfile" ]] || {
  echo "error: no Dockerfile in ${app_dir}" >&2
  exit 2
}

if [[ -z "${engine}" ]]; then
  if command -v podman >/dev/null; then
    engine=podman
  elif command -v docker >/dev/null; then
    engine=docker
  else
    echo "error: neither podman nor docker found" >&2
    exit 2
  fi
fi

slug=$(basename "${app_dir}")
image="local/${slug}:smoke"
container="${slug}-smoke"

work=$(mktemp -d "${TMPDIR:-/tmp}/haos-smoke.XXXXXX")
if [[ -n "${options_file}" ]]; then
  [[ -f "${options_file}" ]] || {
    echo "error: no such options file: ${options_file}" >&2
    exit 2
  }
  cp -- "${options_file}" "${work}/options.json"
else
  printf '{}' >"${work}/options.json"
fi
chmod 644 "${work}/options.json"

echo "== build ${image} (BUILD_ARCH=${arch}, ${engine})"
if ! "${engine}" build -q -t "${image}" --build-arg "BUILD_ARCH=${arch}" "${app_dir}" >"${work}/build.log" 2>&1; then
  cat "${work}/build.log" >&2
  echo "RESULT build-failed image=${image}"
  exit 2
fi

# Replace a container left by an earlier run, so a retry starts clean.
"${engine}" stop -t 5 "${container}" >/dev/null 2>&1 || true
"${engine}" container rm -f "${container}" >/dev/null 2>&1 || true

selinux=""
[[ "${engine}" == podman ]] && selinux=",Z"
"${engine}" run -d --name "${container}" "${publish[@]}" \
  -v "${work}/options.json:/tmp/.bashio/addons.self.options.config.cache:ro${selinux}" \
  -v "${work}/options.json:/data/options.json:ro${selinux}" \
  "${image}" >/dev/null

sleep "${wait_seconds}"
echo "== log ${container}"
"${engine}" logs "${container}" 2>&1 || true

state=$("${engine}" inspect -f '{{.State.Running}} {{.State.ExitCode}}' "${container}")
running=${state%% *}
code=${state##* }

if [[ "${running}" == true ]]; then
  echo "RESULT running container=${container} image=${image}"
  if [[ "${keep}" == false ]]; then
    "${engine}" stop -t 10 "${container}" >/dev/null
  fi
  exit 0
fi
echo "RESULT exited ${code} container=${container} image=${image}"
exit 1
