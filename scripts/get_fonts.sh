#!/usr/bin/env bash
# Baixa as fontes do HUD (Press Start 2P para legendas, Rajdhani para o HUD). Se falhar, o HUD usa DejaVu.
mkdir -p fonts
B=https://github.com/google/fonts/raw/main/ofl
curl -fsSL "$B/pressstart2p/PressStart2P-Regular.ttf" -o fonts/PressStart2P-Regular.ttf || echo "aviso: PressStart2P não baixou"
curl -fsSL "$B/rajdhani/Rajdhani-Bold.ttf" -o fonts/Rajdhani-Bold.ttf || echo "aviso: Rajdhani não baixou"
ls -la fonts
