#!/usr/bin/env bash
# Build + sign a Nockster firmware release inside the container, then copy the
# artifacts to /out. The signing key is mounted read-only at /keys/signing.key
# (outside the repo root, as nockster-cli requires).
set -euo pipefail

# Authenticate cargo to private SWPSCO git deps (tx-types, nockchain, ...).
# GIT_AUTH_TOKEN is a scoped token with read access, injected at `docker run`.
if [[ -n "${GIT_AUTH_TOKEN:-}" ]]; then
  git config --global \
    url."https://x-access-token:${GIT_AUTH_TOKEN}@github.com/".insteadOf \
    "https://github.com/"
fi
export CARGO_NET_GIT_FETCH_WITH_CLI=true

source "$HOME/export-esp.sh"
export PATH="${ESPTOOL_VENV:-$HOME/.venv/esptool}/bin:$HOME/.local/bin:$PATH"

if [[ -n "${ESPSECURE:-}" ]]; then
  if ! command -v "$ESPSECURE" >/dev/null 2>&1; then
    echo "configured ESPSECURE is not executable: $ESPSECURE" >&2
    exit 1
  fi
elif command -v espsecure >/dev/null 2>&1; then
  export ESPSECURE="$(command -v espsecure)"
elif command -v espsecure.py >/dev/null 2>&1; then
  export ESPSECURE="$(command -v espsecure.py)"
else
  echo "espsecure not found; install esptool or set ESPSECURE=/path/to/espsecure" >&2
  exit 1
fi
echo "Using ESPSECURE=$ESPSECURE"

: "${RELEASE_VERSION:?set RELEASE_VERSION (integer u32)}"
: "${FW_PROFILE:=production}"
: "${NOCKSTER_UPDATE_PUBKEY_SHA256_HEX:?set NOCKSTER_UPDATE_PUBKEY_SHA256_HEX (public trust anchor)}"
KEY_FILE="${UPDATE_SIGNING_KEY_FILE:-/keys/signing.key}"
SECURE_BOOT_KEY_FILE="${SECURE_BOOT_KEY_FILE:-/keys/secure-boot-v2-rsa.pem}"

if ! [[ "$RELEASE_VERSION" =~ ^[0-9]+$ ]]; then
  echo "RELEASE_VERSION must be an integer u32 (got '$RELEASE_VERSION')" >&2
  exit 1
fi
FIRMWARE_ARTIFACT="nockster-fw-v${RELEASE_VERSION}.bin"
BUNDLE_ARTIFACT="nockster-fw-v${RELEASE_VERSION}.update.json"

if [[ ! -f "$KEY_FILE" ]]; then
  echo "signing key not found at $KEY_FILE (mount it read-only)" >&2
  exit 1
fi
if [[ "$FW_PROFILE" == "production" && ! -f "$SECURE_BOOT_KEY_FILE" ]]; then
  echo "secure boot v2 key not found at $SECURE_BOOT_KEY_FILE (mount it read-only for production releases)" >&2
  exit 1
fi

export NOCKSTER_UPDATE_PUBKEY_SHA256_HEX

if [[ "$FW_PROFILE" == "production" ]]; then
  # Production OTA images must be signed for ESP Secure Boot v2 before the
  # update manifest is signed, so the manifest hash covers the bootable image.
  make signed-update-secure-boot-v2 \
    FW_PROFILE="$FW_PROFILE" \
    NOCKSTER_RELEASE_VERSION="$RELEASE_VERSION" \
    UPDATE_SIGNING_KEY_FILE="$KEY_FILE" \
    SECURE_BOOT_KEY_FILE="$SECURE_BOOT_KEY_FILE" \
    ALLOW_UNSIGNED_PRODUCTION=1
else
  # Dev/chip-security OTA bundles are useful for reversible update testing on
  # non-secure-booted boards.
  make signed-update \
    FW_PROFILE="$FW_PROFILE" \
    NOCKSTER_RELEASE_VERSION="$RELEASE_VERSION" \
    UPDATE_SIGNING_KEY_FILE="$KEY_FILE" \
    ALLOW_UNSIGNED_PRODUCTION=1
fi

# OTA release index with versioned relative asset URLs (published to R2 at
# bin.nockster.com/nockster/updates/ by the firmware-release workflow). Keep the
# artifact URLs immutable so a fresh latest.json cannot pair with a cached old
# nockster-fw.bin from a previous release.
cargo run -q -p nockster-cli --bin nockster-cli -- update index \
  --bundle target/update/nockster-fw.update.json \
  --firmware target/update/nockster-fw.bin \
  --bundle-url "$BUNDLE_ARTIFACT" \
  --firmware-url "$FIRMWARE_ARTIFACT" \
  --out target/update/latest.json

mkdir -p /out
cp target/update/nockster-fw.bin "/out/$FIRMWARE_ARTIFACT"
cp target/update/nockster-fw.update.json "/out/$BUNDLE_ARTIFACT"
cp target/update/latest.json /out/latest.json
echo "Artifacts written to /out:"
ls -l /out
