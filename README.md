#!/usr/bin/env python3
"""Flujo agéntico que construye casos de uso en Python aplicando patrones de diseño.

Patrones soportados:
    1. STRATEGY       -> algoritmos intercambiables (p. ej. descuentos por tipo de cliente).
    2. OBSERVER       -> notificar a varios suscriptores cuando ocurre un evento.
    3. FACTORY METHOD -> crear objetos según un tipo sin acoplar al cliente.

Agentes del flujo:
    - AgentePlanificador : interpreta el requerimiento y elige el patrón.
    - AgenteGenerador    : produce el código del caso de uso y sus pruebas.
    - AgenteRevisor      : revisa calidad (docstrings, comentarios, español, patrón).
    - AgenteProbador     : ejecuta el caso de uso y sus pruebas en un subproceso.
    - Orquestador        : coordina a los agentes y reintenta con retroalimentación
                           (patrón de "reflexión") hasta aprobar o agotar intentos.

Uso:
    python flujo_agentico.py                       # ejecuta 3 demostraciones
    python flujo_agentico.py "requerimiento" -o carpeta
"""

import argparse
import ast
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from string import Template


# ---------------------------------------------------------------------------
# Utilidades de texto
# ---------------------------------------------------------------------------

def quitar_acentos(texto: str) -> str:
    """Devuelve el texto sin tildes (á -> a, ñ -> n) para comparar y nombrar."""
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def a_identificador(texto: str) -> str:
    """Convierte un texto libre en un identificador válido en minúsculas con guiones bajos."""
    limpio = re.sub(r"[^a-z0-9]+", "_", quitar_acentos(texto).lower()).strip("_")
    return limpio or "caso"


def a_camel(texto: str) -> str:
    """Convierte un texto libre en CamelCase, útil para nombres de clases."""
    partes = a_identificador(texto).split("_")
    return "".join(p.capitalize() for p in partes if p)


def sanear_docstring(texto: str) -> str:
    """Elimina comillas triples y barras que romperían un docstring generado."""
    return texto.replace('"""', "'").replace("\\", "/").replace('"', "'")


# ---------------------------------------------------------------------------
# Estructuras de datos compartidas entre agentes
# ---------------------------------------------------------------------------

@dataclass
class Plan:
    """Resultado del Planificador: qué patrón aplicar y con qué variantes."""
    requerimiento: str
    patron: str                      # "strategy" | "observer" | "factory"
    titulo: str                      # Título legible del caso de uso
    modulo: str                      # Nombre del módulo Python a generar
    variantes: list = field(default_factory=list)  # Lista de tuplas (nombre, valor)


@dataclass
class ArchivosGenerados:
    """Código del caso de uso y código de sus pruebas unitarias."""
    codigo: str
    pruebas: str


@dataclass
class InformeRevision:
    """Resultado del Revisor: aprobado o lista de observaciones a corregir."""
    aprobado: bool
    observaciones: list = field(default_factory=list)


@dataclass
class InformePrueba:
    """Resultado del Probador: indica si todo se ejecutó sin errores."""
    aprobado: bool
    salida: str = ""


@dataclass
class ResultadoFlujo:
    """Resultado final del Orquestador."""
    plan: Plan
    aprobado: bool
    intentos: int
    ruta_codigo: Path
    ruta_pruebas: Path
    bitacora: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Agente 1: Planificador
# ---------------------------------------------------------------------------

class AgentePlanificador:
    """Analiza el requerimiento en lenguaje natural y decide el patrón de diseño."""

    # Palabras clave (sin tildes) que "votan" por cada patrón
    PALABRAS_CLAVE = {
        "strategy": ["estrategia", "algoritmo", "descuento", "calcular", "tarifa",
                     "intercambiable", "segun el tipo de cliente", "politica", "impuesto"],
        "observer": ["notificar", "notificacion", "suscri", "avisar", "evento",
                     "observador", "alerta", "cuando cambia", "publicar"],
        "factory": ["crear", "fabrica", "instanciar", "construir objetos", "producto",
                    "segun el tipo", "tipos de", "generar objetos"],
    }

    # Variantes por defecto si el requerimiento no las especifica
    VARIANTES_POR_DEFECTO = {
        "strategy": [("regular", 1.0), ("frecuente", 0.9), ("vip", 0.8)],
        "observer": [("correo", None), ("sms", None), ("panel", None)],
        "factory": [("auto", 4), ("moto", 2), ("camion", 6)],
    }

    def planificar(self, requerimiento: str) -> Plan:
        """Elige el patrón con más coincidencias y extrae las variantes pedidas."""
        texto = quitar_acentos(requerimiento).lower()
        puntajes = {
            patron: sum(1 for palabra in palabras if palabra in texto)
            for patron, palabras in self.PALABRAS_CLAVE.items()
        }
        mejor = max(puntajes, key=puntajes.get)
        if puntajes[mejor] == 0:
            raise ValueError(
                "No se pudo determinar el patrón de diseño para el requerimiento dado."
            )

        # Separamos la parte descriptiva de la lista opcional "variantes: a=1, b=2"
        descripcion = re.split(r"variantes\s*:", requerimiento, flags=re.I)[0].strip()
        titulo = descripcion.rstrip(".") or "Caso de uso"
        palabras_titulo = a_identificador(descripcion).split("_")[:5]
        modulo = "caso_" + "_".join(palabras_titulo)

        return Plan(
            requerimiento=requerimiento,
            patron=mejor,
            titulo=titulo,
            modulo=modulo,
            variantes=self._extraer_variantes(requerimiento, mejor),
        )

    def _extraer_variantes(self, requerimiento: str, patron: str) -> list:
        """Lee 'variantes: nombre=valor, ...' o usa las variantes por defecto."""
        coincidencia = re.search(r"variantes\s*:\s*(.+)$", requerimiento, flags=re.I)
        if not coincidencia:
            return list(self.VARIANTES_POR_DEFECTO[patron])

        variantes = []
        for elemento in coincidencia.group(1).split(","):
            elemento = elemento.strip()
            if not elemento:
                continue
            nombre, _, valor = elemento.partition("=")
            nombre = a_identificador(nombre)
            if patron == "observer":
                variantes.append((nombre, None))      # El observador no necesita valor
            elif patron == "strategy":
                variantes.append((nombre, float(valor) if valor.strip() else 1.0))
            else:
                variantes.append((nombre, int(float(valor)) if valor.strip() else 1))
        return variantes or list(self.VARIANTES_POR_DEFECTO[patron])


# ---------------------------------------------------------------------------
# Agente 2: Generador (plantillas por patrón)
# ---------------------------------------------------------------------------

# ---- STRATEGY -------------------------------------------------------------
PLANTILLA_ESTRATEGIA = Template('''"""Caso de uso: $titulo

Patrón aplicado: STRATEGY (Estrategia).
Requerimiento original: $requerimiento
"""

# Herramientas para definir clases abstractas (la interfaz de la estrategia)
from abc import ABC, abstractmethod


class EstrategiaBase(ABC):
    """Interfaz común que comparten todas las estrategias de cálculo."""

    nombre = "base"

    @abstractmethod
    def calcular(self, monto: float) -> float:
        """Aplica la regla de la estrategia sobre el monto recibido."""


$clases

class Contexto:
    """Contexto: usa una estrategia sin conocer su implementación concreta."""

    def __init__(self, estrategia: EstrategiaBase) -> None:
        """Recibe la estrategia inicial a utilizar."""
        # Guardamos la estrategia activa
        self._estrategia = estrategia

    def cambiar_estrategia(self, estrategia: EstrategiaBase) -> None:
        """Permite intercambiar el algoritmo en tiempo de ejecución."""
        self._estrategia = estrategia

    def ejecutar(self, monto: float) -> float:
        """Delega el cálculo en la estrategia activa."""
        return self._estrategia.calcular(monto)


def demo() -> dict:
    """Ejecuta el caso de uso con un monto de 100 y devuelve el resultado por estrategia."""
    # Una instancia de cada estrategia disponible
    estrategias = [$instancias]
    resultados = {}
    for estrategia in estrategias:
        # El contexto es siempre el mismo; solo cambia la estrategia inyectada
        contexto = Contexto(estrategia)
        resultados[estrategia.nombre] = contexto.ejecutar(100.0)
    return resultados


if __name__ == "__main__":
    for nombre_estrategia, resultado in demo().items():
        print(f"Estrategia {nombre_estrategia}: {resultado}")
''')

PLANTILLA_ESTRATEGIA_CLASE = Template('''class Estrategia$clase(EstrategiaBase):
    """Estrategia concreta '$nombre': multiplica el monto por $factor."""

    nombre = "$nombre"
    factor = $factor

    def calcular(self, monto: float) -> float:
        """Devuelve el monto multiplicado por el factor de esta estrategia."""
        # Cada estrategia aporta su propia regla de cálculo
        return round(monto * self.factor, 2)

''')

PLANTILLA_PRUEBAS_ESTRATEGIA = Template('''"""Pruebas unitarias del caso de uso: $titulo (patrón Strategy)."""

import unittest

from $modulo import Contexto, demo, $importaciones


class PruebasEstrategia(unittest.TestCase):
    """Verifica que las estrategias sean intercambiables y correctas."""

    def test_demo_devuelve_resultados_esperados(self):
        # Resultado esperado calculado por el generador
        self.assertEqual(demo(), $esperado)

    def test_cambiar_estrategia_en_ejecucion(self):
        # El contexto debe aceptar un cambio de estrategia sin reconstruirse
        contexto = Contexto($primera())
        contexto.cambiar_estrategia($ultima())
        self.assertEqual(contexto.ejecutar(200.0), $esperado_ultima)


if __name__ == "__main__":
    unittest.main()
''')

# ---- OBSERVER -------------------------------------------------------------
PLANTILLA_OBSERVADOR = Template('''"""Caso de uso: $titulo

Patrón aplicado: OBSERVER (Observador).
Requerimiento original: $requerimiento
"""

# Herramientas para definir clases abstractas (la interfaz del observador)
from abc import ABC, abstractmethod


class ObservadorBase(ABC):
    """Interfaz que deben implementar todos los suscriptores."""

    nombre = "base"

    @abstractmethod
    def actualizar(self, evento: str) -> None:
        """Se invoca cuando el sujeto publica un evento."""


$clases

class Sujeto:
    """Sujeto observable: mantiene suscriptores y les avisa de cada evento."""

    def __init__(self) -> None:
        """Inicia el sujeto sin observadores."""
        # Lista de observadores suscritos
        self._observadores = []

    def suscribir(self, observador: ObservadorBase) -> None:
        """Agrega un observador si aún no está suscrito."""
        if observador not in self._observadores:
            self._observadores.append(observador)

    def desuscribir(self, observador: ObservadorBase) -> None:
        """Retira un observador; deja de recibir notificaciones."""
        if observador in self._observadores:
            self._observadores.remove(observador)

    def notificar(self, evento: str) -> None:
        """Avisa a todos los observadores suscritos."""
        # Se itera sobre una copia para permitir desuscripciones durante el aviso
        for observador in list(self._observadores):
            observador.actualizar(evento)


def demo() -> dict:
    """Publica dos eventos; el primer observador se da de baja entre ambos."""
    sujeto = Sujeto()
    observadores = [$instancias]
    for observador in observadores:
        sujeto.suscribir(observador)

    sujeto.notificar("stock bajo")
    # El primer observador deja de recibir avisos desde este punto
    sujeto.desuscribir(observadores[0])
    sujeto.notificar("stock repuesto")

    return {observador.nombre: list(observador.registro) for observador in observadores}


if __name__ == "__main__":
    for nombre_observador, mensajes in demo().items():
        print(f"Observador {nombre_observador}: {mensajes}")
''')

PLANTILLA_OBSERVADOR_CLASE = Template('''class Observador$clase(ObservadorBase):
    """Observador concreto '$nombre': guarda los avisos que recibe."""

    nombre = "$nombre"

    def __init__(self) -> None:
        """Inicia el observador con un historial vacío."""
        # Historial de mensajes recibidos
        self.registro = []

    def actualizar(self, evento: str) -> None:
        """Registra el evento recibido con la etiqueta del observador."""
        # Cada observador reacciona a su manera; aquí solo registra el aviso
        self.registro.append(f"[$nombre] {evento}")

''')

PLANTILLA_PRUEBAS_OBSERVADOR = Template('''"""Pruebas unitarias del caso de uso: $titulo (patrón Observer)."""

import unittest

from $modulo import Sujeto, demo, $importaciones


class PruebasObservador(unittest.TestCase):
    """Verifica suscripción, notificación y baja de observadores."""

    def test_demo_devuelve_resultados_esperados(self):
        # Resultado esperado calculado por el generador
        self.assertEqual(demo(), $esperado)

    def test_desuscribir_detiene_notificaciones(self):
        sujeto = Sujeto()
        observador = $primera()
        sujeto.suscribir(observador)
        sujeto.desuscribir(observador)
        sujeto.notificar("ignorado")
        # Un observador dado de baja no recibe nada
        self.assertEqual(observador.registro, [])

    def test_no_duplica_suscripciones(self):
        sujeto = Sujeto()
        observador = $primera()
        sujeto.suscribir(observador)
        sujeto.suscribir(observador)
        sujeto.notificar("uno")
        self.assertEqual(len(observador.registro), 1)


if __name__ == "__main__":
    unittest.main()
''')

# ---- FACTORY METHOD -------------------------------------------------------
PLANTILLA_FABRICA = Template('''"""Caso de uso: $titulo

Patrón aplicado: FACTORY METHOD (Método de fábrica).
Requerimiento original: $requerimiento
"""

# Herramientas para definir clases abstractas (la interfaz del producto)
from abc import ABC, abstractmethod


class ProductoBase(ABC):
    """Interfaz común de todos los productos que crea la fábrica."""

    nombre = "base"
    componentes = 0

    @abstractmethod
    def describir(self) -> str:
        """Devuelve una descripción legible del producto."""


$clases

class Fabrica:
    """Fábrica: decide qué clase concreta instanciar según el tipo pedido."""

    # Registro tipo -> clase; agregar un producto nuevo no cambia al cliente
    _registro = {$registro}

    def crear(self, tipo: str) -> ProductoBase:
        """Crea un producto del tipo indicado o falla si no existe."""
        # Normalizamos el texto para tolerar espacios y mayúsculas
        clave = tipo.strip().lower()
        if clave not in self._registro:
            # Fallar rápido con un mensaje claro ante un tipo no registrado
            raise ValueError(f"Tipo desconocido: {tipo}")
        # Instanciamos la clase concreta asociada al tipo
        return self._registro[clave]()

    def tipos_disponibles(self) -> list:
        """Lista los tipos que la fábrica sabe construir."""
        return sorted(self._registro)


def demo() -> dict:
    """Crea un producto de cada tipo y devuelve su descripción."""
    fabrica = Fabrica()
    descripciones = {}
    # Recorremos los tipos en orden alfabético para un resultado predecible
    for tipo in fabrica.tipos_disponibles():
        # El cliente solo conoce la fábrica, nunca las clases concretas
        descripciones[tipo] = fabrica.crear(tipo).describir()
    return descripciones


if __name__ == "__main__":
    for tipo_producto, descripcion in demo().items():
        print(f"{tipo_producto}: {descripcion}")
''')

PLANTILLA_FABRICA_CLASE = Template('''class Producto$clase(ProductoBase):
    """Producto concreto '$nombre' con $componentes componentes."""

    nombre = "$nombre"
    componentes = $componentes

    def describir(self) -> str:
        """Devuelve el nombre y la cantidad de componentes del producto."""
        # Cada producto se describe a sí mismo
        return f"{self.nombre} con {self.componentes} componentes"

''')

PLANTILLA_PRUEBAS_FABRICA = Template('''"""Pruebas unitarias del caso de uso: $titulo (patrón Factory Method)."""

import unittest

from $modulo import Fabrica, ProductoBase, demo


class PruebasFabrica(unittest.TestCase):
    """Verifica la creación de productos y el manejo de tipos inválidos."""

    def test_demo_devuelve_resultados_esperados(self):
        # Resultado esperado calculado por el generador
        self.assertEqual(demo(), $esperado)

    def test_crear_devuelve_producto_base(self):
        producto = Fabrica().crear("  $primer_tipo ")
        # El cliente recibe la interfaz, sin importar la clase concreta
        self.assertIsInstance(producto, ProductoBase)

    def test_tipo_desconocido_lanza_error(self):
        with self.assertRaises(ValueError):
            Fabrica().crear("tipo_inexistente")


if __name__ == "__main__":
    unittest.main()
''')


class AgenteGenerador:
    """Genera el código del caso de uso y sus pruebas a partir del plan.

    Esta versión es determinista (plantillas). Para usar un LLM basta con
    heredar de esta clase y sobrescribir `generar` usando la retroalimentación.
    """

    def generar(self, plan: Plan, retroalimentacion: list) -> ArchivosGenerados:
        """Despacha al método del patrón elegido por el planificador."""
        despachador = {
            "strategy": self._generar_estrategia,
            "observer": self._generar_observador,
            "factory": self._generar_fabrica,
        }
        return despachador[plan.patron](plan)

    # -- Strategy ----------------------------------------------------------
    def _generar_estrategia(self, plan: Plan) -> ArchivosGenerados:
        """Construye módulo y pruebas del patrón Strategy."""
        clases, instancias, esperado = [], [], {}
        for nombre, factor in plan.variantes:
            clase = a_camel(nombre)
            clases.append(PLANTILLA_ESTRATEGIA_CLASE.substitute(
                clase=clase, nombre=nombre, factor=repr(float(factor))))
            instancias.append(f"Estrategia{clase}()")
            esperado[nombre] = round(100.0 * factor, 2)

        codigo = PLANTILLA_ESTRATEGIA.substitute(
            titulo=sanear_docstring(plan.titulo),
            requerimiento=sanear_docstring(plan.requerimiento),
            clases="\n".join(clases), instancias=", ".join(instancias))

        primera, ultima = instancias[0], instancias[-1]
        pruebas = PLANTILLA_PRUEBAS_ESTRATEGIA.substitute(
            titulo=sanear_docstring(plan.titulo), modulo=plan.modulo,
            importaciones=", ".join(sorted({i[:-2] for i in instancias})),
            esperado=repr(esperado), primera=primera.replace("()", ""),
            ultima=ultima.replace("()", ""),
            esperado_ultima=repr(round(200.0 * plan.variantes[-1][1], 2)))
        return ArchivosGenerados(codigo, pruebas)

    # -- Observer ----------------------------------------------------------
    def _generar_observador(self, plan: Plan) -> ArchivosGenerados:
        """Construye módulo y pruebas del patrón Observer."""
        clases, instancias, esperado = [], [], {}
        for indice, (nombre, _) in enumerate(plan.variantes):
            clase = a_camel(nombre)
            clases.append(PLANTILLA_OBSERVADOR_CLASE.substitute(clase=clase, nombre=nombre))
            instancias.append(f"Observador{clase}()")
            # El primero solo ve el primer evento; los demás ven ambos
            mensajes = [f"[{nombre}] stock bajo"]
            if indice > 0:
                mensajes.append(f"[{nombre}] stock repuesto")
            esperado[nombre] = mensajes

        codigo = PLANTILLA_OBSERVADOR.substitute(
            titulo=sanear_docstring(plan.titulo),
            requerimiento=sanear_docstring(plan.requerimiento),
            clases="\n".join(clases), instancias=", ".join(instancias))
        pruebas = PLANTILLA_PRUEBAS_OBSERVADOR.substitute(
            titulo=sanear_docstring(plan.titulo), modulo=plan.modulo,
            importaciones=", ".join(i[:-2] for i in instancias),
            esperado=repr(esperado), primera=instancias[0].replace("()", ""))
        return ArchivosGenerados(codigo, pruebas)

    # -- Factory Method ----------------------------------------------------
    def _generar_fabrica(self, plan: Plan) -> ArchivosGenerados:
        """Construye módulo y pruebas del patrón Factory Method."""
        clases, registro, esperado = [], [], {}
        for nombre, componentes in plan.variantes:
            clase = a_camel(nombre)
            clases.append(PLANTILLA_FABRICA_CLASE.substitute(
                clase=clase, nombre=nombre, componentes=componentes))
            registro.append(f'"{nombre}": Producto{clase}')
            esperado[nombre] = f"{nombre} con {componentes} componentes"

        codigo = PLANTILLA_FABRICA.substitute(
            titulo=sanear_docstring(plan.titulo),
            requerimiento=sanear_docstring(plan.requerimiento),
            clases="\n".join(clases), registro=", ".join(registro))
        pruebas = PLANTILLA_PRUEBAS_FABRICA.substitute(
            titulo=sanear_docstring(plan.titulo), modulo=plan.modulo,
            esperado=repr(dict(sorted(esperado.items()))),
            primer_tipo=plan.variantes[0][0])
        return ArchivosGenerados(codigo, pruebas)


# ---------------------------------------------------------------------------
# Agente 3: Revisor (análisis estático con ast)
# ---------------------------------------------------------------------------

class AgenteRevisor:
    """Revisa que el código generado cumpla las reglas de calidad pedidas."""

    # Palabras en inglés que no deben aparecer en nombres de variables/funciones
    PALABRAS_INGLES = {
        "name", "value", "result", "results", "data", "item", "items", "get", "set",
        "create", "observer", "subject", "strategy", "factory", "context", "message",
        "messages", "event", "list", "product", "price", "amount", "user",
    }
    # Qué debe existir en el código para considerar que el patrón está bien aplicado
    ELEMENTOS_PATRON = {
        "strategy": {"EstrategiaBase", "Contexto", "calcular", "cambiar_estrategia"},
        "observer": {"ObservadorBase", "Sujeto", "suscribir", "desuscribir", "notificar"},
        "factory": {"ProductoBase", "Fabrica", "crear"},
    }
    RATIO_MINIMO_COMENTARIOS = 0.10    # Mínimo de líneas de comentario / líneas totales

    def revisar(self, codigo: str, patron: str) -> InformeRevision:
        """Ejecuta todas las verificaciones y devuelve las observaciones halladas."""
        observaciones = []
        try:
            arbol = ast.parse(codigo)
        except SyntaxError as error:
            return InformeRevision(False, [f"Error de sintaxis: {error}"])

        observaciones += self._revisar_docstrings(arbol)
        observaciones += self._revisar_comentarios(codigo)
        observaciones += self._revisar_nombres(arbol)
        observaciones += self._revisar_patron(arbol, patron)
        return InformeRevision(not observaciones, observaciones)

    def _revisar_docstrings(self, arbol: ast.AST) -> list:
        """Módulo, clases y funciones deben tener docstring."""
        faltantes = []
        if not ast.get_docstring(arbol):
            faltantes.append("Falta el docstring del módulo.")
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.ClassDef, ast.FunctionDef)):
                if not ast.get_docstring(nodo):
                    faltantes.append(f"Falta docstring en '{nodo.name}'.")
        return faltantes

    def _revisar_comentarios(self, codigo: str) -> list:
        """El código debe tener una proporción mínima de comentarios."""
        lineas = [l for l in codigo.splitlines() if l.strip()]
        comentarios = [l for l in lineas if l.strip().startswith("#")]
        ratio = len(comentarios) / max(len(lineas), 1)
        if ratio < self.RATIO_MINIMO_COMENTARIOS:
            return [f"Pocos comentarios ({ratio:.0%}); mínimo {self.RATIO_MINIMO_COMENTARIOS:.0%}."]
        return []

    def _revisar_nombres(self, arbol: ast.AST) -> list:
        """Detecta identificadores definidos con palabras en inglés."""
        definidos = set()
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.ClassDef, ast.FunctionDef)):
                definidos.add(nodo.name)
            elif isinstance(nodo, ast.arg):
                definidos.add(nodo.arg)
            elif isinstance(nodo, ast.Name) and isinstance(nodo.ctx, ast.Store):
                definidos.add(nodo.id)
            elif isinstance(nodo, ast.Attribute) and isinstance(nodo.ctx, ast.Store):
                definidos.add(nodo.attr)

        problemas = []
        for identificador in sorted(definidos):
            if identificador.startswith("__") or identificador in ("self", "cls"):
                continue
            # Separa snake_case y CamelCase en palabras sueltas
            palabras = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", identificador)
            if any(p.lower() in self.PALABRAS_INGLES for p in palabras):
                problemas.append(f"El identificador '{identificador}' parece estar en inglés.")
        return problemas

    def _revisar_patron(self, arbol: ast.AST, patron: str) -> list:
        """Comprueba que existan las clases/métodos propios del patrón."""
        nombres = set()
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.ClassDef, ast.FunctionDef)):
                nombres.add(nodo.name)
        faltantes = self.ELEMENTOS_PATRON[patron] - nombres
        return [f"Falta '{n}' requerido por el patrón {patron}." for n in sorted(faltantes)]


# ---------------------------------------------------------------------------
# Agente 4: Probador (ejecución real en subproceso)
# ---------------------------------------------------------------------------

class AgenteProbador:
    """Ejecuta el caso de uso y sus pruebas unitarias en procesos aislados."""

    TIEMPO_LIMITE_SEGUNDOS = 30

    def probar(self, ruta_codigo: Path, ruta_pruebas: Path) -> InformePrueba:
        """Corre primero el módulo y luego sus pruebas; ambos deben terminar en 0."""
        carpeta = ruta_codigo.parent
        pasos = [
            ("ejecución del caso de uso", [sys.executable, ruta_codigo.name]),
            ("pruebas unitarias", [sys.executable, "-m", "unittest", ruta_pruebas.stem, "-v"]),
        ]
        salida_total = []
        for descripcion, comando in pasos:
            try:
                proceso = subprocess.run(
                    comando, cwd=carpeta, capture_output=True, text=True,
                    timeout=self.TIEMPO_LIMITE_SEGUNDOS)
            except subprocess.TimeoutExpired:
                return InformePrueba(False, f"Tiempo agotado en {descripcion}.")
            salida_total.append(f"--- {descripcion} ---\n{proceso.stdout}{proceso.stderr}")
            if proceso.returncode != 0:
                return InformePrueba(False, "\n".join(salida_total))
        return InformePrueba(True, "\n".join(salida_total))


# ---------------------------------------------------------------------------
# Orquestador: coordina agentes y aplica reflexión
# ---------------------------------------------------------------------------

class Orquestador:
    """Ejecuta el flujo Planificar -> Generar -> Revisar -> Probar con reintentos."""

    def __init__(self, carpeta_salida, planificador=None, generador=None,
                 revisor=None, probador=None, max_intentos: int = 3,
                 mostrar_bitacora: bool = False) -> None:
        # Los agentes son inyectables: así se pueden sustituir (p. ej. por un LLM)
        self.carpeta_salida = Path(carpeta_salida)
        self.planificador = planificador or AgentePlanificador()
        self.generador = generador or AgenteGenerador()
        self.revisor = revisor or AgenteRevisor()
        self.probador = probador or AgenteProbador()
        self.max_intentos = max_intentos
        self.mostrar_bitacora = mostrar_bitacora

    def construir_caso(self, requerimiento: str) -> ResultadoFlujo:
        """Construye un caso de uso completo a partir de un requerimiento."""
        bitacora = []

        def registrar(mensaje: str) -> None:
            """Guarda (y opcionalmente imprime) cada paso del flujo."""
            bitacora.append(mensaje)
            if self.mostrar_bitacora:
                print(mensaje)

        # 1) Planificación (una sola vez)
        plan = self.planificador.planificar(requerimiento)
        registrar(f"[Planificador] Patrón elegido: {plan.patron} | módulo: {plan.modulo}")

        self.carpeta_salida.mkdir(parents=True, exist_ok=True)
        ruta_codigo = self.carpeta_salida / f"{plan.modulo}.py"
        ruta_pruebas = self.carpeta_salida / f"test_{plan.modulo}.py"

        retroalimentacion, aprobado, intento = [], False, 0
        while intento < self.max_intentos and not aprobado:
            intento += 1
            registrar(f"[Orquestador] Intento {intento}/{self.max_intentos}")

            # 2) Generación (usa la retroalimentación del intento anterior)
            archivos = self.generador.generar(plan, retroalimentacion)
            ruta_codigo.write_text(archivos.codigo, encoding="utf-8")
            ruta_pruebas.write_text(archivos.pruebas, encoding="utf-8")
            registrar("[Generador] Código y pruebas escritos en disco")

            # 3) Revisión estática
            revision = self.revisor.revisar(archivos.codigo, plan.patron)
            registrar(f"[Revisor] {'Aprobado' if revision.aprobado else 'Observaciones: ' + str(revision.observaciones)}")

            # 4) Pruebas reales
            prueba = self.probador.probar(ruta_codigo, ruta_pruebas)
            registrar(f"[Probador] {'Todo correcto' if prueba.aprobado else 'Falló la ejecución'}")

            aprobado = revision.aprobado and prueba.aprobado
            if not aprobado:
                # Reflexión: el siguiente intento recibe lo que salió mal
                retroalimentacion = list(revision.observaciones)
                if not prueba.aprobado:
                    retroalimentacion.append(prueba.salida[-800:])

        registrar(f"[Orquestador] Resultado final: {'APROBADO' if aprobado else 'RECHAZADO'}")
        return ResultadoFlujo(plan, aprobado, intento, ruta_codigo, ruta_pruebas, bitacora)


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

REQUERIMIENTOS_DEMO = [
    "Calcular el descuento de una compra según el tipo de cliente. "
    "variantes: regular=1, frecuente=0.9, vip=0.75",
    "Notificar a varios canales cuando cambia el stock de un producto. "
    "variantes: correo, sms, panel",
    "Crear distintos tipos de vehículo según el tipo solicitado. "
    "variantes: auto=4, moto=2, camion=6",
]


def principal() -> int:
    """Lee argumentos y ejecuta el flujo; devuelve 0 si todo fue aprobado."""
    analizador = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    analizador.add_argument("requerimiento", nargs="?", help="Requerimiento en español")
    analizador.add_argument("-o", "--salida", default="casos_generados",
                            help="Carpeta donde se escriben los casos generados")
    argumentos = analizador.parse_args()

    requerimientos = [argumentos.requerimiento] if argumentos.requerimiento else REQUERIMIENTOS_DEMO
    orquestador = Orquestador(argumentos.salida, mostrar_bitacora=True)
    todo_aprobado = True
    for requerimiento in requerimientos:
        print(f"\n=== {requerimiento}")
        resultado = orquestador.construir_caso(requerimiento)
        todo_aprobado &= resultado.aprobado
    return 0 if todo_aprobado else 1


if __name__ == "__main__":
    sys.exit(principal())
