#!/usr/bin/env bash
# Instala o Blender 4.2 LTS em ~/blender (cacheado pelo Actions) e exporta BLENDER no GITHUB_ENV.
set -e
V=4.2.3
D="$HOME/blender"
if [ ! -x "$D/blender" ]; then
  mkdir -p "$D"
  for U in "https://download.blender.org/release/Blender4.2/blender-$V-linux-x64.tar.xz" \
           "https://mirrors.ocf.berkeley.edu/blender/release/Blender4.2/blender-$V-linux-x64.tar.xz"; do
    if curl -fL --retry 3 "$U" -o /tmp/blender.tar.xz; then break; fi
  done
  tar -xf /tmp/blender.tar.xz -C "$D" --strip-components=1
  rm -f /tmp/blender.tar.xz
fi
echo "BLENDER=$D/blender" >> "${GITHUB_ENV:-/dev/null}"
"$D/blender" -b --version | head -2
