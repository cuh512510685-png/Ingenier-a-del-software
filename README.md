"""Tienda sencilla que usa 3 patrones de diseño:

1. Factory  -> crea productos según su tipo.
2. Strategy -> calcula el descuento según el tipo de cliente.
3. Observer -> avisa a varios canales cuando se hace una compra.

Ejecutar:  python tienda.py   (muestra la demo y luego corre las pruebas)
"""

import unittest


# ---------------------------------------------------------------
# 1. FACTORY: crea productos sin que el resto del código conozca las clases
# ---------------------------------------------------------------
class Libro:
    nombre = "Libro"
    precio = 20


class Camiseta:
    nombre = "Camiseta"
    precio = 15


class Zapatos:
    nombre = "Zapatos"
    precio = 50


def crear_producto(tipo):
    """Fábrica: devuelve el producto según el tipo pedido."""
    productos = {"libro": Libro, "camiseta": Camiseta, "zapatos": Zapatos}
    if tipo not in productos:
        raise ValueError(f"No existe el producto: {tipo}")
    return productos[tipo]()


# ---------------------------------------------------------------
# 2. STRATEGY: cada tipo de cliente tiene su propia forma de calcular
# ---------------------------------------------------------------
class DescuentoNormal:
    def aplicar(self, total):
        return total  # Sin descuento


class DescuentoFrecuente:
    def aplicar(self, total):
        return total * 0.90  # 10% de descuento


class DescuentoVip:
    def aplicar(self, total):
        return total * 0.80  # 20% de descuento


# ---------------------------------------------------------------
# 3. OBSERVER: los canales se enteran de cada compra
# ---------------------------------------------------------------
class Canal:
    def __init__(self, nombre, mostrar=True):
        self.nombre = nombre
        self.mostrar = mostrar
        self.mensajes = []

    def avisar(self, mensaje):
        self.mensajes.append(mensaje)
        if self.mostrar:
            print(f"  [{self.nombre}] {mensaje}")


class Tienda:
    def __init__(self, descuento):
        self.descuento = descuento   # Strategy
        self.canales = []            # Observers

    def suscribir(self, canal):
        self.canales.append(canal)

    def comprar(self, tipos_de_productos):
        """Flujo de compra: crea productos, aplica descuento y avisa."""
        productos = [crear_producto(tipo) for tipo in tipos_de_productos]  # Factory
        total = sum(p.precio for p in productos)
        total_final = self.descuento.aplicar(total)                        # Strategy
        for canal in self.canales:                                         # Observer
            canal.avisar(f"Compra de {len(productos)} productos por ${total_final:.2f}")
        return total_final


# ---------------------------------------------------------------
# Pruebas
# ---------------------------------------------------------------
class PruebasTienda(unittest.TestCase):

    def test_factory_crea_producto(self):
        self.assertEqual(crear_producto("libro").precio, 20)

    def test_factory_tipo_invalido(self):
        with self.assertRaises(ValueError):
            crear_producto("barco")

    def test_strategy_descuentos(self):
        productos = ["libro", "camiseta", "zapatos"]  # Total sin descuento: 85
        self.assertAlmostEqual(Tienda(DescuentoNormal()).comprar(productos), 85)
        self.assertAlmostEqual(Tienda(DescuentoFrecuente()).comprar(productos), 76.5)
        self.assertAlmostEqual(Tienda(DescuentoVip()).comprar(productos), 68)

    def test_observer_avisa_a_todos(self):
        tienda = Tienda(DescuentoNormal())
        a, b = Canal("A", mostrar=False), Canal("B", mostrar=False)
        tienda.suscribir(a)
        tienda.suscribir(b)
        tienda.comprar(["libro"])
        self.assertEqual(len(a.mensajes), 1)
        self.assertEqual(len(b.mensajes), 1)


# ---------------------------------------------------------------
# Programa principal: demo + pruebas
# ---------------------------------------------------------------
if __name__ == "__main__":
    correo = Canal("Correo")
    sms = Canal("SMS")

    for nombre_cliente, descuento in [("Normal", DescuentoNormal()),
                                      ("Frecuente", DescuentoFrecuente()),
                                      ("VIP", DescuentoVip())]:
        print(f"Cliente {nombre_cliente}:")
        tienda = Tienda(descuento)
        tienda.suscribir(correo)
        tienda.suscribir(sms)
        tienda.comprar(["libro", "camiseta", "zapatos"])

    print("\nPruebas:")
    unittest.main(argv=["tienda"], verbosity=1)
