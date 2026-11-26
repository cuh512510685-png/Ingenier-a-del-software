"""Pruebas del propio flujo agéntico (agentes, reflexión y extremo a extremo)."""

import tempfile
import unittest
from pathlib import Path

from flujo_agentico import (
    AgenteGenerador, AgentePlanificador, AgenteRevisor, Orquestador,
    REQUERIMIENTOS_DEMO, a_camel, a_identificador,
)


class PruebasUtilidades(unittest.TestCase):
    """Funciones de texto auxiliares."""

    def test_a_identificador_quita_acentos(self):
        self.assertEqual(a_identificador("Camión Ñandú!"), "camion_nandu")

    def test_a_camel(self):
        self.assertEqual(a_camel("cliente vip"), "ClienteVip")


class PruebasPlanificador(unittest.TestCase):
    """El planificador debe elegir el patrón correcto."""

    def setUp(self):
        self.planificador = AgentePlanificador()

    def test_elige_patrones_de_las_demos(self):
        esperados = ["strategy", "observer", "factory"]
        obtenidos = [self.planificador.planificar(r).patron for r in REQUERIMIENTOS_DEMO]
        self.assertEqual(obtenidos, esperados)

    def test_extrae_variantes(self):
        plan = self.planificador.planificar("Calcular tarifa. variantes: a=2, b=0.5")
        self.assertEqual(plan.variantes, [("a", 2.0), ("b", 0.5)])

    def test_usa_variantes_por_defecto(self):
        plan = self.planificador.planificar("Notificar a los suscriptores")
        self.assertEqual(len(plan.variantes), 3)

    def test_requerimiento_ininteligible_falla(self):
        with self.assertRaises(ValueError):
            self.planificador.planificar("hola mundo")


class PruebasRevisor(unittest.TestCase):
    """El revisor debe detectar código de baja calidad."""

    def test_detecta_falta_de_docstrings_y_comentarios(self):
        informe = AgenteRevisor().revisar("def calcular(x):\n    return x\n", "strategy")
        self.assertFalse(informe.aprobado)
        self.assertTrue(any("docstring" in o for o in informe.observaciones))
        self.assertTrue(any("comentarios" in o for o in informe.observaciones))

    def test_detecta_nombres_en_ingles(self):
        codigo = '"""m"""\n# c\n# c\n# c\ndef f():\n    """d"""\n    result = 1\n    return result\n'
        informe = AgenteRevisor().revisar(codigo, "factory")
        self.assertTrue(any("inglés" in o for o in informe.observaciones))

    def test_detecta_error_de_sintaxis(self):
        self.assertFalse(AgenteRevisor().revisar("def (:", "strategy").aprobado)


class GeneradorDefectuoso(AgenteGenerador):
    """Falla en el primer intento y se corrige al recibir retroalimentación."""

    def generar(self, plan, retroalimentacion):
        archivos = super().generar(plan, retroalimentacion)
        if not retroalimentacion:
            archivos.codigo += "\nraise RuntimeError('fallo inyectado')\n"
        return archivos


class GeneradorSiempreDefectuoso(AgenteGenerador):
    """Nunca se corrige: sirve para comprobar que el flujo se detiene."""

    def generar(self, plan, retroalimentacion):
        archivos = super().generar(plan, retroalimentacion)
        archivos.codigo += "\nraise RuntimeError('fallo permanente')\n"
        return archivos


class PruebasOrquestador(unittest.TestCase):
    """Flujo completo con ejecución real de lo generado."""

    def test_extremo_a_extremo_para_los_tres_patrones(self):
        for requerimiento in REQUERIMIENTOS_DEMO:
            with self.subTest(requerimiento=requerimiento[:40]):
                with tempfile.TemporaryDirectory() as carpeta:
                    resultado = Orquestador(carpeta).construir_caso(requerimiento)
                    self.assertTrue(resultado.aprobado, resultado.bitacora)
                    self.assertEqual(resultado.intentos, 1)
                    self.assertTrue(resultado.ruta_codigo.exists())
                    self.assertTrue(resultado.ruta_pruebas.exists())

    def test_reflexion_corrige_en_segundo_intento(self):
        with tempfile.TemporaryDirectory() as carpeta:
            orquestador = Orquestador(carpeta, generador=GeneradorDefectuoso())
            resultado = orquestador.construir_caso(REQUERIMIENTOS_DEMO[0])
            self.assertTrue(resultado.aprobado)
            self.assertEqual(resultado.intentos, 2)

    def test_se_rinde_tras_agotar_intentos(self):
        with tempfile.TemporaryDirectory() as carpeta:
            orquestador = Orquestador(carpeta, generador=GeneradorSiempreDefectuoso(), max_intentos=2)
            resultado = orquestador.construir_caso(REQUERIMIENTOS_DEMO[1])
            self.assertFalse(resultado.aprobado)
            self.assertEqual(resultado.intentos, 2)

    def test_resultado_de_estrategia_es_correcto(self):
        # Se importa el módulo generado y se comprueba el valor numérico real
        import importlib.util
        with tempfile.TemporaryDirectory() as carpeta:
            resultado = Orquestador(carpeta).construir_caso(REQUERIMIENTOS_DEMO[0])
            especificacion = importlib.util.spec_from_file_location("generado", resultado.ruta_codigo)
            modulo = importlib.util.module_from_spec(especificacion)
            especificacion.loader.exec_module(modulo)
            self.assertEqual(modulo.demo(), {"regular": 100.0, "frecuente": 90.0, "vip": 75.0})


if __name__ == "__main__":
    unittest.main()
