# VQQ: Você tem a bunda vermelha

Vídeo 3D de verdade (Blender/Cycles, sem IA) renderizado no GitHub Actions. HUD azul feito em Python.

- `roteiro/roteiro.json`: fonte única (frases, shots, HUD). `roteiro/elevenlabs.txt`: texto limpo para a voz.
- `blender/scene.py`: cena 3D low-poly. `scripts/`: sync de áudio, HUD, montagem.
- **CI** (`ci.yml`): testes curtos a cada push, previews em baixa qualidade na branch `ci-artifacts`.
- **Render final** (`render.yml`): suba o MP3 em `audio/voz.mp3` (ou rode o workflow à mão). Renderiza em chunks paralelos, 1080x1920, 30 fps, e publica o MP4 em *Releases*.
