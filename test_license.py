"""Pruebas del módulo legacy de licencia y prueba gratis (v2.1.0).

OBSOLETO como función del producto: desde la v2.2.0-open AutoClip AI
es código abierto (MIT), gratis y sin límite, y NADA de app.py ni de
worker.py importa license.py (ver test_open.py). Estas pruebas se
conservan solo para documentar y verificar el módulo histórico
aislado: license.py no limita nada en la app actual.

Sin dependencias externas: license.py solo usa la biblioteca estándar.
La clave privada del vendedor NO se usa aquí: cada prueba genera su
propio par RSA de 512 bits (rápido) y lo instala como clave pública
temporal; la clave real del vendedor se restaura al terminar.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import license as lic

TEST_EMAIL = "comprador@ejemplo.com"


class LicenseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keypair = lic.generate_keypair(512)

    def setUp(self):
        self._orig_n = lic.PUBLIC_KEY_N
        self._orig_e = lic.PUBLIC_KEY_E
        lic.PUBLIC_KEY_N = self.keypair["n"]
        lic.PUBLIC_KEY_E = self.keypair["e"]
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "app"
        self.root.mkdir()
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        self._orig_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)

    def tearDown(self):
        lic.PUBLIC_KEY_N = self._orig_n
        lic.PUBLIC_KEY_E = self._orig_e
        if self._orig_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._orig_home
        self.tmp.cleanup()

    def _key_for(self, email=TEST_EMAIL, machine=None):
        import datetime
        machine = machine if machine is not None else lic.machine_hash()
        return lic.build_key(self.keypair, email, machine,
                             datetime.date.today().isoformat())

    def test_rsa_roundtrip_y_firma_alterada_falla(self):
        payload = b"hola"
        sig = lic.rsa_sign(self.keypair["n"], self.keypair["d"], payload)
        self.assertTrue(lic.rsa_verify(self.keypair["n"], self.keypair["e"], payload, sig))
        self.assertFalse(lic.rsa_verify(self.keypair["n"], self.keypair["e"], b"adios", sig))
        tampered = bytearray(sig)
        tampered[-1] ^= 1
        self.assertFalse(lic.rsa_verify(self.keypair["n"], self.keypair["e"], payload, bytes(tampered)))

    def test_clave_valida_y_atada_a_la_maquina(self):
        key = self._key_for()
        ok, info = lic.verify_key(key)
        self.assertTrue(ok)
        self.assertEqual(info["email"], TEST_EMAIL)
        ok, reason = lic.verify_key(key, "otra-maquina-distinta")
        self.assertFalse(ok)
        self.assertIn("otro equipo", reason)

    def test_clave_con_email_distinto_no_activa(self):
        key = self._key_for(email="otro@ejemplo.com")
        ok, msg = lic.activate(self.root, TEST_EMAIL, key)
        self.assertFalse(ok)
        self.assertIn("otro email", msg)

    def test_activar_y_estado_con_licencia(self):
        key = self._key_for()
        ok, msg = lic.activate(self.root, TEST_EMAIL, key)
        self.assertTrue(ok, msg)
        self.assertTrue((self.root / "license.json").exists())
        self.assertTrue(lic.can_export(self.root))
        status = lic.status(self.root)
        self.assertEqual(status["state"], "licensed")
        self.assertEqual(status["email"], TEST_EMAIL)
        self.assertIsNone(lic.trial_remaining(self.root))
        # Con licencia, registrar exportaciones no toca el contador.
        self.assertIsNone(lic.record_export(self.root))
        self.assertFalse((self.root / "trial.json").exists())

    def test_prueba_tres_clips_y_el_cuarto_bloquea(self):
        self.assertEqual(lic.trial_remaining(self.root), 3)
        self.assertTrue(lic.can_export(self.root))
        self.assertEqual(lic.record_export(self.root), 1)
        self.assertEqual(lic.record_export(self.root), 2)
        self.assertEqual(lic.record_export(self.root), 3)
        self.assertEqual(lic.trial_remaining(self.root), 0)
        self.assertFalse(lic.can_export(self.root))
        self.assertEqual(lic.status(self.root)["state"], "trial_ended")
        self.assertEqual(lic.record_export(self.root), 3)  # no crece más
        self.assertIn("Prueba terminada", lic.status(self.root)["message"])

    def test_contador_sobrevive_a_borrar_una_copia(self):
        lic.record_export(self.root)
        lic.record_export(self.root)
        # Borrar la copia de la app: la copia personal conserva el conteo.
        (self.root / "trial.json").unlink()
        self.assertEqual(lic.read_trial(self.root)["count"], 2)
        # Borrar la copia personal: la copia de la app lo conserva.
        lic.record_export(self.root)
        (self.home / ".autoclip-ai" / "trial.json").unlink()
        self.assertEqual(lic.read_trial(self.root)["count"], 3)
        # Borrar LAS DOS: el contador vuelve a cero. Límite documentado:
        # esto solo frena el borrado casual, no a quien busca las dos.
        (self.root / "trial.json").unlink(missing_ok=True)
        (self.home / ".autoclip-ai" / "trial.json").unlink(missing_ok=True)
        self.assertEqual(lic.read_trial(self.root)["count"], 0)

    def test_contador_alterado_a_mano_se_detecta(self):
        lic.record_export(self.root)
        lic.record_export(self.root)
        # Cambiar el número en una copia sin arreglar el hash: se ignora.
        for path in lic.trial_paths(self.root):
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            data["count"] = 0
            Path(path).write_text(json.dumps(data), encoding="utf-8")
        # Una copia alterada y la otra también: ninguna válida -> agotado.
        self.assertTrue(lic.read_trial(self.root)["tampered"])
        self.assertEqual(lic.read_trial(self.root)["count"], lic.TRIAL_LIMIT)
        self.assertFalse(lic.can_export(self.root))

    def test_una_copia_alterada_usa_la_otra(self):
        lic.record_export(self.root)
        data = json.loads((self.root / "trial.json").read_text(encoding="utf-8"))
        data["count"] = 0
        (self.root / "trial.json").write_text(json.dumps(data), encoding="utf-8")
        state = lic.read_trial(self.root)
        self.assertFalse(state["tampered"])
        self.assertEqual(state["count"], 1)

    def test_licencia_gana_a_la_prueba_agotada(self):
        lic.record_export(self.root)
        lic.record_export(self.root)
        lic.record_export(self.root)
        self.assertFalse(lic.can_export(self.root))
        ok, _ = lic.activate(self.root, TEST_EMAIL, self._key_for())
        self.assertTrue(ok)
        self.assertTrue(lic.can_export(self.root))

    def test_machine_hash_no_expone_datos_en_claro(self):
        import platform
        h = lic.machine_hash()
        self.assertEqual(len(h), 64)
        self.assertTrue(all(c in "0123456789abcdef" for c in h))
        node = platform.node()
        if node:
            self.assertNotIn(node, h)


if __name__ == "__main__":
    unittest.main()
