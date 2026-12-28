# Environment renderer V6

V6 is the photograph-first environment renderer. It replaces the V3–V5 approach of drawing artificial scene geometry and layering unrelated photographic texture over it.

## What changed

- Uses one real local photograph as the complete scene plate. By default it prefers `assets/environment/v4/ghat.jpg`, then `distant_bank.jpg`.
- Does not draw synthetic trees, temples, water, ghats, platforms or foreground objects.
- Does not paste unrelated sky and water photographs into mismatched regions.
- Applies restrained colour grading, edge recovery and optional fine grain to the same photograph.
- Refuses to render if the required photo source is missing. There is no silent procedural fallback.
- Works offline at render time with Pillow and NumPy.

## Render on the phone

First ensure the existing V4 photographs are present:

```bash
cd ~/Freefall-Cinematic-Engine-Repo
bash download_v4_assets.sh
```

Then render:

```bash
python environment_renderer_v6.py \
  --output exports/environment-vrindavan-v6.png \
  --width 1920 --height 1080
```

If the crop needs adjustment, change the focal point without editing the source photo:

```bash
python environment_renderer_v6.py --source ghat \
  --focal-x 0.50 --focal-y 0.68 \
  --output exports/environment-vrindavan-v6-alt.png --force
```

Available controls:
- `--source auto|ghat|distant_bank`
- `--look neutral|dawn|cinematic`
- `--focal-x` and `--focal-y`, each 0–1
- `--detail` 0–1.2
- `--grain` 0–2
- Resolution 640×360 through 2560×1440

V6 is a photo-based environment plate, not a neural image generator. The quality ceiling depends on the resolution, composition and licensing of the local source photograph. It deliberately avoids claiming that sharpening or colour grading creates missing scene detail.

## Asset licensing

The existing V4 asset manifest documents the Wikimedia source and licenses. Check the source pages and comply with attribution/share-alike terms before distributing derivatives. Keep the original source photographs local; this repository contains only the renderer.
