"""
hardware.py - Sensores y actuadores reales de la Raspberry Pi 5
================================================================
Sensor: DHT11 (módulo de 3 pines: VCC, DATA, GND).
    VCC  -> pin 1 (3,3 V)
    DATA -> pin 7 (GPIO4)
    GND  -> pin 6

Dos formas de leer el DHT11 (variable DHT_MODO en .env):
  - "adafruit": librería adafruit-circuitpython-dht (por defecto).
  - "iio":      driver del kernel. Requiere en /boot/firmware/config.txt:
                    dtoverlay=dht11,gpiopin=4
                y reiniciar. Es más estable en la Pi 5.
  - "auto":     usa "iio" si el driver está cargado; si no, "adafruit".

Actuadores opcionales (LED, ventilador) y sensor PIR opcional: se activan
solo si se define su pin GPIO en .env. Si no hay pin, el actuador queda
como estado lógico (se refleja en la app, pero no mueve hardware).

SIMULAR=1 en .env vuelve a los valores aleatorios (útil en la VM).
"""
import glob
import os
import random
import time

SIMULAR = os.getenv("SIMULAR", "0") == "1"
DHT_PIN = int(os.getenv("DHT_PIN", "4"))
DHT_MODO = os.getenv("DHT_MODO", "auto").lower()


def _pin(nombre):
    valor = os.getenv(nombre, "").strip()
    return int(valor) if valor else None


# ---------------- Sensor DHT11 ----------------
class _DhtAdafruit:
    def __init__(self):
        import adafruit_dht
        import board
        # use_pulseio=False: el modo pulseio no funciona en la Raspberry Pi 5
        self.sensor = adafruit_dht.DHT11(getattr(board, f"D{DHT_PIN}"), use_pulseio=False)

    def leer(self):
        t, h = self.sensor.temperature, self.sensor.humidity
        if t is None or h is None:
            raise RuntimeError("lectura vacía")
        return float(t), float(h)


class _DhtIio:
    def __init__(self):
        self.ruta = _buscar_iio()
        if not self.ruta:
            raise RuntimeError("driver dht11 del kernel no cargado (revisa dtoverlay)")

    def leer(self):
        with open(os.path.join(self.ruta, "in_temp_input")) as f:
            t = int(f.read()) / 1000
        with open(os.path.join(self.ruta, "in_humidityrelative_input")) as f:
            h = int(f.read()) / 1000
        return t, h


def _buscar_iio():
    for ruta in glob.glob("/sys/bus/iio/devices/iio:device*"):
        try:
            with open(os.path.join(ruta, "name")) as f:
                if f.read().strip().startswith("dht11"):
                    return ruta
        except OSError:
            pass
    return None


def _crear_dht():
    if DHT_MODO == "iio" or (DHT_MODO == "auto" and _buscar_iio()):
        print("[HW] DHT11 leído con el driver del kernel (iio)")
        return _DhtIio()
    print(f"[HW] DHT11 leído con adafruit_dht en GPIO{DHT_PIN}")
    return _DhtAdafruit()


# ---------------- Actuadores y PIR ----------------
def _crear_salida(nombre):
    pin = _pin(nombre)
    if pin is None:
        return None
    from gpiozero import OutputDevice
    print(f"[HW] {nombre} en GPIO{pin}")
    return OutputDevice(pin, initial_value=False)


def _crear_pir():
    pin = _pin("PIR_PIN")
    if pin is None:
        return None
    from gpiozero import MotionSensor
    print(f"[HW] sensor PIR en GPIO{pin}")
    return MotionSensor(pin)


class Hardware:
    """Une el sensor, el PIR y los actuadores. Si algo falla, nunca bota el nodo."""

    REINTENTOS = 3  # el DHT11 falla seguido; se reintenta antes de rendirse

    def __init__(self):
        self.ultima = None  # última lectura válida del DHT11
        self.dht = self.pir = None
        self.salidas = {}
        if SIMULAR:
            print("[HW] modo SIMULAR: valores aleatorios (sin hardware)")
            return
        self.dht = _crear_dht()
        self.pir = _crear_pir()
        self.salidas = {"led": _crear_salida("LED_PIN"),
                        "ventilador": _crear_salida("VENTILADOR_PIN")}

    def leer(self, ventilador_on=False):
        if SIMULAR:
            base = 21.0 if ventilador_on else 25.0
            return {"temperatura": round(base + random.uniform(-2, 2), 1),
                    "humedad": round(random.uniform(40, 60), 1),
                    "movimiento": random.random() < 0.15}

        for intento in range(self.REINTENTOS):
            try:
                t, h = self.dht.leer()
                self.ultima = (round(t, 1), round(h, 1))
                break
            except (RuntimeError, OSError) as e:
                if intento == self.REINTENTOS - 1:
                    print(f"[HW] DHT11 sin lectura ({e}); se usa la última válida")
                time.sleep(2.1)  # el DHT11 necesita ~2 s entre lecturas

        if self.ultima is None:
            return None  # aún no hay ninguna lectura válida
        return {"temperatura": self.ultima[0],
                "humedad": self.ultima[1],
                "movimiento": bool(self.pir.motion_detected) if self.pir else False}

    def aplicar(self, actuador, valor):
        salida = self.salidas.get(actuador)
        if salida is not None:
            salida.on() if valor else salida.off()

    def cerrar(self):
        for salida in self.salidas.values():
            if salida is not None:
                salida.off()
                salida.close()
        if self.pir is not None:
            self.pir.close()
        if isinstance(self.dht, _DhtAdafruit):
            self.dht.sensor.exit()
