# Privacy Filter sandbox: auditoría técnica

Fecha: 2026-12-15

Alcance: `sandbox_app.py`, `index.html`, documentación operativa y estado de mantenimiento del host Ubuntu 24.04.5 LTS. Tres rondas independientes por superficie. No se procesaron datos reales ni se reactivó el demo.

## Ronda 1 — API y manejo de errores

- **Bug confirmado (media):** cualquier excepción de validación, carga/inferencia del modelo o serialización acaba como HTTP 400. Los fallos internos se presentan como errores del cliente, dificultando diagnóstico y reintentos.
- **Riesgo de información (bajo):** el texto de `str(exc)` se devuelve al cliente. No se observó eco deliberado del texto enviado, pero mensajes de bibliotecas pueden revelar rutas o detalles del host.
- **Reparación sugerida:** separar validación (400) de fallos internos (500/503), devolver mensajes genéricos al cliente y conservar diagnóstico saneado solo en logs locales.

## Ronda 2 — Flujo de interfaz y contrato

- **Inconsistencia UX (baja):** el botón permite enviar texto vacío; la interfaz borra el resultado anterior antes de recibir el rechazo del servidor y muestra el mensaje de excepción directamente.
- La salida usa `textContent`, no HTML, lo que evita interpretar como marcado el contenido devuelto. `fetch` comprueba `response.ok` y el contrato actual de éxito concuerda con los ejemplos de salida documentados.
- **Reparación sugerida:** deshabilitar/validar el envío vacío en el navegador, preservar el resultado anterior hasta respuesta válida y presentar errores breves sin detalles internos.

## Ronda 3 — Operación, exposición y rendimiento

- **Riesgo condicionado (alto si se expone):** `HOST` puede sobrescribir el loopback y el servidor no incorpora autenticación ni TLS. No debe publicarse directamente en LAN/Internet ni recibir datos reales; para acceso remoto se requiere una capa autenticada y cifrada.
- **Oportunidad de optimización (media):** `ThreadingHTTPServer` crea un hilo por conexión y la inferencia CPU no tiene límite de concurrencia. Varias solicitudes simultáneas pueden elevar carga y latencia; conviene aplicar backpressure o un límite de inferencias.
- Límites de cuerpo (512 KiB) y texto (100.000 caracteres), caché de instancia por modo y bloqueo de carga del modelo están presentes. El modelo es lazy; `/health` solo informa disponibilidad HTTP, no que el modelo haya cargado.
- **Estado observado:** demo detenido según `LOCAL-DEMO-STATUS.md`; puerto 7860 no aparece escuchando en el host. No se modificó ni inició el servicio.

## Estado del host

- Ubuntu 24.04.5 LTS; `apt-daily-upgrade.timer` y `unattended-upgrades` habilitados/activos.
- La consulta de paquetes actualizables no reportó pendientes. El registro confirma que el 2026-12-15 se instalaron actualizaciones; el host programa actualización automática diaria.
- Se detectó `/var/run/reboot-required`. No se reinició el host: hacerlo interrumpiría servicios y queda pendiente coordinar una ventana.
- Revisión de mantenimiento propuesta: semanal, solo lectura, para informar paquetes pendientes, estado de unattended-upgrades, unidades fallidas, espacio en disco y necesidad de reinicio. Cualquier acción que pueda reiniciar servicios se deja para intervención explícita.

## Límites de esta auditoría

Es revisión estática y operacional de tres rondas; no se cargó el modelo ni se ejercitaron rutas con solicitudes reales. Por tanto, concurrencia efectiva, comportamiento de inferencia y compatibilidad de modelos no quedan probados. Recomendaciones son hallazgos a priorizar, no garantías de ausencia de otros defectos.

## Seguimiento de Ronda 1 — corrección aplicada

- La fuga de `str(exc)` se corrigió en `sandbox_app.py`: validaciones de solicitud usan una excepción específica y conservan HTTP 400; errores inesperados devuelven HTTP 500 con mensaje genérico. El log local registra únicamente el tipo de excepción, no su mensaje, porque este puede contener datos del usuario.
- Prueba de regresión en `tests/test_sandbox_app.py`: RED confirmó antes del arreglo que el secreto sintético aparecía en la respuesta HTTP 400; GREEN confirmó HTTP 500 genérico sin el secreto y HTTP 400 para texto vacío. Ejecutada con `python3 -m unittest discover -s tests -v` (2 pruebas OK). No requiere pytest ni carga OPF/torch.
- Sin inicio del servidor ni cambios de exposición del puerto. Los hallazgos de interfaz (validación previa del campo vacío, copiar/limpiar y advertencia sobre salida con texto original) quedan pendientes; la posible duplicación de memoria entre modos no fue medida y no se optimizó.
