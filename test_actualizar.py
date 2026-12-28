import hashlib
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import actualizar
from version import PAQUETE

DATOS = b"paquete"
DEB = {"id": 1, "name": f"{PAQUETE}_99.0.0_all.deb", "browser_download_url": "https://example.com/x.deb",
       "digest": "sha256:" + hashlib.sha256(DATOS).hexdigest()}


class Actualizar(unittest.TestCase):
    def test_elige_el_paquete(self):
        release = {"tag_name": "v99.0.0", "assets": [{"name": "app.exe", "digest": DEB["digest"]}, DEB]}
        self.assertIs(actualizar.paquete_nuevo(release), DEB)
        self.assertIsNone(actualizar.paquete_nuevo({**release, "tag_name": "v0.0.1"}))
        self.assertIsNone(actualizar.paquete_nuevo({**release, "assets": [{**DEB, "digest": None}]}))
        self.assertIsNone(actualizar.paquete_nuevo(None))

    def test_no_instala_una_descarga_cambiada(self):
        with mock.patch("urllib.request.urlopen") as abrir, mock.patch("subprocess.run") as run:
            abrir.return_value.__enter__.return_value.read.return_value = b"otra cosa"
            with self.assertRaisesRegex(RuntimeError, "no coincide"):
                actualizar.instalar(DEB)
            run.assert_not_called()

    def test_instala_con_apt_y_limpia(self):
        for codigo, mensaje in ((0, None), (126, "contraseña"), (100, "No se pudo")):
            with mock.patch("urllib.request.urlopen") as abrir, mock.patch("subprocess.run") as run:
                abrir.return_value.__enter__.return_value.read.return_value = DATOS
                run.return_value = subprocess.CompletedProcess([], codigo, "", "E: fallo")
                if mensaje:
                    with self.assertRaisesRegex(RuntimeError, mensaje):
                        actualizar.instalar(DEB)
                else:
                    actualizar.instalar(DEB)
                orden = run.call_args.args[0]
                self.assertEqual(orden[:3], ["pkexec", "apt-get", "install"])
                self.assertFalse(Path(orden[-1]).parent.exists())


if __name__ == "__main__":
    unittest.main()
