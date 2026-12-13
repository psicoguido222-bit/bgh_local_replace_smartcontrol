# BGH Local

Integración local para aires BGH con módulo WiFi (protocolo HabeetatIP de Solidmation).
Reemplaza a `bgh_smart` y a `bgh_extras`. Sin nube, sin internet.

## Qué trae (v0.5.1)

**Aire (`climate`)**
- Apagado, frío, calor, deshumidificar, ventilar y automático; ventilador bajo, medio, alto y automático; temperatura de 17 a 30 °C.
- Swing y turbo (preset `boost`, solo en frío, como en la app oficial).
- Estado real (modo, ventilador, temperaturas): llega al instante cuando cambia, también si usás el control remoto, y se pide cada 20 s, con una secuencia nueva en cada pedido (el módulo ignora una repetida). Si el aire no manda nada en 2 minutos → no disponible.

**Sin desfase con el control remoto**
El aire no informa swing, turbo, eco, sleep ni display. Pero el módulo publica cada botón del control remoto (mensajes `IR-CMD`), y la integración los usa para corregir su estado:

| Botón del control | Código | Qué hace en Home Assistant |
|---|---|---|
| Swing | B2 6B E0 | Alterna el swing |
| Turbo | B5 F5 A2 | Alterna el turbo (solo en frío) |
| Eco | B5 F5 82 / 83 | Eco encendido / apagado |
| Sleep | B2 E0 03 | Sleep encendido; un estado sin ese código lo apaga (supuesto) |
| LED | B5 F5 A5 | Alterna el display |
| Direct | B2 0F E0 | Nada (mueve el deflector un paso) |

El módulo también publica un eco cuando Home Assistant manda swing o turbo: se ignora durante 3 s para no alternar dos veces. Si igual quedara al revés, los botones **Alternar swing** y **Alternar turbo** mandan el comando sin tocar el estado guardado.

**Otras entidades**
- `sensor` Temperatura ambiente.
- `binary_sensor` Eco, Sleep y Display: solo lectura, deducidos del control remoto. No hay forma conocida de mandarlos por WiFi.
- Botón de diagnóstico **Buscar redes WiFi (prueba)**: muestra en una notificación si el módulo responde al escaneo desde la red de casa (paso previo a "cambiar la red WiFi del aire").

**Descubrimiento**
- Al agregar la integración busca aires BGH en la red y los ofrece para elegir. Si no encuentra ninguno, se cargan IP y MAC a mano.
- Home Assistant avisa solo en *Dispositivos y servicios* cuando ve un módulo Hi-Flying (MAC `AC:CF:23…`) que responde como aire BGH.
- Se identifica por MAC: si el router le cambia la IP, la sigue sola.

**Servicio de diagnóstico `bgh_local.enviar_comando`**
Manda un comando cualquiera y muestra lo que responde el módulo (incluidas las alarmas `F4 04` "comando incorrecto" y `F4 07` "parámetro incorrecto"). Sirve para la prueba pendiente del comando infrarrojo crudo (`0x30`) con el LED, desde *Herramientas para desarrolladores → Acciones*:

| Prueba | command_id | payload |
|---|---|---|
| A: código con inversos | `30` | `b54af50aa55a` |
| B: solo los 3 bytes | `30` | `b5f5a5` |
| C: con largo adelante | `30` | `06b54af50aa55a` |

Si alguna apaga o prende el display, Eco, Sleep, LED y Direct se pueden agregar como controles.

## Instalación

1. Quitar `bgh_smart` y `bgh_extras`.
2. Marketplace → *Agregar desde enlace* con la URL de este repo, o copiar `custom_components/bgh_local` a `config/custom_components/` (Samba).
3. Reiniciar Home Assistant y agregar **BGH Local**.

## Tarjeta

Viene incluida (`custom_components/bgh_local/frontend/bgh-climate-card.js`, v2.3.0) y la integración la carga sola: no hace falta copiarla a `www` ni agregarla como recurso.

Para usarla: editar el panel → **Agregar tarjeta** → buscar **Aire BGH**. Se configura sola con el aire y sus sensores de Eco, Sleep y Display. A mano sería:

```yaml
type: custom:bgh-climate-card
entity: climate.aire_bgh
eco: binary_sensor.aire_bgh_eco
sleep: binary_sensor.aire_bgh_sleep
led: binary_sensor.aire_bgh_display
```

Si antes la agregaste como recurso (`/local/bgh-climate-card.js`), borrá ese recurso para que no se cargue una versión vieja.

## Protocolo

| Qué | Bytes |
|---|---|
| Cabecera (17) | `00` · MAC origen `000000000000` · MAC del aire · secuencia · `00` · `01` · CommandID |
| Modo/vent./temp. | `61` + modo, ventilador, flags, temp×100 (LE). 22 bytes |
| Swing / turbo | `62` + `51` / `71` (alternan) |
| Pedido de estado | `00000000000000accf23aa3190590001e4` (el de bgh_smart) |
| Estado (29) | `00` · MAC · `ffffffffffff` · seq · `01 00 fd 06` · modo · vent. · flags · temp. actual · temp. objetivo · `00000000` |
| Control remoto | cabecera con la MAC del aire + texto `IR-CMD <n>  b2 4d …` o `>> DESCRIPCIÓN, b2 …` |

Modos: 0 apagado, 1 frío, 2 calor, 3 deshumidificar, 4 ventilar, 0xFE automático. Ventilador: 1, 2, 3, 0xFE automático.

Fuentes: constantes de la app Smart Control (`SolidApp.dll`, clase `HabeetatIP`), capturas en un aire real y el código de `firtman/bgh_smart`.

## Pruebas

```
python3 -m unittest tests.test_protocol -v      # protocolo y mensajes del control, sin Home Assistant
pip install pytest-homeassistant-custom-component
pytest                                             # Home Assistant real + aire simulado
```
