"""Constantes de BGH Local. Sin dependencias de Home Assistant (testeable aparte).

Fuentes de los valores:
- App Smart Control (SolidApp.dll, clase HabeetatIP): CommandID, modos, ventilador, flags.
- Capturas en un aire real y la integración bgh_smart, que funciona con él.
"""

DOMAIN = "bgh_local"

CONF_HOST = "host"
CONF_MAC = "mac"
CONF_NAME = "name"

DEFAULT_NAME = "Aire BGH"

# UDP
UDP_PORT_COMMAND = 20910   # HA -> módulo
UDP_PORT_STATUS = 20911    # módulo -> broadcast (estado, ACK, mensajes IR-CMD)
DESTINATION_ENDPOINT = 0x01

# Cabecera: versión(1) | MAC origen(6) | MAC destino(6) | seq | ep origen | ep destino | CommandID
HEADER_LEN = 17

# CommandID (HabeetatIP)
CMD_SET_MODE = 0x61        # HA_cmd_HVAC_SetMode: modo, ventilador, flags, temperatura
CMD_HVAC = 0x62            # HA_cmd_HVAC_Command: toggles de 1 byte
CMD_POLL = 0xE4            # HA_POLL: pide que el módulo publique su estado
CMD_STATUS = 0xFD          # HA_STATUS: reporte de estado
STATUS_TYPE_HVAC = 0x06    # byte 17 del reporte

# Pedido de estado que usa bgh_smart y que el aire respondió en la prueba.
# Lleva el ID del aire de ejemplo del autor; el módulo responde igual (verificado).
# El byte 13 es la secuencia: hay que cambiarla en cada pedido, porque el módulo
# ignora un paquete con la misma secuencia que el anterior.
POLL_PACKET = bytes.fromhex("00000000000000accf23aa3190590001e4")
POLL_SEQ_INDEX = 13

# Toggles (0x62). Swing (0x51) y turbo (0x71) probados en tu aire.
HVAC_TOGGLE_SWING = 0x51   # HVAC_CMD_SWING_HORIZONTAL_TOGGLE
HVAC_TOGGLE_TURBO = 0x71   # HVAC_CMD_TURBO_TOGGLE

# Reporte de estado: 29 bytes. Modo en 18, ventilador 19, flags 20,
# temp. actual 21-22, temp. objetivo 23-24 (little endian, ÷100).
STATUS_LEN = 29
STATUS_OFFSET = 18

# Modos (HVAC_MODE_*)
MODULE_MODE_OFF = 0x00
MODULE_MODE_COOL = 0x01
MODULE_MODE_HEAT = 0x02
MODULE_MODE_DRY = 0x03
MODULE_MODE_FAN = 0x04
MODULE_MODE_AUTO = 0xFE

# Ventilador (HVAC_FAN_MODE_*)
MODULE_FAN_LOW = 0x01
MODULE_FAN_MEDIUM = 0x02
MODULE_FAN_HIGH = 0x03
MODULE_FAN_AUTO = 0xFE

# Rango acordado para el aire y la tarjeta
MIN_TEMP = 17
MAX_TEMP = 30

# Tiempos
POLL_INTERVAL = 20         # s entre pedidos de estado
STALE_AFTER = 120          # s sin noticias del aire -> entidad no disponible
COMMAND_PAUSE = 0.5        # s tras cada comando (el módulo pierde comandos muy seguidos)

# Escaneo WiFi (experimental, solo diagnóstico; sin respuesta confirmada)
CMD_JOIN = 0xA1
JOIN_SUBCMD_SCAN = 0x05

# Códigos del control remoto (Coolix, sin los bytes inversos), capturados en el aire.
# El módulo los publica en 20911 como texto ("IR-CMD <n> ..." o ">> ..., ...").
IR_CODES = {
    "swing": bytes.fromhex("b26be0"),    # alterna swing
    "turbo": bytes.fromhex("b5f5a2"),    # alterna turbo
    "led": bytes.fromhex("b5f5a5"),      # alterna el display
    "eco_on": bytes.fromhex("b5f582"),   # eco encendido
    "eco_off": bytes.fromhex("b5f583"),  # eco apagado
    "sleep": bytes.fromhex("b2e003"),    # sleep (va seguido del estado completo)
    "direct": bytes.fromhex("b20fe0"),   # mueve el deflector un paso
}
ECHO_WINDOW = 3.0          # s: ignora el eco del módulo tras un toggle mandado por HA
DUPLICATE_WINDOW = 2.0     # s: el módulo a veces repite el mismo mensaje

# Respuestas del módulo
CMD_ALARM = 0xF4           # alarma: byte 17 = código
CMD_GET_VERSION = 0xE1     # pide modelo y firmware (verificado: "BGH-7032,1.0.0.0")
CMD_VERSION = 0xF1         # respuesta con el texto de versión
CMD_TEXT = 0xF5            # mensaje de texto del módulo (">> ...", "IR-CMD ...", alarmas)
CMD_ACK = 0x80             # el módulo aceptó el comando
ALARM_CODES = {0x04: "comando incorrecto (no soportado)", 0x07: "parámetro incorrecto (formato)"}
JOIN_SUBCMD_SCAN_RESPONSE = 0x06
SCAN_ITEM_LEN = 54

DISCOVERY_TARGET = "255.255.255.255"
DISCOVERY_TIMEOUT = 4.0

# Canal AT de los módulos Hi-Flying (UDP 48899). Solo se usan comandos de LECTURA.
AT_PORT = 48899
AT_PASSWORD = b"HF-A11ASSISTHREAD"   # contraseña de fábrica del canal; BGH pudo cambiarla
WIFI_READ_INTERVAL = 300            # s entre lecturas de red y señal
AT_WIFI_COMMANDS = ("AT+WSLK", "AT+WSLQ")
AT_READ_COMMANDS = {                  # lista cerrada: nunca se manda un comando que escriba
    "AT+WSLK": "Red conectada",
    "AT+WSLQ": "Señal",
    "AT+WEBU": "Usuario y contraseña de la página web",
    "AT+VER": "Firmware del módulo WiFi",
}
