"""Prueba 4: reproceso de bd_pollo cuando cambia el catálogo."""

import shutil
import tempfile
import unittest
from pathlib import Path

import _base
import pipeline


class TestDecisionReproceso(unittest.TestCase):

    def test_tabla_de_verdad(self):
        dp = pipeline.debe_procesar
        # archivo nuevo o cambiado: siempre
        self.assertTrue(dp("bd_pollo", False, False, False))
        self.assertTrue(dp("incubacion", False, False, False))
        # --force: siempre
        self.assertTrue(dp("bd_pollo", True, True, False))
        self.assertTrue(dp("incubacion", True, True, False))
        # sin cambios y catálogo sin cambios: se omite
        self.assertFalse(dp("bd_pollo", False, True, False))
        self.assertFalse(dp("incubacion", False, True, False))
        # sin cambios pero el catálogo se recargó: solo bd_pollo se reprocesa
        self.assertTrue(dp("bd_pollo", False, True, True))
        self.assertFalse(dp("incubacion", False, True, True))


class TestCambioDeCatalogo(unittest.TestCase):

    def test_cambio_en_csv_dispara_recarga_y_reproceso(self):
        conn = _base.nueva_bd()
        log = _base.logger_silencioso()
        with tempfile.TemporaryDirectory() as d:
            for a in _base.config.CATALOGO_ARCHIVOS:
                shutil.copy(_base.CAT_DIR / a, Path(d) / a)
            _, rec1, _ = pipeline.procesar_catalogo(conn, log, directorio=d)
            _, rec2, _ = pipeline.procesar_catalogo(conn, log, directorio=d)
            self.assertTrue(rec1)
            self.assertFalse(rec2)
            # bd_pollo ya procesado con el mismo hash -> se omite si el catálogo no cambió
            self.assertFalse(pipeline.debe_procesar("bd_pollo", False, True, rec2))
            # modificar un CSV (línea en blanco al final: cambia el hash, no los datos)
            with open(Path(d) / "cat_lote.csv", "a", encoding="utf-8", newline="") as f:
                f.write("\r\n")
            _, rec3, fila3 = pipeline.procesar_catalogo(conn, log, directorio=d)
            self.assertTrue(rec3)
            self.assertEqual(fila3[2], "OK")
            self.assertTrue(pipeline.debe_procesar("bd_pollo", False, True, rec3))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM lote_catalogo").fetchone()[0], 61)
        conn.close()


class TestPipelineExtremoAExtremo(unittest.TestCase):
    """pipeline.run completo con un extractor de bd_pollo sustituido por los
    datos sintéticos (no hay Excel de GAQ en el repositorio)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        cfg = _base.config
        self._orig = {k: getattr(cfg, k) for k in
                      ("RAW_DIR", "PROCESSED_DIR", "DB_PATH", "LOG_PATH", "CATALOGO_DIR")}
        cfg.RAW_DIR, cfg.PROCESSED_DIR = t / "raw", t / "processed"
        cfg.DB_PATH, cfg.LOG_PATH, cfg.CATALOGO_DIR = t / "gaq.db", t / "etl.log", t / "catalogo"
        cfg.RAW_DIR.mkdir()
        cfg.CATALOGO_DIR.mkdir()
        for a in cfg.CATALOGO_ARCHIVOS:
            shutil.copy(_base.CAT_DIR / a, cfg.CATALOGO_DIR / a)
        (cfg.RAW_DIR / "BD_POLLO_PRUEBA.xlsx").write_bytes(b"archivo ficticio")
        self._orig_ext = pipeline.EXTRACTOR_MAP["bd_pollo"]
        self._orig_logger = pipeline.setup_logger
        datos = _base.datos_sinteticos_bd_pollo()
        pipeline.EXTRACTOR_MAP["bd_pollo"] = lambda path: datos
        pipeline.setup_logger = lambda path: _base.logger_silencioso()

    def tearDown(self):
        for k, v in self._orig.items():
            setattr(_base.config, k, v)
        pipeline.EXTRACTOR_MAP["bd_pollo"] = self._orig_ext
        pipeline.setup_logger = self._orig_logger
        self.tmp.cleanup()

    @staticmethod
    def _estado(summary):
        return {s[0]: s[2] for s in summary}

    def test_run_reproceso_por_catalogo(self):
        s1, cob1 = pipeline.run()
        e1 = self._estado(s1)
        self.assertEqual((e1["catalogo"], e1["bd_pollo"]), ("OK", "OK"))
        c = {r["indicador"]: r for r in cob1}
        self.assertEqual(c["bsc_semanal con id_parvada"]["pct"], 100.0)
        self.assertEqual(c["casetas con al menos un lote en el puente"]["pct"], 100.0)

        s2, _ = pipeline.run()
        e2 = self._estado(s2)
        self.assertEqual((e2["catalogo"], e2["bd_pollo"]), ("sin cambios", "sin cambios"))

        with open(_base.config.CATALOGO_DIR / "cat_granja.csv", "a", encoding="utf-8", newline="") as f:
            f.write("\r\n")
        s3, cob3 = pipeline.run()
        e3 = self._estado(s3)
        self.assertEqual((e3["catalogo"], e3["bd_pollo"]), ("OK", "OK"),
                         "bd_pollo debe reprocesarse aunque su archivo no cambió")
        c3 = {r["indicador"]: r for r in cob3}
        self.assertEqual(c3["bsc_semanal con id_parvada"]["valor"], 24606)


if __name__ == "__main__":
    unittest.main()
