# Puesta en marcha en la Raspberry Pi 5 con el DHT11

## 1. Conexión del sensor (con la Raspberry apagada)

| DHT11 | Raspberry Pi 5            |
|-------|---------------------------|
| VCC   | pin 1 (3,3 V)             |
| DATA  | pin 7 (GPIO4)             |
| GND   | pin 6                     |

El LED rojo del módulo se enciende al dar energía.

## 2. Instalar el proyecto (por SSH en la Raspberry)

```bash
sudo apt update && sudo apt install -y git python3-venv python3-lgpio python3-gpiozero
git clone https://github.com/Mauriii821/Aplicacion-IoT-Mauricio-Rojas.git
cd Aplicacion-IoT-Mauricio-Rojas/raspbian
python3 -m venv --system-site-packages venv
source venv/bin/activate
pip install -r requirements.txt
```

`--system-site-packages` permite que el entorno virtual use `lgpio`, que es lo que la Pi 5 usa para manejar los pines.

## 3. Certificados y configuración

Desde el notebook, copiar el kit de conexión de AWS IoT Core:

```bash
ssh usuario@iot-dht.local "mkdir -p ~/aws-iot-certs"
scp AmazonRootCA1.pem xxxx-certificate.pem.crt xxxx-private.pem.key usuario@iot-dht.local:~/aws-iot-certs/
```

En la Raspberry:

```bash
cp .env.ejemplo .env
nano .env   # endpoint, rutas de los certificados (con tu usuario), HMAC_KEY (la misma de la API), SIMULAR=0
```

## 4. Probar

```bash
python nodo_mqtt.py
```

Se debe ver `[HW] DHT11 leído con ...`, `[MQTT] conectado a AWS IoT Core` y líneas `[TX] {...}` con la temperatura y humedad reales.
Recuerda iniciar el Learner Lab antes de probar.

Si el DHT11 falla casi siempre con adafruit, usar el driver del kernel:

```bash
echo "dtoverlay=dht11,gpiopin=4" | sudo tee -a /boot/firmware/config.txt
sudo reboot
```

Con `DHT_MODO=auto` el nodo lo detecta solo.

## 5. Que inicie solo al encender

Editar `nodo-iot.service` (cambiar `pi` por tu usuario) y luego:

```bash
sudo cp nodo-iot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nodo-iot
journalctl -u nodo-iot -f
```

## Actuadores opcionales

Si conectan un LED o un módulo relé para un ventilador, pongan su número de GPIO en `LED_PIN` / `VENTILADOR_PIN` del `.env`. Los switches de la app los encenderán de verdad. Sin pin, el estado solo se refleja en la app.
