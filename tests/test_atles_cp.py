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

    def test_descarregues_q(self):
        with TemporaryDirectory() as tmp, patch.object(cp.design, 'neudet_root', return_value=tmp):
            root = Path(tmp)/'disseny/experiments/esp3f/cp0'
            root.mkdir(parents=True)
            for key, filename in cp.DOWNLOADS.items():
                self.assertEqual(cp.pagina(key)[0], 404)
                file = root/filename
                file.write_bytes(b'original')
                status, body, mime, headers = cp.pagina(key)
                self.assertEqual((status, body), (200, b'original'))
                self.assertEqual(mime.startswith('application/pdf'), key == 'pdf-q')
                self.assertEqual(headers['Content-Disposition'], f'attachment; filename="{filename}"')
                file.unlink()
                file.symlink_to(root/'other')
                (root/'other').write_bytes(b'other')
                self.assertEqual(cp.pagina(key)[0], 404)

    def test_arxiu_q(self):
        import re
        static = Path(cp.__file__).parent/'static'
        self.assertIn('href="/lab/q"', (static/'index.html').read_text())
        page = (static/'q.html').read_text()
        self.assertIn('sandbox="allow-scripts"', page)
        self.assertIn('depèn de S', page)
        self.assertIn('lectors lineals', page)
        groups = page.split('const groups = {')[1].split('};')[0]
        routes = set(re.findall(r"'([a-z0-9]+(?:-[a-z0-9]+)+)'", groups))
        routes.update(re.findall(r'href="#([^"]+)"', page))
        self.assertTrue({'dossier-q-cp', 'finestres-lliures-cp', 'informe-finestres-lliures',
                         'gas-familia-cp', 'informe-gas-familia', 'protocol-gas-familia',
                         'cerca-gas-cp', 'demandes-gas-cp',
                         'informe-gas-lliure', 'informe-gas-robust',
                         'perfil-cp', 'canvi-cp', 'replica-b1-cp'} <= routes)
        self.assertFalse(routes - cp.PAGES.keys())
        self.assertEqual(set(re.findall(r'href="/lab/cp0/([^"]+)"', page)), cp.DOWNLOADS.keys())
