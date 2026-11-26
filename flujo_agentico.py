"""Flujo agéntico sencillo: planifica, genera y prueba casos de uso con patrones de diseño.

Patrones: Strategy, Observer y Factory Method.
Uso: python flujo_agentico.py "Calcular descuento según el tipo de cliente"
"""

import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Casos de uso (código que generará el agente). Cada uno termina con "asserts"
# que sirven como prueba automática.
# ---------------------------------------------------------------------------

CASO_STRATEGY = '''"""Patrón Strategy: el descuento cambia según el tipo de cliente."""


class DescuentoRegular:
    """Estrategia: sin descuento."""

    def calcular(self, monto):
        return monto


class DescuentoVip:
    """Estrategia: 20% de descuento."""

    def calcular(self, monto):
        return monto * 0.8


class Compra:
    """Usa una estrategia sin saber cuál es."""

    def __init__(self, estrategia):
        self.estrategia = estrategia  # Se puede cambiar cuando se quiera

    def total(self, monto):
        return self.estrategia.calcular(monto)


# Prueba: misma compra, distinta estrategia
assert Compra(DescuentoRegular()).total(100) == 100
assert Compra(DescuentoVip()).total(100) == 80
print("Strategy OK")
'''

CASO_OBSERVER = '''"""Patrón Observer: varios suscriptores reciben avisos cuando cambia el stock."""


class Canal:
    """Observador: guarda los avisos que recibe."""

    def __init__(self, nombre):
        self.nombre = nombre
        self.avisos = []

    def actualizar(self, mensaje):
        self.avisos.append(mensaje)


class Inventario:
    """Sujeto: avisa a sus suscriptores."""

    def __init__(self):
        self.suscriptores = []

    def suscribir(self, canal):
        self.suscriptores.append(canal)

    def cambiar_stock(self, cantidad):
        # Avisamos a todos los suscriptores
        for canal in self.suscriptores:
            canal.actualizar(f"Stock: {cantidad}")


# Prueba: dos canales reciben el mismo aviso
correo, sms = Canal("correo"), Canal("sms")
inventario = Inventario()
inventario.suscribir(correo)
inventario.suscribir(sms)
inventario.cambiar_stock(5)
assert correo.avisos == ["Stock: 5"]
assert sms.avisos == ["Stock: 5"]
print("Observer OK")
'''

CASO_FACTORY = '''"""Patrón Factory Method: una fábrica crea vehículos según el tipo."""


class Auto:
    """Producto: auto de 4 ruedas."""

    ruedas = 4


class Moto:
    """Producto: moto de 2 ruedas."""

    ruedas = 2


def crear_vehiculo(tipo):
    """Fábrica: devuelve el vehículo pedido."""
    tipos = {"auto": Auto, "moto": Moto}
    if tipo not in tipos:
        raise ValueError(f"Tipo desconocido: {tipo}")
    return tipos[tipo]()


# Prueba: la fábrica crea lo correcto y rechaza tipos raros
assert crear_vehiculo("auto").ruedas == 4
assert crear_vehiculo("moto").ruedas == 2
try:
    crear_vehiculo("barco")
    assert False, "Debía fallar"
except ValueError:
    pass
print("Factory OK")
'''

# Cada patrón: palabras clave que lo identifican y el código a generar
PATRONES = {
    "strategy": (["descuento", "calcular", "estrategia", "tarifa"], CASO_STRATEGY),
    "observer": (["notificar", "avisar", "suscri", "evento"], CASO_OBSERVER),
    "factory": (["crear", "fabrica", "tipo de vehiculo", "vehiculo"], CASO_FACTORY),
}


# ---------------------------------------------------------------------------
# Los tres agentes
# ---------------------------------------------------------------------------

def planificar(requerimiento):
    """Agente 1: elige el patrón cuyas palabras clave aparecen más veces."""
    texto = requerimiento.lower()
    puntos = {p: sum(k in texto for k in claves) for p, (claves, _) in PATRONES.items()}
    mejor = max(puntos, key=puntos.get)
    if puntos[mejor] == 0:
        raise ValueError("No se encontró un patrón para ese requerimiento")
    return mejor


def generar(patron, carpeta):
    """Agente 2: escribe el código del caso de uso en un archivo."""
    carpeta.mkdir(exist_ok=True)
    ruta = carpeta / f"caso_{patron}.py"
    ruta.write_text(PATRONES[patron][1], encoding="utf-8")
    return ruta


def probar(ruta):
    """Agente 3: ejecuta el archivo; si algún assert falla, devuelve el error."""
    proceso = subprocess.run([sys.executable, str(ruta)], capture_output=True, text=True)
    return proceso.returncode == 0, proceso.stdout + proceso.stderr


# ---------------------------------------------------------------------------
# Flujo: planificar -> generar -> probar (con un reintento si falla)
# ---------------------------------------------------------------------------

def construir_caso(requerimiento, carpeta="casos_generados", intentos=2):
    """Ejecuta el flujo completo y devuelve (patron, ruta, aprobado, salida)."""
    patron = planificar(requerimiento)
    for _ in range(intentos):
        ruta = generar(patron, Path(carpeta))
        aprobado, salida = probar(ruta)
        if aprobado:
            break
    return patron, ruta, aprobado, salida


if __name__ == "__main__":
    peticiones = sys.argv[1:] or [
        "Calcular el descuento según el tipo de cliente",
        "Notificar a los canales cuando cambia el stock",
        "Crear un vehículo según el tipo pedido",
    ]
    for peticion in peticiones:
        patron, ruta, aprobado, salida = construir_caso(peticion)
        print(f"{peticion}\n  -> patrón: {patron} | archivo: {ruta} | "
              f"{'APROBADO' if aprobado else 'FALLÓ'}\n  {salida.strip()}")
