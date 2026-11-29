"""Prueba 1: equivalencia de llaves de llaves.py contra los CSV del catálogo."""

import unittest

import _base
import llaves


class TestEquivalenciaLlaves(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.bd = _base.leer("bd_con_llaves.csv")
        cls.cp = {r["id_caseta_parvada"]: r for r in _base.leer("cat_caseta_parvada.csv")}
        cls.pv = {r["id_parvada"]: r for r in _base.leer("cat_parvada.csv")}

    def test_bd_con_llaves_100_por_ciento(self):
        self.assertEqual(len(self.bd), 24606)
        fallas = []
        for r in self.bd:
            cc = llaves.caseta_codigo(r["granja_raw"], r["kz_raw"])
            pc = llaves.parvada_codigo(r["granja_raw"])
            esperado_pc_cat = self.pv[r["id_parvada"]]["parvada_codigo"]
            cat_cp = self.cp[r["id_caseta_parvada"]]
            if (cc != r["caseta_codigo"] or cc != cat_cp["caseta_codigo"]
                    or pc != esperado_pc_cat or pc != cat_cp["parvada_codigo"]):
                fallas.append((r["granja_raw"], r["kz_raw"], cc, r["caseta_codigo"], pc, esperado_pc_cat))
        self.assertEqual(fallas[:10], [], f"{len(fallas)} filas no coinciden")

    def test_caseta_parvada_coherente(self):
        # caseta_codigo del catálogo = parvada_codigo + '-K' + número de la caseta
        for c in self.cp.values():
            n = llaves.norm_kz(c["caseta"]).split()[1]
            self.assertEqual(c["caseta_codigo"], f"{c['parvada_codigo']}-K{n}")

    def test_granja_clave_contra_cat_granja(self):
        for g in _base.leer("cat_granja.csv"):
            self.assertEqual(llaves.granja_clave(g["nombre"]), g["granja_clave"])

    def test_casos_puntuales(self):
        self.assertEqual(llaves.parse_granja_ciclo("Tehuantepec- 1 / 26"), ("Tehuantepec", 1, 2026))
        self.assertEqual(llaves.parvada_codigo("Tehuantepec- 1 / 26"), "TEHUANTEPEC-C1-26")
        self.assertEqual(llaves.caseta_codigo("Tehuantepec- 1 / 26", "Kz 1"), "TEHUANTEPEC-C1-26-K1")
        self.assertEqual(llaves.caseta_codigo("Mochis - 3 / 26", "Kz10"), "MOCHIS-C3-26-K10")
        self.assertEqual(llaves.caseta_codigo("  San  Agustín -4/26 ", "kz 03"), "SAN_AGUSTIN-C4-26-K3")
        self.assertEqual(llaves.caseta_codigo("San Agustin- 4 / 26", 3), "SAN_AGUSTIN-C4-26-K3")
        self.assertIsNone(llaves.caseta_codigo("Tehuantepec", "Kz 1"))
        self.assertIsNone(llaves.caseta_codigo("Tehuantepec- 1 / 26", "sin numero"))
        self.assertIsNone(llaves.caseta_codigo(None, None))
        self.assertIsNone(llaves.parvada_codigo("- 1 / 26"))
        self.assertEqual(llaves.parse_granja_ciclo("Granja X"), (None, None, None))

    def test_alias_los_mochis(self):
        self.assertEqual(llaves.granja_clave("Los Mochis"), "MOCHIS")
        self.assertEqual(llaves.granja_clave("Mochis"), "MOCHIS")
        self.assertEqual(llaves.granja_clave_flexible("Los Mochis- 2 / 26"), "MOCHIS")
        # parvada_codigo NO aplica el alias (igual que build_catalogo.add_keys)
        self.assertEqual(llaves.parvada_codigo("Los Mochis- 2 / 26"), "LOS_MOCHIS-C2-26")

    def test_norm_kz_y_sexo(self):
        self.assertEqual(llaves.norm_kz("Kz10"), "Kz 10")
        self.assertEqual(llaves.norm_kz(7.0), "Kz 7")
        self.assertIsNone(llaves.norm_kz(None))
        self.assertEqual(llaves.norm_sexo(" MACHO "), "Macho")
        self.assertEqual(llaves.norm_sexo("hembra"), "Hembra")
        self.assertEqual(llaves.norm_sexo("M / H"), "Mixto")
        self.assertEqual(llaves.norm_sexo("Mixto"), "Mixto")
        self.assertIsNone(llaves.norm_sexo("otro"))
        self.assertIsNone(llaves.norm_sexo(None))


if __name__ == "__main__":
    unittest.main()
