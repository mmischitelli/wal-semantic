# Wal Semantic

**A wallpaper-driven color palette for Pywal16.** Let each wallpaper set the mood without changing which colors mean focus, warning, or urgency.

[Quick start](#quick-start) · [Technical reference](docs/technical-reference.md) · [MIT License](LICENSE)

![Dark Aurora theme preview with wallpaper, terminal, interface accents, and color swatches](docs/screenshots/aurora.webp)

## What you can do

- **Theme your desktop from a wallpaper.** Generate light or dark palettes with tinted surfaces and two accents drawn from the image.
- **Keep familiar color cues.** Warnings stay amber and urgency stays red, even when your wallpaper changes.
- **Keep your Pywal setup.** Select `semantic` like any other backend. Pywal still handles your terminal, templates, and `colors.json`. You can also export the palette and its named roles as JSON without running Pywal.

| Desert · light | Tide · dark |
| --- | --- |
| ![Light Desert palette with warm surfaces and clay accents](docs/screenshots/desert.webp) | ![Dark Tide palette with cool surfaces and cyan accents](docs/screenshots/tide.webp) |

These are illustrated previews using real Wal Semantic output from original demo wallpapers. Wal Semantic generates colors, not the interface shown.

## Quick start

From a checkout, use Python 3.11 or newer:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install . pywal16
wal-semantic install
wal --backend semantic -i /path/to/wallpaper.jpg
```

Add `-l` for a light palette. To try the colors without applying a desktop theme, run `wal-semantic generate /path/to/wallpaper.jpg`.

If you already use Pywal16 or desktop theme manager, use the same Python environment and `wal` executable for both installation and daily use. See the [technical reference](docs/technical-reference.md#installation-and-cache) for permissions, cache behavior, and integration.
