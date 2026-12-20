#!/usr/bin/env bash
# Name the retcomm-toolchains release that a release run builds with, and check its packs.
#
# Usage:
#   scripts/toolchain_pin.sh [<tag>]
#
# Without a tag it is the release recorded in toolchain_pins.txt. A release's files can be
# replaced under the same tag, so the recorded SHA-256 of every pack has to be the digest that
# GitHub publishes for the file now; a difference stops the run. Another tag has no recorded
# digests: it only has to exist, and a warning says that its packs were not checked.
#
# Prints tag=<tag>; under Actions also writes it to $GITHUB_OUTPUT. Needs gh, under Actions with
# GH_TOKEN set.
set -euo pipefail

REPO="TechnicallyComputers/retcomm-toolchains"
PINS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/toolchain_pins.txt"

fail() {
  echo "::error::toolchain_pin.sh: $*" >&2
  exit 1
}

[[ -f "${PINS}" ]] || fail "${PINS} is missing"
RECORDED="$(sed -n 's/^tag=//p' "${PINS}" | tr -d '[:space:]')"
[[ -n "${RECORDED}" ]] || fail "toolchain_pins.txt names no tag"
TAG="${1:-${RECORDED}}"
# The tag becomes part of a URL and of a cache key.
[[ "${TAG}" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || fail "'${TAG}' is not a release tag"

PUBLISHED="$(gh api "repos/${REPO}/releases/tags/${TAG}" \
  --jq '.assets[] | "\(.name)=\(.digest // "" | ltrimstr("sha256:"))"')" \
  || fail "cannot read release ${TAG} of ${REPO}"

if [[ "${TAG}" != "${RECORDED}" ]]; then
  echo "::warning::toolchain ${TAG} is not the recorded release (${RECORDED}); its packs are not checked"
else
  CHECKED=0
  while IFS='=' read -r asset want; do
    [[ "${asset}" == *.zip ]] || continue
    got="$(printf '%s\n' "${PUBLISHED}" | tr -d '\r' | awk -F= -v a="${asset}" '$1 == a { print $2 }')"
    [[ -n "${got}" ]] || fail "release ${TAG} publishes no digest for ${asset}"
    [[ "${got}" == "${want}" ]] || fail "${asset} of ${TAG} is not the recorded file: published ${got}, recorded ${want}"
    echo "${asset}: ok (${got:0:12})"
    CHECKED=$((CHECKED + 1))
  done < <(tr -d ' \t\r' < "${PINS}")
  [[ "${CHECKED}" -eq 3 ]] || fail "toolchain_pins.txt records ${CHECKED} packs, expected 3"
fi

echo "tag=${TAG}"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  echo "tag=${TAG}" >>"${GITHUB_OUTPUT}"
fi
