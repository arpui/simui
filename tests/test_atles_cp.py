import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from simui import atles_cp as cp


class TestAtles(unittest.TestCase):
    def test_lab(self):
        with TemporaryDirectory() as tmp, patch.object(cp.design, 'neudet_root', return_value=tmp):
            root = Path(tmp)/'disseny/experiments/esp3f/cp0'
            root.mkdir(parents=True)
            self.assertEqual(cp.pagina('atles')[0],404)
            (root/'atles.html').write_text('visor')
            code, data, mime, headers = cp.pagina('atles')
            self.assertEqual((code,data,mime),(200,b'visor','text/html; charset=utf-8'))
            self.assertIn('sandbox allow-scripts',headers['Content-Security-Policy'])
            (root/'ATLES.md').symlink_to(root/'atles.html')
            for k in ('informe','../atles','atles.html',''):
                self.assertEqual(cp.pagina(k)[0],404)

    def test_pagines_del_lab(self):
        import re
        page = (Path(cp.__file__).parent/'static/index.html').read_text()
        menu = page.split('id="e-atles-page">')[1].split('</select>')[0]
        self.assertEqual(set(re.findall(r'value="([^"]+)"',menu)),set(cp.PAGES))
        self.assertIn('sandbox="allow-scripts"',page.split('id="e-atles"')[1].split('>')[0])
        with TemporaryDirectory() as tmp, patch.object(cp.design, 'neudet_root', return_value=tmp):
            root = Path(tmp)/'disseny/experiments/esp3f/cp0'
            root.mkdir(parents=True)
            for key, file in cp.PAGES.items():
                (root/file).write_text(file)
                status,body,mime,_ = cp.pagina(key)
                self.assertEqual((status,body),(200,file.encode()))
                self.assertEqual(mime.startswith('text/html'),file.endswith('.html'))
