"""Caso de uso: Notificar a varios canales cuando cambia el stock de un producto

Patrón aplicado: OBSERVER (Observador).
Requerimiento original: Notificar a varios canales cuando cambia el stock de un producto. variantes: correo, sms, panel
"""

# Herramientas para definir clases abstractas (la interfaz del observador)
from abc import ABC, abstractmethod


class ObservadorBase(ABC):
    """Interfaz que deben implementar todos los suscriptores."""

    nombre = "base"

    @abstractmethod
    def actualizar(self, evento: str) -> None:
        """Se invoca cuando el sujeto publica un evento."""


class ObservadorCorreo(ObservadorBase):
    """Observador concreto 'correo': guarda los avisos que recibe."""

    nombre = "correo"

    def __init__(self) -> None:
        """Inicia el observador con un historial vacío."""
        # Historial de mensajes recibidos
        self.registro = []

    def actualizar(self, evento: str) -> None:
        """Registra el evento recibido con la etiqueta del observador."""
        # Cada observador reacciona a su manera; aquí solo registra el aviso
        self.registro.append(f"[correo] {evento}")


class ObservadorSms(ObservadorBase):
    """Observador concreto 'sms': guarda los avisos que recibe."""

    nombre = "sms"

    def __init__(self) -> None:
        """Inicia el observador con un historial vacío."""
        # Historial de mensajes recibidos
        self.registro = []

    def actualizar(self, evento: str) -> None:
        """Registra el evento recibido con la etiqueta del observador."""
        # Cada observador reacciona a su manera; aquí solo registra el aviso
        self.registro.append(f"[sms] {evento}")


class ObservadorPanel(ObservadorBase):
    """Observador concreto 'panel': guarda los avisos que recibe."""

    nombre = "panel"

    def __init__(self) -> None:
        """Inicia el observador con un historial vacío."""
        # Historial de mensajes recibidos
        self.registro = []

    def actualizar(self, evento: str) -> None:
        """Registra el evento recibido con la etiqueta del observador."""
        # Cada observador reacciona a su manera; aquí solo registra el aviso
        self.registro.append(f"[panel] {evento}")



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
    observadores = [ObservadorCorreo(), ObservadorSms(), ObservadorPanel()]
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
