# IA Local DOS

IA Local DOS es una aplicación de escritorio en Python/Tkinter con estética de terminal DOS. Esta versión queda reducida a un chat local liviano para modelos de OpenAI, con conversaciones persistidas en SQLite, selección clara de modelo, respuestas por streaming y panel de uso diario para el tier gratuito configurado.

Esta documentación está pensada para humanos y agentes. **Regla importante:** si un cambio modifica flujos, contratos, configuración o comportamiento, actualiza esta documentación en el mismo PR.

## Estructura rápida

| Ruta | Responsabilidad |
| --- | --- |
| `config.json` | Modelos OpenAI permitidos, cuotas, timeouts, límites de salida y actualización automática. |
| `_run_modular.py` | Entrada de ejecución de la app modular. |
| `portable_launcher.py` | Lanzador Windows: actualiza el código y abre la app sin tocar datos personales. |
| `scripts/build_portable.ps1` | Construye el ZIP portable de Windows con PyInstaller. |
| `ia_local_dos/ui/app.py` | `LocalAIApp`: estado principal, construcción/cableado de UI, streaming, uso y actualizaciones. |
| `ia_local_dos/ui/*` | Componentes visuales: sidebar, toolbar, transcript, composer, uso y system prompt. |
| `ia_local_dos/providers/*` | Llamadas HTTP/SSE a OpenAI y métricas de uso/costos de organización. |
| `ia_local_dos/database/db.py` | SQLite local: conversaciones y mensajes. |

## Configuración

La configuración vive en `config.json`:

- `providers`: solo proveedores OpenAI agrupados por cuota diaria estimada.
- `generation`: temperatura, límites de tokens, timeout, historial local y compacción de contexto para Responses API.
- `usage`: consultas de uso/costos de OpenAI por modelo y cálculo contra los límites del tier gratuito configurado.
- `updates`: comprobación automática mediante Git.

Variables de entorno relevantes:

- `OPENAI_API_KEY` para enviar chats.
- `OPENAI_ADMIN_KEY` para consultar uso/costos de organización.

En la edición portable, la primera ejecución solicita `OPENAI_API_KEY` y ofrece
configurar opcionalmente `OPENAI_ADMIN_KEY`. Ambas se guardan únicamente en
`userdata/secrets.env`; la decisión de omitir Usage queda en
`userdata/preferences.json`. Esa carpeta también contiene `chats.db` y los logs
y nunca forma parte de una actualización del programa.

## Chat OpenAI

- La app guarda conversaciones y mensajes localmente en `data/chats.db`.
- El selector superior permite cambiar entre grupos de cuota y modelos OpenAI permitidos.
- No se incluyen proveedores externos, modelos Codex, modelos nano/micro ni fallbacks legacy.
- Las respuestas se solicitan con streaming para entregar fragmentos en pantalla mientras llegan.
- Para modelos OpenAI se usa estado remoto con `previous_response_id` cuando la respuesta anterior terminó completa; para el prompt actual se envía solo el mensaje nuevo más la instrucción de sistema, reduciendo payload y latencia.
- El techo de salida se elige desde presets pequeños para equilibrar costo/rendimiento.

## Uso y cuotas

El panel **[ DETALLE ]** consulta los endpoints de Usage/Costs de OpenAI con `OPENAI_ADMIN_KEY`, agrupa consumo por los modelos configurados en cada proveedor y muestra porcentaje usado respecto a:

- `OPENAI [L1 250K/DIA]`: 250.000 tokens diarios.
- `OPENAI [L2 2.5M/DIA]`: 2.500.000 tokens diarios.

Los porcentajes son estimaciones basadas en tokens de entrada + salida reportados por OpenAI para el día UTC actual. Los datos corresponden a toda la organización asociada a la Admin API Key, no solo a este computador, y los límites L1/L2 son valores configurados por la app, no límites descargados desde OpenAI. La barra se refresca periódicamente y se pospone mientras hay una generación activa para priorizar la respuesta. Si la Admin key se omitió al inicio, puede configurarse después desde **[ DETALLE ] → [ CONFIGURAR CLAVE ]** sin afectar el chat.

## Edición portable de Windows

Ejecuta `powershell -ExecutionPolicy Bypass -File scripts/build_portable.ps1`
para generar `release/IA_Local_DOS_Portable_Windows.zip`. La persona que lo
recibe solo debe descomprimirlo completo y abrir `IA_Local_DOS.exe`; no necesita
instalar Python ni Git.

La distribución mantiene tres piezas separadas:

- `IA_Local_DOS.exe`: lanzador estable construido con PyInstaller.
- `app/`: copia reemplazable del código de la rama configurada.
- `userdata/`: conversaciones, claves y logs persistentes.

Al iniciar, el lanzador consulta el commit más reciente, descarga el ZIP de la
rama, valida su estructura y cambia `app/` mediante staging y respaldo. Si la
red o la actualización fallan, conserva la versión instalada y abre la app. La
carpeta `userdata/` no se reemplaza ni se elimina.

El repositorio público `willem326/IA_Local_DOS` permite actualizar sin token de
GitHub. No incrustes tokens personales dentro del ZIP que se distribuye.

## Ejecución desde un clon Git

Si `updates.enabled` está activo, al iniciar la app se ejecuta en segundo plano:

1. `git fetch --quiet`.
2. Comparación de `HEAD` con `@{u}`.
3. `git pull --ff-only --quiet` solo cuando la rama local puede avanzar en fast-forward.

Si se instala una versión nueva, la app muestra el estado y se cierra de forma ordenada para que el usuario la abra de nuevo con el código actualizado. Si no hay upstream o el avance no es fast-forward, solo muestra el estado y no toca archivos.

Este flujo Git se desactiva en la edición portable porque el lanzador realiza la
actualización antes de importar la aplicación.

## Guía para agentes futuros

- Actualiza documentación siempre que cambies comportamiento.
- Mantén la app enfocada en chat OpenAI liviano; no reintroduzcas modo programación, OpenCode, proveedores externos ni fallbacks antiguos sin una decisión explícita.
- No bloquees el hilo Tkinter. Para tareas lentas usa threads y sincroniza UI con `root.after`/cola de eventos.
- Cuando agregues campos a SQLite, conserva migraciones idempotentes en `_initialize`.
- Usa `rg` para buscar; evita recorridos recursivos lentos.
