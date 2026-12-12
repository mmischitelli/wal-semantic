import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

import wal_semantic as semantic


def rgb(color):
    return tuple(bytes.fromhex(color[1:]))


class SemanticPalette(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def image(self, first, second=None):
        filename = self.root / 'wallpaper.png'
        image = Image.new('RGBA', (64, 40), first)
        if second is not None:
            image.paste(second, (42, 0, 64, 40))
        image.save(filename)
        return filename

    def test_public_palette_is_readable_in_both_modes(self):
        fixtures = [((28, 47, 68, 255), (182, 76, 139, 255)),
                    ((255, 30, 20, 255), (255, 201, 34, 255)),
                    ((83, 83, 83, 255), None), ((210, 20, 91, 0), None)]
        for first, second in fixtures:
            for light in (False, True):
                with self.subTest(first=first, light=light):
                    path = self.image(first, second)
                    colors = [rgb(color) for color in semantic.get(path, light)]
                    self.assertGreaterEqual(semantic._contrast(colors[0], colors[15]), 7)
                    for i in (1, 2, 3, 4, 5, 6):
                        self.assertGreaterEqual(semantic._contrast(colors[i], colors[0]), 4.5)
                        self.assertGreater(semantic._contrast(colors[i + 8], colors[0]),
                                           semantic._contrast(colors[i], colors[0]))
                    self.assertGreater(semantic._distance2(semantic._lab(colors[10]),
                                                           semantic._lab(colors[13])), 0.006)

    def test_wallpaper_changes_accent_not_urgency_family(self):
        blue = semantic.get(self.image((30, 90, 185, 255)))
        pink = semantic.get(self.image((180, 50, 135, 255)))
        self.assertGreater(semantic._distance2(semantic._lab(rgb(blue[10])),
                                               semantic._lab(rgb(pink[10]))), 0.02)
        for colors in (blue, pink):
            red, green, blue_channel = rgb(colors[9])
            self.assertGreater(red, max(green, blue_channel) + 40)

    def test_wallpaper_changes_neutrals_and_families_even_without_matching_source_hues(self):
        cool = (43, 61, 190, 255)
        warm = (235, 193, 64, 255)
        for light in (False, True):
            with self.subTest(light=light):
                cool_colors = list(map(rgb, semantic.get(self.image(cool), light)))
                warm_colors = list(map(rgb, semantic.get(self.image(warm), light)))
                cool_bg, warm_bg = (semantic._lab(colors[0]) for colors in (cool_colors, warm_colors))
                self.assertLess(cool_bg[2], -0.02)
                self.assertGreater(warm_bg[2], 0.02)
                # The ramp can cap lightness on a saturated wallpaper; isolate tone with grays.
                dark_bg, pale_bg = (semantic._lab(rgb(semantic.get(self.image((v, v, v, 255)), light)[0]))
                                    for v in (25, 235))
                self.assertGreater(pale_bg[0] - dark_bg[0], 0.02)
                # Neither wallpaper is red, but each should give urgency its own tint.
                self.assertGreater(semantic._distance2(semantic._lab(cool_colors[9]),
                                                       semantic._lab(warm_colors[9])), 0.001)
                for red, green, blue in (cool_colors[9], warm_colors[9]):
                    self.assertGreater(red, max(green, blue) + 40)

    def test_strong_opposing_accents_are_more_vivid_than_analogous_ones(self):
        rose = (218, 52, 104, 255)
        warm = (213, 106, 52, 255)
        teal = (0, 164, 151, 255)
        for light in (False, True):
            with self.subTest(light=light):
                analogous = list(map(rgb, semantic.get(self.image(rose, warm), light)))
                opposing = list(map(rgb, semantic.get(self.image(rose, teal), light)))
                _, a, b = semantic._lab(analogous[10])
                _, x, y = semantic._lab(opposing[10])
                self.assertGreater((x * x + y * y) ** 0.5 - (a * a + b * b) ** 0.5,
                                   0.006 if light else 0.015)
                for base in (2, 5):
                    self.assertGreaterEqual(semantic._contrast(opposing[base], opposing[0]), 4.5)
                    self.assertGreater(semantic._contrast(opposing[base + 8], opposing[0]),
                                       semantic._contrast(opposing[base], opposing[0]))

    def test_wheo_progression_and_transparent_background_noise(self):
        path = self.image((25, 89, 186, 255), (0, 0, 0, 0))
        expected = semantic.get(path)
        path = self.image((25, 89, 186, 255), (225, 19, 71, 0))
        self.assertEqual(semantic.get(path), expected)
        for light in (False, True):
            raw = subprocess.check_output([sys.executable, semantic.__file__, 'generate',
                                           *(['--light'] if light else []), path], text=True)
            palette = json.loads(raw)
            stops = list(map(rgb, palette['roles']['wheo']))
            self.assertEqual(len(set(stops)), 5)
            luminance_order = [semantic._lab(stop)[0] for stop in stops]
            self.assertEqual(luminance_order, sorted(luminance_order, reverse=light))
            background = rgb(palette['special']['background'])
            self.assertTrue(all(semantic._contrast(stop, background) >= 4.5 for stop in stops))

    def test_highlight_role_is_a_distinct_surface_with_readable_foreground(self):
        fixtures = [((28, 47, 68, 255), (182, 76, 139, 255)), ((83, 83, 83, 255), None)]
        for first, second in fixtures:
            for light in (False, True):
                with self.subTest(first=first, light=light):
                    path = self.image(first, second)
                    palette = json.loads(subprocess.check_output(
                        [sys.executable, semantic.__file__, 'generate',
                         *(['--light'] if light else []), path], text=True))
                    highlight = rgb(palette['roles']['highlight'])
                    background = rgb(palette['special']['background'])
                    foreground = rgb(palette['special']['foreground'])
                    self.assertGreaterEqual(semantic._contrast(highlight, background), 2.0)
                    self.assertGreaterEqual(semantic._contrast(foreground, highlight), 4.5)

    @unittest.skipUnless(importlib.util.find_spec('pywal'), 'requires installed Pywal16')
    def test_pywal_installs_discovers_and_exports_backend(self):
        pywal = importlib.util.find_spec('pywal')
        shutil.copytree(Path(pywal.origin).parent, self.root / 'pywal',
                        ignore=shutil.ignore_patterns('__pycache__'))
        image = self.image((22, 56, 120, 255), (170, 71, 110, 255))
        cache = self.root / 'cache' / 'wal'
        env = dict(os.environ, HOME=str(self.root), XDG_CONFIG_HOME=str(self.root / 'config'),
                   XDG_CACHE_HOME=str(cache.parent), XDG_STATE_HOME=str(self.root / 'state'),
                   PYWAL_CACHE_DIR=str(cache), PYTHONPATH=str(self.root), NO_FUN='1', EASTEREGGS='0')
        env.pop('WAL_SEMANTIC_ROLES_FILE', None)

        def run(*args):
            result = subprocess.run([sys.executable, *args], cwd=self.root, env=env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout + result.stderr

        run(semantic.__file__, 'install')
        self.assertIn('- semantic', run('-m', 'pywal', '--backend'))
        self.assertIn('Using semantic backend.', run('-m', 'pywal', '-n', '-s', '-t', '-e',
                                                    '--cols16', '--backend', 'semantic', '-i', image))
        public = json.loads((cache / 'colors.json').read_text())
        self.assertEqual(list(public['colors']), [f'color{i}' for i in range(16)])
        self.assertEqual(list(public['colors'].values()), semantic.get(image))
        css = (cache / 'colors-waybar.css').read_text()
        kitty = (cache / 'colors-kitty.conf').read_text()
        self.assertIn(f"@define-color color10 {public['colors']['color10']};", css)
        self.assertIn(f"color10      {public['colors']['color10']}", kitty)
        self.assertEqual(public['special']['foreground'], public['colors']['color15'])
        self.assertEqual(public['special']['background'], public['colors']['color0'])
        roles_path = self.root / 'semantic-roles.json'
        self.assertFalse(roles_path.exists())
        env['WAL_SEMANTIC_ROLES_FILE'] = str(roles_path)
        second_image = self.root / 'second.png'
        Image.new('RGB', (32, 32), '#934853').save(second_image)
        run('-m', 'pywal', '-n', '-s', '-t', '-e', '--cols16', '--backend', 'semantic', '-i', second_image)
        public = json.loads((cache / 'colors.json').read_text())
        sidecar = json.loads(roles_path.read_text())
        expected = json.loads(run(semantic.__file__, 'generate', second_image))['roles']
        self.assertEqual(sidecar, {'version': 1, 'roles': expected})
        self.assertEqual(sidecar['roles']['accent'], public['colors']['color10'])
