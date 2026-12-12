# Technical reference

[Back to Wal Semantic](../README.md)

## Installation and cache

Wal Semantic requires Python 3.11+ and Pillow. The standalone generator does not require Pywal16. To use it as a backend, install both packages into the Python environment that runs `wal`. `wal-semantic install` copies one module to `pywal/backends/semantic.py`. It needs write access to that directory and refuses to replace an unrelated backend. A virtual environment avoids modifying a system installation.

`wal --backend` should list `semantic`. desktop theme manager discovers backends from that list, so point it to the same `wal` executable. If a Pywal16 upgrade removes the module, run `wal-semantic install` again.

Pywal16 does not include the backend version in its cache key. After upgrading Wal Semantic, remove the old `semantic` entries for the affected wallpaper from the Pywal cache's `wal/schemes` directory before regenerating it.

## ANSI slots

With `wal --backend semantic`, Pywal16 still writes `colors.json` (`color0` through `color15` in order), applies terminal escape sequences, and renders installed templates. Wal Semantic does not rewrite templates or application configurations.

| Base slot | Bright or companion slot |
| --- | --- |
| `0`: background (`special.background`) | `8`: muted neutral |
| `1`: red | `9`: urgency |
| `2`: primary accent, base | `10`: primary accent, bright |
| `3`: amber | `11`: warning |
| `4`: blue | `12`: bright blue |
| `5`: alternate accent, base | `13`: alternate accent, bright |
| `6`: cyan | `14`: bright cyan |
| `7`: near-foreground neutral | `15`: text and cursor (`special.foreground` / `special.cursor`) |

Slots `2/10` and `5/13` are adaptive, not necessarily green and magenta. In templates that use the semantic mapping, `1` can drive the Kitty bell and Qt visited links, `4` Qt links or selection, `10` the primary accent in GTK, Waybar, SwayNC, and dark Pywalfox, and `13` the alternate accent in dark Pywalfox. These mappings are template choices, not integrations installed by the backend.

Pywal16's `-l` flag selects a light background. The backend always produces 16 slots and accepts `--cols16` without applying its shading methods. Pywal options such as `--saturate`, `--contrast`, and `-b` can change the result after generation.

## Palette generation and contrast

The generator weights visible pixels by opacity, clusters them in OKLab, and maps the resulting colors into sRGB deterministically. Neutral tones and tints follow the wallpaper in both modes. Red, amber, blue, cyan, and the `success` green harmonize with the accent without leaving their hue families. Two already chromatic, nearly complementary accents receive a selective chroma lift; monochromatic and analogous schemes do not.

Chromatic colors target at least 4.5:1 against the generated opaque background. This does not cover wallpaper showing through transparency, arbitrary text/surface pairs, or colors changed by consumers. Using `color4` as link text and as a selected background under foreground text is two distinct contrast requirements; the `highlight` role is a separate selection surface.

## Named roles and JSON

```sh
wal-semantic generate /path/to/wallpaper.jpg > palette.json
wal-semantic generate --light /path/to/wallpaper.jpg > palette-light.json
```

The standalone command exports the 16 slots plus `roles`: `accent`, `accent-alt`, `focus`, `success`, `warning`, `urgent`, `highlight`, and `wheo`. `focus` uses the primary accent. `highlight` is a tinted neutral surface chosen to maximize contrast against the background while keeping foreground text at least 4.5:1 against the highlight. `wheo` is an ordered five-stop transition generated separately from the ANSI slots. The adaptive background is constrained by its stops rather than recoloring them.

Pywal16 exports only the public slots. To capture named roles in the same extraction, set `WAL_SEMANTIC_ROLES_FILE` to a path in a private directory and invoke Pywal16 with a fresh cache. The backend writes a sidecar of the form `{"version":1,"roles":{…}}`. No sidecar is written when the variable is unset, and a Pywal16 cache hit does not call the backend. The sidecar reflects the palette before Pywal16 post-processing; consumers must account for that if they use both outputs together.

## Development checks

```sh
python -m unittest -v
```

The unit tests require Pillow. With Pywal16 installed, the integration test installs and invokes the backend on a temporary copy of Pywal16, without editing user configuration.
