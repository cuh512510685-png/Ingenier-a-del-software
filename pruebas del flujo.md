"""Pruebas del flujo agéntico sencillo."""

import tempfile
import unittest
from pathlib import Path

from flujo_agentico import construir_caso, planificar, probar


class PruebasFlujo(unittest.TestCase):

    def test_planificar_elige_el_patron(self):
        self.assertEqual(planificar("Calcular descuento"), "strategy")
        self.assertEqual(planificar("Notificar a suscriptores"), "observer")
        self.assertEqual(planificar("Crear un vehículo"), "factory")

    def test_planificar_falla_si_no_entiende(self):
        with self.assertRaises(ValueError):
            planificar("hola mundo")

    def test_flujo_completo_aprueba_los_tres_casos(self):
        for peticion in ["Calcular descuento", "Notificar evento", "Crear vehículo"]:
            with tempfile.TemporaryDirectory() as carpeta:
                _, _, aprobado, _ = construir_caso(peticion, carpeta)
                self.assertTrue(aprobado)

    def test_probar_detecta_codigo_roto(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "roto.py"
            ruta.write_text("assert 1 == 2", encoding="utf-8")
            aprobado, _ = probar(ruta)
            self.assertFalse(aprobado)


if __name__ == "__main__":
    unittest.main()
