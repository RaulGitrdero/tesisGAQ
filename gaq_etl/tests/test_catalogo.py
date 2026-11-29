"""Prueba 2: carga del catálogo en una base SQLite temporal."""

import unittest

import _base
import catalogo_loader
import pipeline


def _snapshot(conn):
    tablas = ["granja", "parvada_ciclo", "lote_catalogo", "puente_caseta_lote", "parvada"]
    return {t: conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in tablas}


class TestCargaCatalogo(unittest.TestCase):

    def setUp(self):
        self.conn = _base.nueva_bd()
        self.log = _base.logger_silencioso()
        self.cat = catalogo_loader.leer_catalogo(_base.CAT_DIR)

    def tearDown(self):
        self.conn.close()

    def test_lectura_tipada(self):
        self.assertIsNotNone(self.cat)
        g = self.cat.granjas[0]
        self.assertIsInstance(g["id_granja"], int)
        self.assertIn(g["en_orden_granjas"], (0, 1))
        lote3 = [l for l in self.cat.lotes if l["lote_codigo"] == "3"]
        self.assertEqual(len(lote3), 1, "lote_codigo debe quedar como texto")
        self.assertEqual(len(self.cat.casetas), 465)
        self.assertEqual(len(self.cat.puente), 1027)

    def test_conteos_y_fk(self):
        catalogo_loader.cargar_catalogo(self.conn, self.cat, self.log)
        q = lambda s: self.conn.execute(s).fetchone()[0]
        self.assertEqual(q("SELECT COUNT(*) FROM granja"), 31)
        self.assertEqual(q("SELECT COUNT(*) FROM parvada_ciclo"), 81)
        self.assertEqual(q("SELECT COUNT(*) FROM lote_catalogo"), 61)
        self.assertEqual(q("SELECT COUNT(*) FROM granja WHERE granja_clave IS NULL"), 0)
        # sin parvada (bd_pollo) aún, el puente queda vacío
        self.assertEqual(q("SELECT COUNT(*) FROM puente_caseta_lote"), 0)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(q("PRAGMA foreign_keys"), 1)
        self.assertEqual(q("SELECT nombre FROM granja WHERE granja_clave='TEHUANTEPEC'"), "Tehuantepec")
        self.assertEqual(q("SELECT id_granja FROM parvada_ciclo WHERE parvada_codigo='TEHUANTEPEC-C1-26'"),
                         q("SELECT id_granja FROM granja WHERE granja_clave='TEHUANTEPEC'"))

    def test_idempotente(self):
        catalogo_loader.cargar_catalogo(self.conn, self.cat, self.log)
        s1 = _snapshot(self.conn)
        catalogo_loader.cargar_catalogo(self.conn, self.cat, self.log)
        s2 = _snapshot(self.conn)
        self.assertEqual(s1, s2)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_segunda_corrida_se_omite_por_hash(self):
        cat1, recargado1, fila1 = pipeline.procesar_catalogo(self.conn, self.log, directorio=_base.CAT_DIR)
        self.assertTrue(recargado1)
        self.assertEqual(fila1[2], "OK")
        cat2, recargado2, fila2 = pipeline.procesar_catalogo(self.conn, self.log, directorio=_base.CAT_DIR)
        self.assertFalse(recargado2)
        self.assertEqual(fila2[2], "sin cambios")
        self.assertIsNotNone(cat2, "el catálogo se sigue leyendo en memoria para bd_pollo")
        self.assertEqual(cat1.file_hash, cat2.file_hash)
        n_log = self.conn.execute(
            "SELECT COUNT(*) FROM etl_run_log WHERE source_file='catalogo_maestro' AND status='OK'"
        ).fetchone()[0]
        self.assertEqual(n_log, 1)
        # con --force se vuelve a cargar
        _, recargado3, _ = pipeline.procesar_catalogo(self.conn, self.log, force=True,
                                                      directorio=_base.CAT_DIR)
        self.assertTrue(recargado3)

    def test_sin_catalogo_no_rompe(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            cat, recargado, fila = pipeline.procesar_catalogo(self.conn, self.log, directorio=d)
        self.assertIsNone(cat)
        self.assertFalse(recargado)
        self.assertEqual(fila[2], "sin archivo")


if __name__ == "__main__":
    unittest.main()
