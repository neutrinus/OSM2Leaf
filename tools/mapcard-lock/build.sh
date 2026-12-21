#!/bin/sh
# Build MapCardLock.exe: fetch LeafSDTools at a pinned commit and compile in
# the CeGCC image LeafSDTools uses. Output: build/sh4/MapCardLock.exe
set -eu
cd "$(dirname "$0")"
LSD_URL=https://github.com/developerfromjokela/leafsdtools
LSD_REV=59c83fe
IMAGE=ghcr.io/palian-tech/cegcc:v9.3.0-ce.1
if [ ! -d build/leafsdtools/.git ]; then
  mkdir -p build
  git clone -q "$LSD_URL" build/leafsdtools
fi
git -C build/leafsdtools checkout -q "$LSD_REV"
docker run --rm -v "$PWD":/w -w /w "$IMAGE" sh -c 'make && make check'
sha256sum build/sh4/MapCardLock.exe
