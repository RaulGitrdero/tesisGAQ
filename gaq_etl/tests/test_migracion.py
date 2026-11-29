"""Prueba 5: una gaq.db "vieja" (schema original, granjas con nombre crudo)
migra sin error y queda normalizada al cargar el catálogo."""

import os
import sqlite3
import tempfile
import unittest

import _base
import catalogo_loader
import config
import loaders


class TestMigracionBdVieja(unittest.TestCase):

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = sqlite3.connect(self.path)
        with open(_base.FIXTURES / "schema_original.sql", encoding="utf-8") as f:
            conn.executescript(f.read())
        # Lo que dejaba el loader anterior: get_or_create con el texto crudo.
        conn.executemany("INSERT INTO granja (id_granja, nombre) VALUES (?,?)", [
            (1, "Tehuantepec- 1 / 26"),
            (2, "Mochis- 2 / 26"),
            (3, "Granja Rara"),        # sin match, referenciada, id choca con catálogo
            (40, "Otra Rara"),         # sin match, referenciada, id libre
            (41, "Sin Uso"),           # sin match, sin referencias
        ])
        conn.executemany(
            "INSERT INTO parvada (id_granja, caseta, fecha_inicio, aves_iniciales) VALUES (?,?,?,?)",
            [(1, "Kz 1", "2026-03-01", 100), (2, "Kz 2", "2026-03-01", 100), (3, "Kz 1", "2026-03-01", 100)])
        conn.executemany("INSERT INTO bsc_semanal (id_parvada, fecha) VALUES (?,?)",
                         [(None, "2026-03-02"), (1, "2026-03-02")])
        conn.executemany("INSERT INTO consumo_diario (id_granja, fecha, consumo_acumulado) VALUES (?,?,?)",
                         [(1, "2026-03-02", 1.0), (3, "2026-03-02", 2.0), (40, "2026-03-02", 3.0)])
        conn.commit()
        conn.close()
        self.log = _base.logger_silencioso()

    def tearDown(self):
        os.remove(self.path)

    def test_migracion_y_normalizacion(self):
        conn = sqlite3.connect(self.path)
        agregadas = loaders.create_schema(conn, config.SCHEMA_PATH)
        self.assertIn("granja.granja_clave", agregadas)
        self.assertIn("parvada.caseta_codigo", agregadas)
        self.assertIn("parvada.id_parvada_ciclo", agregadas)
        # idempotente: una segunda ejecución no agrega nada ni falla
        self.assertEqual(loaders.create_schema(conn, config.SCHEMA_PATH), [])
        for t in ("parvada_ciclo", "lote_catalogo", "puente_caseta_lote", "etl_cobertura_llaves"):
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone())
        idx = {r[1] for r in conn.execute("PRAGMA index_list(parvada)")}
        self.assertIn("ux_parvada_caseta_codigo", idx)

        cat = catalogo_loader.leer_catalogo(_base.CAT_DIR)
        catalogo_loader.cargar_catalogo(conn, cat, self.log)
        q = lambda s, *a: conn.execute(s, a).fetchone()[0]
        self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

        teh = q("SELECT id_granja FROM granja WHERE granja_clave='TEHUANTEPEC'")
        moc = q("SELECT id_granja FROM granja WHERE granja_clave='MOCHIS'")
        # 31 del catálogo + "Granja Rara" (reubicada) + "Otra Rara" (conservada); "Sin Uso" eliminada
        self.assertEqual(q("SELECT COUNT(*) FROM granja"), 33)
        self.assertEqual(q("SELECT COUNT(*) FROM granja WHERE nombre LIKE '%/%'"), 0)
        self.assertIsNone(conn.execute("SELECT 1 FROM granja WHERE nombre='Sin Uso'").fetchone())
        rara = q("SELECT id_granja FROM granja WHERE nombre='Granja Rara'")
        self.assertGreater(rara, 41)
        self.assertEqual(q("SELECT id_granja FROM granja WHERE nombre='Otra Rara'"), 40)

        # las referencias se reasignaron
        consumo = [r[0] for r in conn.execute("SELECT id_granja FROM consumo_diario ORDER BY id")]
        self.assertEqual(consumo, [teh, rara, 40])
        p1 = conn.execute("SELECT id_granja, caseta_codigo, id_parvada_ciclo FROM parvada WHERE id_parvada=1").fetchone()
        self.assertEqual(p1[0], teh)
        self.assertEqual(p1[1], "TEHUANTEPEC-C1-26-K1")
        self.assertEqual(p1[2], cat.casetas["TEHUANTEPEC-C1-26-K1"]["id_parvada"])
        p2 = conn.execute("SELECT id_granja, caseta_codigo FROM parvada WHERE id_parvada=2").fetchone()
        self.assertEqual(p2, (moc, "MOCHIS-C2-26-K2"))
        self.assertEqual(q("SELECT id_granja FROM parvada WHERE id_parvada=3"), rara)

        # una carga de bd_pollo sobre la base migrada funciona normal
        loaders.load_bd_pollo(conn, _base.datos_sinteticos_bd_pollo(), self.log, catalogo=cat)
        self.assertEqual(q("SELECT COUNT(id_parvada) FROM bsc_semanal"), 24606)
        self.assertEqual(q("SELECT COUNT(*) FROM puente_caseta_lote"), 1027)
        self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        conn.close()


if __name__ == "__main__":
    unittest.main()
