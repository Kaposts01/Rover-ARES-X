# R24: contratos nuevos de la API y del motor (comentarios del evaluador)

Cambios en la rama `r24/motor`. Todo lo que no figura aquí sigue como en `R23_contratos_api.md`.

## Temperatura interna y el difuso (error serio del evaluador)

**Causa.** `Partida._inferir_con_juego` solo pasaba la T_int al difuso si `termico.ABORTO_TERMICO_ACTIVO` estaba encendida (apagada por
defecto desde ev3-d88): el difuso recibía siempre 0 °C. **Cambio.** La inyección es siempre (partida jugable con modelo térmico), en el
paso de juego y en la sugerencia; la bandera solo controla el aborto.

- `GET /ia/paso` → `difuso.entradas.temperatura` = la T_int real con que se decidió ese paso (°C, sin recortar). El universo del difuso va de
  -80 a 80 °C: por encima de 80 °C la fusificación satura (80 °C ya es «caliente» con fuerza 1). La tolerancia del vehículo (60 °C) cae dentro
  del universo, así que no hace falta reescalar. `GET /difuso` (laboratorio) sigue usando la temperatura que se le pide.
- Conjunto «caliente» de `difuso.PUNTOS_ENTRADA`: de `[10, 35, 80, 80]` a `[30, 50, 80, 80]`. Con 10 °C la T_int inicial (20 °C) activaba R10 en
  Marte y Tierra; ahora Marte y Tierra no cambian (medido: 60 de 60 partidas idénticas, ver informe).
- **Qué enfría de verdad.** El difuso (R10: calor → «moderada») baja la velocidad, pero en `termico.py` ir más lento no baja la T_int: solo la
  sombra (a lo sumo hasta 40 °C) enfría, y en una ruta larga casi no hay. Se añadió la mínima coherente: **pausa de enfriamiento** decidida
  por el supervisor (`Partida._supervisar_temperatura`). En un planeta con modelo caliente (Mercurio, Venus), si avanzar un paso más llevaría
  la T_int a menos de `termico.MARGEN_TOLERANCIA` (2 °C) de la tolerancia, el vehículo se detiene con el parasol y los radiadores desplegados
  hasta bajar de `termico.T_REANUDAR` (38 °C). Supuestos de simulación: la T_int cae hacia 30 °C con rapidez 0,15 por paso; la pausa no gasta
  batería. En Marte y Tierra la T_int no pasa de 25 °C: no hay pausas.
  Las pausas aparecen en la bitácora como acción `enfriar` (motivo `T-ENFRIAR`, que el narrador y el reporte traducen) y no cuentan para las
  ventanas de tiempo de los sitios (`Partida.reloj_mision()` = pasos − pausas): decisión de juego para que el calor no cueste también la ciencia.
- `pasos_sobre_tolerancia` pasa a ser el total de la partida (antes solo la racha de pasos seguidos, que volvía a 0 al bajar y subestimaba el
  castigo de 20 puntos por paso). El aborto sigue usando la racha (`termico.pasos_sobre_tolerancia`).
- `GET /estado` nuevo: `pausas_enfriamiento` (int). `GET /ia/paso` → `supervisor.detalle` (texto) cuando la acción es `enfriar` o `recargar`.

## `cumplida_con_dano` en `GET /estado` y en las fichas de `/comparar`

```
cumplida_con_dano: null | { pasos_sobre_tolerancia: int, texto: "Misión cumplida, pero la temperatura interna estuvo 53 pasos sobre la
                            tolerancia de 60 °C: el equipo se dañó y el puntaje lo descuenta (1060 puntos)" }
```
Solo con `estado == "EXITO"` y al menos un paso sobre la tolerancia. La regla de victoria no cambia: es un aviso para que la interfaz no celebre
sin explicar. Las fichas de `/comparar` traen además `pasos_sobre_tolerancia`.

## `causa_final` en `GET /estado`, en las fichas de `/comparar` y en el reporte HTML

```
causa_final: null | { codigo: string, texto: string }
```
`null` con la misión en curso o cumplida. El `texto` está en español y se muestra tal cual (el `codigo` es para la lógica, no para mostrar).

| codigo | cuándo | texto de ejemplo |
|---|---|---|
| `BATERIA_AGOTADA` | `FRACASO` con batería 0 | «Se agotó la batería en el paso 143, a 6 celdas de la base más cercana» (o «en una base de recarga», «del refugio» si no hay bases) |
| `CAIDA_BARRANCO` | la celda del vehículo es un barranco | «Cayó a un barranco en fila 7, columna 11» |
| `MODO_SEGURO` | estado `MODO_SEGURO` | «Modo seguro en el paso 40: un sensor falló y el supervisor puso al vehículo en modo seguro» |
| `SIN_RUTA` | estado `SIN_RUTA` | «Sin ruta posible hacia los 3 sitios que faltaban con el mapa conocido (paso 88)» |
| `DRONES_PENDIENTES`, `SIN_PLAN`, `BATERIA_INSUFICIENTE`, `SIN_RUTA` | `FRACASO` con el aviso del motor | el aviso mismo («Batería insuficiente para llegar a los sitios científicos restantes») |
| `FRACASO` | `FRACASO` sin causa registrada | «La misión terminó en fracaso en el paso N sin una causa registrada» |
| `LIMITE_PASOS` | solo en `/comparar`: el lado se cortó por el tope de pasos | «No terminó en 600 pasos: la comparación se cortó» |

El reporte (`/reporte.html`) trae las filas «Causa del fracaso», «Aviso de la misión cumplida» y «Pasos sobre la tolerancia térmica · pausas de
enfriamiento».

## Récords con versión del puntaje

- `juego.puntaje.VERSION_PUNTAJE` (hoy `2`). Cada récord nuevo guarda `version_puntaje`. Un récord sin el campo es de la versión 1 (la fórmula
  con bono por veto de antes de R23b; el de 1027 puntos).
- `GET /records` lista por defecto **solo la versión actual** en `mejores` y `records`; los demás salen en `anteriores` (ordenados como los
  actuales) con su `version_puntaje` (1 si faltaba). Nuevos campos de la respuesta: `version_puntaje` (la actual), `anteriores`,
  `total_anteriores`. `?incluir_anteriores=1` los mezcla en `mejores` y `records`. `total` sigue siendo todo lo guardado.
- `POST /records/registrar`: el récord y el `puesto` se calculan solo contra la misma versión; un récord antiguo ya no bloquea al nuevo. El
  archivo del usuario no se borra ni se reescribe: solo se añade.

## Detalles menores

- Evento «batería baja» (`POST /evento`): fija `BATERIA_BAJA` = **15 %** de la capacidad (antes 15 unidades del motor: con la capacidad de la
  partida jugable el panel mostraba 4,6 %). El mensaje: «batería fijada en 15,0 % de la capacidad» (coma decimal y «%» como el panel).
- Parada de recarga: es la regla de reserva de `_conviene_recargar` (la batería no cubre lo que falta de la misión con el margen de desvío ×1,3
  y la reserva), no un defecto. Ahora se explica: aviso y `/ia/paso` → `supervisor.detalle` = «Recarga planificada: quedan 65 % de batería, y lo
  que falta de la misión (unas 70 celdas, con el margen de desvío) pide 66 %». `Partida.motivo_recarga` guarda las cifras.
- Textos sin códigos internos: el aviso de exceso térmico ya no empieza con `T-SOBRE-TOLERANCIA`; `api/narrador.texto_motivo` humaniza cualquier
  código sin traducción (nunca se muestra tal cual) y se tradujeron `T-ENFRIAR`, `RECARGA`, `CAZA-DRON-BFS`, `D-HIELO`, `D-VIENTO`,
  `FALTAN-OBJETIVOS`. `difuso.texto_regla` usa «inclinación», «batería», «crítica», «rápida», «fría».
- `GET /comparacion`: `info` y cada entrada de `escenarios_info` traen siempre `titulo` (legible, nunca el nombre interno). El JSON del escenario
  `exigente` decía «las 20 semillas» con 100: corregido a «92 de 100 semillas» (solo el texto de `info`; las corridas no se regeneraron).
