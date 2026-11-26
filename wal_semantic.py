"""Wal Semantic: a standalone Pywal16 backend and palette generator."""

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path


# Keep this module standalone: Pywal imports a copy as pywal.backends.semantic.

def _linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _lab(rgb):
    r, g, b = (_linear(c / 255) for c in rgb)
    l = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _rgb(l, c, h):
    def channels(chroma):
        a, b = chroma * math.cos(h), chroma * math.sin(h)
        x = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3
        y = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3
        z = (l - 0.0894841775 * a - 1.2914855480 * b) ** 3
        return (4.0767416621 * x - 3.3077115913 * y + 0.2309699292 * z,
                -1.2684380046 * x + 2.6097574011 * y - 0.3413193965 * z,
                -0.0041960863 * x - 0.7034186147 * y + 1.7076147010 * z)

    def in_gamut(rgb):
        return all(0 <= x <= 1 for x in rgb)

    rgb = channels(c)
    if not in_gamut(rgb):
        lo, hi = 0, c
        for _ in range(14):
            mid = (lo + hi) / 2
            if in_gamut(channels(mid)):
                lo = mid
            else:
                hi = mid
        rgb = channels(lo)
    return tuple(round(255 * (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055))
                 for x in rgb)


def _hex(rgb):
    return '#%02x%02x%02x' % rgb


def _contrast(a, b):
    def y(rgb):
        return sum(w * _linear(c / 255) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))

    lo, hi = sorted((y(a), y(b)))
    return (hi + 0.05) / (lo + 0.05)


def _distance2(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def _clusters(image):
    from PIL import Image, ImageOps

    with Image.open(image) as source:
        sample = ImageOps.exif_transpose(source).convert('RGBA')
        sample.thumbnail((160, 160))
        # Ignore fully transparent pixels and weight partially visible ones by coverage.
        rgba = iter(sample.tobytes())
        visible = [(r, g, b, a) for r, g, b, a in zip(rgba, rgba, rgba, rgba) if a]
    if not visible:
        return [((0.5, 0.0, 0.0), 1.0)]

    # Bound the sample set before weighted, deterministic OKLab clustering.
    strip = Image.new('RGB', (len(visible), 1))
    strip.putdata([(r, g, b) for r, g, b, _ in visible])
    reduced = strip.quantize(colors=64, method=Image.Quantize.MEDIANCUT)
    palette = reduced.getpalette()
    histogram = [0] * (len(palette) // 3)
    for index, (_, _, _, alpha) in zip(reduced.tobytes(), visible):
        histogram[index] += alpha
    total = sum(histogram)
    points = [(_lab(palette[3 * i:3 * i + 3]), n / total)
              for i, n in enumerate(histogram) if n]
    centers = [max(points, key=lambda p: p[1])[0]]
    for _ in range(min(7, len(points) - 1)):
        centers.append(max(points, key=lambda p: math.sqrt(p[1]) * min(
            _distance2(p[0], center) for center in centers))[0])

    for _ in range(8):
        groups = [[0.0, 0.0, 0.0, 0.0] for _ in centers]
        for point, weight in points:
            group = groups[min(range(len(centers)), key=lambda i: _distance2(point, centers[i]))]
            for i in range(3):
                group[i] += point[i] * weight
            group[3] += weight
        next_centers = [tuple(x / w for x in (l, a, b)) if w else center
                        for (l, a, b, w), center in zip(groups, centers)]
        if next_centers == centers:
            break
        centers = next_centers
    return [(center, group[3]) for center, group in zip(centers, groups) if group[3]]


def _hue_distance(a, b):
    return abs(math.remainder(a - b, math.tau))


def _visible(l, c, h, background, light, ratio):
    direction = -1 if light else 1
    while True:
        rgb = _rgb(l, c, h)
        if _contrast(rgb, background) >= ratio or l in (0.025, 0.975):
            return rgb
        l = min(0.975, max(0.025, l + direction * 0.008))


def _generate(img, light):
    clusters = _clusters(img)
    seeds = [(math.atan2(b, a), math.hypot(a, b), weight)
             for (_, a, b), weight in clusters]
    dominant = max(seeds, key=lambda p: p[2])
    chromatic = [p for p in seeds if p[1] >= 0.035 and p[2] >= 0.015]
    primary = max(chromatic, key=lambda p: p[1] * p[2] ** 0.35, default=dominant)
    alternatives = [p for p in chromatic if _hue_distance(p[0], primary[0]) >= math.radians(32)]
    secondary = max(alternatives, key=lambda p: p[1] * p[2] ** 0.35 *
                    min(_hue_distance(p[0], primary[0]), 1.5), default=None)
    hue, chroma, _ = primary
    c = min(0.18, max(0.075, chroma)) if chromatic else min(chroma, 0.025)
    neutral_hue, neutral_c, _ = dominant
    neutral_c = min(neutral_c * 0.24, 0.022)
    background = _rgb(0.95 if light else 0.22, neutral_c, neutral_hue)
    foreground = _rgb(0.20 if light else 0.90, neutral_c * 0.45, neutral_hue)
    base, bright = (0.52, 0.43) if light else (0.59, 0.73)

    def pair(h, c, offset=0):
        return (_visible(base + offset, c * 0.85, h, background, light, 4.5),
                _visible(bright + offset, c, h, background, light, 4.5))

    accent = pair(hue, c)
    if secondary is None:
        alt_hue, alt_c = hue, c * 0.5
        alt = pair(alt_hue, alt_c, -0.12 if light else 0.11)
    else:
        alt_hue, alt_chroma, _ = secondary
        alt_c = min(0.18, max(0.08, alt_chroma))
        alt = pair(alt_hue, alt_c)

    used = [tuple(_lab(rgb) for rgb in colors) for colors in (accent, alt)]

    def family(degrees, radius, minimum, offset=0):
        center = math.radians(degrees)
        candidates = [(center + math.radians(d), minimum, 0.0) for d in (0, -radius, radius)]
        candidates += [(h, min(0.20, max(c, minimum)), w) for h, c, w in chromatic
                       if _hue_distance(h, center) <= math.radians(radius)]

        def score(item):
            h, chroma, weight = item
            colors = pair(h, chroma, offset)
            lab = tuple(_lab(rgb) for rgb in colors)
            separation = min(math.sqrt(_distance2(a, b)) for previous in used
                             for a, b in zip(previous, lab))
            return min(separation, 0.10) + 0.018 * math.sqrt(weight) - 0.008 * _hue_distance(h, center), colors, lab

        _, colors, lab = max(map(score, candidates), key=lambda item: item[0])
        used.append(lab)
        return colors

    red = family(25, 16, 0.16)
    amber = family(80, 18, 0.13)
    # Qt uses this base for selection with foreground over it, as well as links.
    # Keep the base subdued; the two Qt contrast requirements need separate inks.
    blue = family(255, 18, 0.13, 0.035 if light else -0.035)
    cyan = family(193, 20, 0.105)
    dim = _rgb(0.67 if light else 0.50, neutral_c * 0.8, neutral_hue)
    neutral = _rgb(0.33 if light else 0.77, neutral_c * 0.55, neutral_hue)
    pairs = [(background, dim), red, accent, amber, blue, alt, cyan, (neutral, foreground)]
    colors = [pair[i] for i in range(2) for pair in pairs]

    # Build WHEO separately; interpolating a shortest hue arc keeps the stops
    # ordered even when the seed hues straddle 0°. Use a tonal ramp otherwise.
    delta = math.remainder(alt_hue - hue, math.tau)
    wheo = [_visible((0.52 - 0.065 * i if light else 0.62 + 0.056 * i),
                     c + (alt_c - c) * i / 4, hue + delta * i / 4,
                     background, light, 4.5) for i in range(5)]
    # Selection highlight: maximize the distance from the background while keeping
    # the foreground ink readable on top of it.
    def surface(l0, chroma, hue):
        direction = -1 if light else 1
        l, best = l0, None
        while True:
            rgb = _rgb(l, chroma, hue)
            if _contrast(foreground, rgb) >= 4.5 and (best is None or
                    _contrast(rgb, background) > _contrast(best, background)):
                best = rgb
            if l in (0.025, 0.975):
                return best if best is not None else rgb
            l = min(0.975, max(0.025, l + direction * 0.008))
    highlight = surface(0.87 if light else 0.34, min(neutral_c * 1.4, 0.03), neutral_hue)
    roles = {
        'accent': colors[10], 'accent-alt': colors[13], 'urgent': colors[9],
        'warning': colors[11], 'success': _visible(bright, 0.14, math.radians(145), background, light, 4.5),
        'focus': colors[10], 'highlight': highlight, 'wheo': wheo,
    }
    return colors, roles


def _hex_roles(roles):
    return {key: [_hex(rgb) for rgb in value] if key == 'wheo' else _hex(value)
            for key, value in roles.items()}


def get(img, light=False, **kwargs):
    """Pywal backend entry point. The 16 semantic slots need no --cols16 shading."""
    colors, roles = _generate(img, light)
    if output := os.environ.get('WAL_SEMANTIC_ROLES_FILE'):
        # The caller owns this private candidate directory and reads after wal exits.
        Path(output).write_text(json.dumps({'version': 1, 'roles': _hex_roles(roles)}),
                                encoding='utf-8')
    return [_hex(rgb) for rgb in colors]


def _install():
    spec = importlib.util.find_spec('pywal')
    if spec is None or not spec.origin:
        raise ValueError('Pywal16 non trovato in questo interprete Python')
    target = Path(spec.origin).parent / 'backends' / 'semantic.py'
    source = Path(__file__).read_bytes()
    if target.exists() and not target.read_bytes().startswith(b'"""Wal Semantic:'):
        raise ValueError(f'backend estraneo già presente: {target}')
    # Atomic replacement: a running Pywal sees either the old or the new module.
    import tempfile
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix='.tmp', prefix='__semantic', delete=False) as temp:
        staging = Path(temp.name)
        try:
            temp.write(source)
            temp.close()
            staging.chmod(0o644)
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('install', help='installa semantic nel Pywal16 di questo interprete')
    export = actions.add_parser('generate', help='esporta JSON Pywal e ruoli semantici')
    export.add_argument('image', type=Path)
    export.add_argument('--light', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'install':
            _install()
        else:
            colors, roles = _generate(args.image, args.light)
            print(json.dumps({
                'wallpaper': str(args.image.resolve()), 'alpha': '100',
                'special': {'background': _hex(colors[0]), 'foreground': _hex(colors[15]), 'cursor': _hex(colors[15])},
                'colors': {f'color{i}': _hex(rgb) for i, rgb in enumerate(colors)},
                'roles': _hex_roles(roles),
            }, indent=2))
    except (ImportError, OSError, ValueError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')


if __name__ == '__main__':
    main()
