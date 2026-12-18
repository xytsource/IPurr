import random
from typing import NamedTuple


class Line(NamedTuple):
    es: str
    en: str
    art: str

    def text(self, lang):
        return self.es if lang == "es" else self.en


IDLE = (
    Line("Sin café no hay red.", "No coffee, no network.", "coffee"),
    Line("Ping al café: respuesta OK.", "Coffee ping: reply OK.", "coffee"),
    Line("¿DHCP? Dame Horas de Café, Porfa.", "DHCP? Definitely Having Coffee, Please.", "coffee"),
    Line("Estoy en modo ahorro de energía.", "I'm in power-saving mode.", "sleep"),
    Line("Zzz... sigo en línea.", "Zzz... still online.", "sleep"),
    Line("No estoy durmiendo. Estoy en espera.", "Not asleep. Just on standby.", "sleep"),
    Line("¿Probaste apagarlo y encenderlo?", "Have you tried turning it off and on?", "glare"),
    Line("Mi paciencia tiene timeout.", "My patience has a timeout.", "frustrated"),
    Line("¿El router o el humano?", "The router or the human?", "glare"),
    Line("No es un bug. Es un miau.", "It's not a bug. It's a meow.", "glare"),
    Line("Necesito un puerto para el atún.", "I need a port for my tuna.", "coffee"),
    Line("Todo iba bien hasta que tocaron el router.", "It worked until someone touched the router.", "frustrated"),
    Line("No soy soporte. Soy soPURRte.", "I'm not support. I'm sup-purr-t.", "glare"),
    Line("El cable estaba suelto. Otra vez.", "The cable was loose. Again.", "frustrated"),
)

REACTIONS = {
    "saved": (
        Line("Otro cambio bajo mi dominio.", "Another change in my domain.", "saved"),
        Line("Guardado. Soy un gato responsable.", "Saved. I'm a responsible cat.", "saved"),
        Line("Misión cumplida. ¿Atún?", "Mission complete. Tuna?", "saved"),
    ),
    "moved": (
        Line("Mudanza felina completada.", "Cat relocation complete.", "move"),
        Line("Nuevo territorio conquistado.", "New territory conquered.", "move"),
    ),
    "deleted": (
        Line("A la basura. Con cariño.", "In the trash. With love.", "trash"),
        Line("Que descanse en paz. Miau.", "Rest in peace. Meow.", "trash"),
    ),
    "undone": (
        Line("Fingiré que no pasó.", "I'll pretend that never happened.", "glare"),
        Line("Una vida recuperada. Quedan siete.", "One life restored. Seven to go.", "saved"),
    ),
    "copied": (
        Line("Copiar, pegar, maullar.", "Copy, paste, meow.", "glare"),
        Line("En el portapapeles, humano.", "On the clipboard, human.", "saved"),
    ),
    "opened": (
        Line("¡Que los puertos te acompañen!", "May the ports be with you!", "open"),
        Line("Abriendo otro territorio.", "Opening another territory.", "open"),
    ),
    "exported": (
        Line("Porque los humanos cometen errores.", "Because humans make mistakes.", "saved"),
        Line("Mis siete vidas tienen respaldo.", "All nine lives are backed up.", "saved"),
    ),
    "imported": (
        Line("Todo vuelve a su territorio.", "Everything back in its territory.", "saved"),
        Line("Bienvenidas de vuelta, IPs.", "Welcome back, IPs.", "saved"),
    ),
}


def mascot_metrics(height, enabled, px):
    available = max(px(42), height - px(178))
    show_speech = enabled and available >= px(196)
    size = min(px(141), available - px(55) if show_speech else available)
    return size, size + px(55) if show_speech else size, show_speech


class MascotHumor:
    def __init__(self, rng=None, demo=False, enabled=True):
        self.rng = rng if rng is not None else random.Random()
        self.demo = demo
        self.enabled = enabled
        self.bags = {}
        self.previous = {}
        self.line = None
        self.remaining = 0.0
        self.until_idle = self.idle_delay()
        self.last_time = None
        self.active = False

    def idle_delay(self):
        return self.rng.uniform(7, 12) if self.demo else self.rng.uniform(27, 50)

    def draw(self, key):
        lines = IDLE if key == "idle" else REACTIONS.get(key, ())
        if not lines:
            return None
        bag = self.bags.get(key)
        if not bag:
            bag = list(lines)
            self.rng.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self.previous.get(key):
                bag[0], bag[-1] = bag[-1], bag[0]
            self.bags[key] = bag
        line = bag.pop()
        self.previous[key] = line
        return line

    def speak(self, key="idle"):
        if not self.enabled:
            return None
        line = self.draw(key)
        if line is not None:
            self.line = line
            self.remaining = 4.5
            self.until_idle = self.idle_delay()
        return line

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self.line = None
        self.remaining = 0.0
        self.until_idle = self.idle_delay()

    def step(self, now, active=True, busy=False):
        elapsed = 0.0
        if active and self.active and self.last_time is not None:
            elapsed = max(0.0, min(0.25, now - self.last_time))
        self.active = active
        self.last_time = now
        if not active or not self.enabled:
            return None
        if self.line is not None:
            self.remaining -= elapsed
            if self.remaining > 0:
                return self.line
            self.line = None
        if not busy:
            self.until_idle -= elapsed
            if self.until_idle <= 0:
                return self.speak()
        return None


SIGNATURE = "BY XYTSOURCE"
