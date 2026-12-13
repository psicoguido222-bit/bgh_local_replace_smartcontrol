# BGH Local

Integración local para aires BGH con módulo WiFi (protocolo HabeetatIP de Solidmation).
Reemplaza a `bgh_smart` y a `bgh_extras`. Sin nube, sin internet.

## Qué hace (v0.3.0)

- **Entidad `climate`**: apagado, frío, calor, deshumidificar, ventilar y automático; ventilador bajo, medio, alto y automático; temperatura objetivo de 17 a 30 °C.
- **Estado real** del aire (modo, ventilador, temperatura ambiente y objetivo): llega por broadcast en el puerto 20911 cuando cambia algo (también con el control remoto), y se pide cada 20 s. Si el aire no responde en 75 s, la entidad pasa a no disponible.
- **Swing y turbo** (preset `boost`, solo en frío, como en la app). El módulo no informa su estado: se asume según lo que mandó Home Assistant y se restaura al reiniciar.
- **Sigue al aire por MAC**: si el router le cambia la IP, la integración la toma del próximo reporte.
- **Botón de diagnóstico** "Buscar redes WiFi (prueba)": experimental, para ver si el módulo responde al escaneo.

## Qué no hace

- **Eco, Sleep, Display (LED) y Direct**: no hay forma conocida de mandarlos por WiFi. La app no los usa y el comando IR (0x30) no tiene formato conocido. No se crean entidades que no harían nada.
- **Cambiar la red WiFi del aire**: pendiente.

## Instalación

1. Quitar `bgh_smart` y `bgh_extras` (Configuración → Dispositivos y servicios → eliminar, y borrar sus carpetas). `bgh_smart` ocupa el puerto 20911: con las dos instaladas, BGH Local queda en "reintentando".
2. Copiar `custom_components/bgh_local` a `config/custom_components/` (Samba) y reiniciar Home Assistant.
3. Agregar la integración **BGH Local** con la IP y la MAC del módulo WiFi del aire (la MAC figura en el router o en el primer reporte de estado).

## Protocolo

| Qué | Bytes |
|---|---|
| Cabecera (17) | `00` · MAC origen `000000000000` · MAC del aire · secuencia · `00` · `01` · CommandID |
| Modo/vent./temp. | CommandID `61` + modo, ventilador, flags, temp×100 (LE). 22 bytes en total |
| Swing / turbo | CommandID `62` + `51` / `71` (alternan) |
| Pedido de estado | `00000000000000accf23aa3190590001e4` (el que usa bgh_smart; tu aire lo responde) |
| Reporte de estado (29) | `00` · MAC del aire · `ffffffffffff` · seq · `01 00 fd 06` · modo · vent. · flags · temp. actual · temp. objetivo · `00000000` |

Modos: 0 apagado, 1 frío, 2 calor, 3 deshumidificar, 4 ventilar, 0xFE automático.
Ventilador: 1 bajo, 2 medio, 3 alto, 0xFE automático.
En flags se reenvía lo que vino en el último reporte, como hace la app.

Fuentes: constantes de la app Smart Control (`SolidApp.dll`, clase `HabeetatIP`), capturas en el aire real y el código de `firtman/bgh_smart`.

## Pruebas

```
python3 -m unittest tests.test_protocol -v                 # protocolo, sin Home Assistant
pip install pytest-homeassistant-custom-component
pytest                                                        # con Home Assistant real y un aire simulado
```
