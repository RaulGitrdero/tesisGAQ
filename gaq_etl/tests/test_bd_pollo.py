"""Prueba 3: carga de bd_pollo con datos sintéticos construidos desde los CSV."""

import re
import unittest

import _base
import catalogo_loader
import loaders


class TestBdPolloConCatalogo(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.data = _base.datos_sinteticos_bd_pollo()
        cls.puente_csv = _base.leer("puente_caseta_lote.csv")

    def setUp(self):
        self.conn = _base.nueva_bd()
        self.log = _base.logger_silencioso()
        self.cat = catalogo_loader.leer_catalogo(_base.CAT_DIR)
        catalogo_loader.cargar_catalogo(self.conn, self.cat, self.log)

    def tearDown(self):
        self.conn.close()

    def q(self, sql, *a):
        return self.conn.execute(sql, a).fetchone()[0]

    def _verificar(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM bsc_semanal"), 24606)
        self.assertEqual(self.q("SELECT COUNT(id_parvada) FROM bsc_semanal"), 24606)
        self.assertEqual(self.q("SELECT COUNT(*) FROM parvada"), 465)
        self.assertEqual(self.q("SELECT COUNT(DISTINCT caseta_codigo) FROM parvada"), 465)
        self.assertEqual(self.q("SELECT COUNT(*) FROM parvada WHERE id_parvada_ciclo IS NULL"), 0)
        self.assertEqual(self.q("SELECT COUNT(*) FROM parvada WHERE id_granja IS NULL"), 0)
        self.assertEqual(self.q("SELECT COUNT(*) FROM granja"), 31)
        nombres = [r[0] for r in self.conn.execute("SELECT nombre FROM granja")]
        crudos = [n for n in nombres if re.search(r"-\s*\d+\s*/\s*\d{2}$", n)]
        self.assertEqual(crudos, [])
        self.assertEqual(self.q("SELECT COUNT(*) FROM puente_caseta_lote"), 1027)
        self.assertEqual(self.q("SELECT COUNT(id_parvada) FROM mortalidad_diaria_caseta"), 465)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_carga_completa(self):
        loaders.load_bd_pollo(self.conn, self.data, self.log, catalogo=self.cat)
        self._verificar()
        # cada registro de BD apunta a la caseta correcta (mismo caseta_codigo del CSV)
        esperado = [r["caseta_codigo"] for r in _base.leer("bd_con_llaves.csv")]
        obtenido = [r[0] for r in self.conn.execute(
            "SELECT p.caseta_codigo FROM bsc_semanal b JOIN parvada p ON p.id_parvada=b.id_parvada "
            "ORDER BY b.id_bsc")]
        self.assertEqual(obtenido, esperado)
        # id_granja de la caseta == id_granja de su parvada_ciclo
        self.assertEqual(self.q(
            "SELECT COUNT(*) FROM parvada p JOIN parvada_ciclo pc ON pc.id_parvada_ciclo=p.id_parvada_ciclo "
            "WHERE pc.id_granja <> p.id_granja"), 0)
        # la vista de trazabilidad devuelve una fila por (caseta, lote)
        self.assertEqual(self.q("SELECT COUNT(*) FROM v_trazabilidad"), 1027)

    def test_recarga_respeta_fk(self):
        # segunda carga: bsc_semanal ya tiene id_parvada no nulos -> no debe fallar el DELETE
        loaders.load_bd_pollo(self.conn, self.data, self.log, catalogo=self.cat)
        loaders.load_bd_pollo(self.conn, self.data, self.log, catalogo=self.cat)
        self._verificar()
        # y recargar el catálogo con bd_pollo ya cargado mantiene el puente
        catalogo_loader.cargar_catalogo(self.conn, self.cat, self.log)
        self._verificar()

    def test_cobertura(self):
        loaders.load_bd_pollo(self.conn, self.data, self.log, catalogo=self.cat)
        res = {r["indicador"]: r for r in loaders.cobertura_llaves(self.conn, guardar=True)}
        self.assertEqual(res["bsc_semanal con id_parvada"]["pct"], 100.0)
        self.assertEqual(res["casetas (parvada) con match de catálogo"]["valor"], 465)
        self.assertEqual(res["casetas (parvada) sin match de catálogo"]["valor"], 0)
        lote = res["casetas con al menos un lote en el puente"]
        self.assertEqual((lote["valor"], lote["total"], lote["pct"]), (465, 465, 100.0))
        self.assertIn("cumple", lote["detalle"])
        con_origen = {r["caseta_codigo"] for r in self.puente_csv if r["origen_huevo"].strip()}
        lo = res["casetas enlazadas a lote y origen de huevo"]
        self.assertEqual(lo["valor"], len(con_origen))
        self.assertEqual(lo["pct"], round(100 * len(con_origen) / 465, 2))
        conocidos = {r["caseta_codigo"] for r in self.puente_csv if r["lote_conocido"] == "True"}
        self.assertEqual(res["casetas con al menos un lote conocido en recepción"]["valor"], len(conocidos))
        solo = [k for k in res if k.startswith("lotes del catálogo")][0]
        self.assertEqual(res[solo]["valor"], 30)
        self.assertEqual(self.q("SELECT COUNT(*) FROM etl_cobertura_llaves"), len(res))
        self.assertTrue(all(isinstance(l, str) for l in loaders.formatear_cobertura(list(res.values()))))

    def test_caseta_sin_match_se_conserva(self):
        data = dict(self.data)
        data["parvada"] = list(self.data["parvada"]) + [
            ("Granja Fantasma- 1 / 26", "Kz 1", "2026-01-01", "99", "Macho", "Ross", 40, 1000, "GAQ"),
            ("Tehuantepec- 9 / 26", "Kz 1", "2026-01-01", "99", "Macho", "Ross", 40, 1000, "GAQ"),
            ("texto sin formato", "Kz 1", "2026-01-01", "99", "Macho", "Ross", 40, 1000, "GAQ"),
        ]
        data["bsc_semanal"] = list(self.data["bsc_semanal"]) + [
            ("2026-01-02", "Granja Fantasma- 1 / 26", "Kz 1") + (None,) * 13]
        loaders.load_bd_pollo(self.conn, data, self.log, catalogo=self.cat)
        self.assertEqual(self.q("SELECT COUNT(*) FROM parvada"), 468)
        self.assertEqual(self.q("SELECT COUNT(*) FROM parvada WHERE id_parvada_ciclo IS NULL"), 3)
        # Tehuantepec existe en el catálogo de granjas: se enlaza la granja, no la parvada_ciclo
        self.assertEqual(self.q("SELECT g.granja_clave FROM parvada p JOIN granja g USING(id_granja) "
                                "WHERE p.caseta_codigo='TEHUANTEPEC-C9-26-K1'"), "TEHUANTEPEC")
        self.assertIsNone(self.q("SELECT id_granja FROM parvada WHERE caseta_codigo='GRANJA_FANTASMA-C1-26-K1'"))
        self.assertEqual(self.q("SELECT COUNT(*) FROM granja"), 31, "con catálogo no se crean granjas")
        # el registro de BD de la caseta fantasma se enlaza a su fila de parvada (sin catálogo)
        self.assertEqual(self.q("SELECT COUNT(id_parvada) FROM bsc_semanal"), 24607)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_consumo_diario_resuelve_por_clave(self):
        data = {"consumo_diario": [
            ("Tehuantepec", "2026-04-01", 1.0),
            ("Tehuantepec- 1 / 26", "2026-04-01", 2.0),
            ("Los Mochis", "2026-04-01", 3.0),
            ("Granja Nueva", "2026-04-01", 4.0),
            ("Granja Nueva", "2026-04-02", 5.0),
        ]}
        loaders.load_bd_pollo(self.conn, data, self.log, catalogo=self.cat)
        ids = [r[0] for r in self.conn.execute("SELECT id_granja FROM consumo_diario ORDER BY id")]
        teh = self.q("SELECT id_granja FROM granja WHERE granja_clave='TEHUANTEPEC'")
        moc = self.q("SELECT id_granja FROM granja WHERE granja_clave='MOCHIS'")
        nueva = self.q("SELECT id_granja FROM granja WHERE granja_clave='GRANJA_NUEVA'")
        self.assertEqual(ids, [teh, teh, moc, nueva, nueva])
        self.assertEqual(self.q("SELECT COUNT(*) FROM granja"), 32)


class TestBdPolloSinCatalogo(unittest.TestCase):

    def test_sin_catalogo_crea_granjas_normalizadas(self):
        conn = _base.nueva_bd()
        log = _base.logger_silencioso()
        data = _base.datos_sinteticos_bd_pollo()
        loaders.load_bd_pollo(conn, data, log, catalogo=None)
        q = lambda s: conn.execute(s).fetchone()[0]
        self.assertEqual(q("SELECT COUNT(*) FROM parvada"), 465)
        self.assertEqual(q("SELECT COUNT(id_parvada) FROM bsc_semanal"), 24606)
        granjas_en_encasetado = {r["id_granja"] for r in _base.leer("cat_parvada.csv")}
        self.assertEqual(q("SELECT COUNT(*) FROM granja"), len(granjas_en_encasetado))
        self.assertEqual(q("SELECT COUNT(*) FROM granja WHERE nombre LIKE '%/%'"), 0)
        self.assertEqual(q("SELECT COUNT(*) FROM parvada WHERE id_parvada_ciclo IS NOT NULL"), 0)
        # al llegar después el catálogo, las granjas se normalizan a los ids del catálogo
        cat = catalogo_loader.leer_catalogo(_base.CAT_DIR)
        catalogo_loader.cargar_catalogo(conn, cat, log)
        self.assertEqual(q("SELECT COUNT(*) FROM granja"), 31)
        self.assertEqual(q("SELECT COUNT(*) FROM parvada WHERE id_parvada_ciclo IS NULL"), 0)
        self.assertEqual(q("SELECT COUNT(*) FROM puente_caseta_lote"), 1027)
        self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        conn.close()


if __name__ == "__main__":
    unittest.main()
