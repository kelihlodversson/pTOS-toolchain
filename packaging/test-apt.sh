#!/usr/bin/env bash
set -euo pipefail
: "${APT_REPOSITORY_URL:?Missing APT_REPOSITORY_URL}"
: "${RELEASE_TAG:?Missing RELEASE_TAG}"
version=$(bash packaging/release-version.sh "$RELEASE_TAG")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
curl -fsSL "$APT_REPOSITORY_URL/ptos-archive-keyring.gpg" -o "$work/keyring.gpg"
sudo install -m 644 "$work/keyring.gpg" /usr/share/keyrings/ptos-archive-keyring.gpg
printf 'deb [arch=amd64 signed-by=/usr/share/keyrings/ptos-archive-keyring.gpg] %s stable main\n' "$APT_REPOSITORY_URL" |
  sudo tee /etc/apt/sources.list.d/ptos.list
# Pages deployments and their metadata caches can take minutes to converge.
for attempt in {1..20}; do
  if sudo apt-get -o APT::Update::Error-Mode=any -o Acquire::Retries=3 update; then
    break
  fi
  if [[ $attempt == 20 ]]; then exit 1; fi
  sleep 15
done
sdk_packages=(ptos-sdk-m68k ptos-sdk-arm ptos-sdk-x86-64)
packages=()
for package in "${sdk_packages[@]}"; do
  apt-cache madison "$package" | awk -v expected="$version" '$3 == expected { found=1 } END { exit !found }'
  packages+=("$package=$version")
done
if apt-cache madison ptos-toolchain | awk -v expected="$version" '$3 == expected { found=1 } END { exit !found }'; then
  # A newer published release may otherwise supply the SDK candidates.
  printf 'Package: %s\nPin: version %s\nPin-Priority: 1001\n' "${sdk_packages[*]}" "$version" > "$work/preferences"
  sudo apt-get -o "Dir::Etc::Preferences=$work/preferences" install -y "ptos-toolchain=$version"
else
  echo "Legacy three-package release $version: installing SDKs directly"
  sudo apt-get install -y "${packages[@]}"
fi
bash packaging/test-installed.sh "$version"
