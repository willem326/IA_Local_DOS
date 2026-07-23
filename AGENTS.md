# AGENTS.md — guía rápida para agentes

## Regla permanente de documentación

**Si cambias cualquier flujo, contrato, configuración o comportamiento del repositorio, actualiza también la documentación relevante en este mismo PR.** Mantén sincronizados `README.md` y este archivo cuando modifiques chat, modelos, uso, SQLite, streaming o actualización automática.

## Contexto del proyecto

IA Local DOS es una aplicación de escritorio Tkinter con estética DOS. La versión actual está deliberadamente reducida a:

- **Chat OpenAI**: conversaciones locales guardadas en SQLite, modelos permitidos desde `config.json`, transcript/composer/sidebar y streaming de respuestas.
- **Uso del tier gratuito**: consulta de Usage/Costs de OpenAI con `OPENAI_ADMIN_KEY` y cálculo de consumo contra los grupos L1/L2 configurados.
- **Actualización automática**: comprobación Git en segundo plano y cierre ordenado después de aplicar un `git pull --ff-only`.

No hay modo programación, OpenCode, proveedores externos, modelos Codex, modelos nano/micro ni fallbacks legacy.

## Organización

- `ia_local_dos/ui/app.py`: clase `LocalAIApp`, estado principal, streaming, uso, cierre y auto-update.
- `ia_local_dos/ui/toolbar.py`: selector de proveedor/modelo, acciones de chat y resumen de uso.
- `ia_local_dos/ui/transcript.py`: render del transcript y actualización incremental del stream.
- `ia_local_dos/ui/usage_panel.py`: detalle de uso OpenAI.
- `ia_local_dos/providers/chat.py`: llamadas SSE a Chat Completions/Responses según configuración.
- `ia_local_dos/providers/usage.py`: consulta Usage/Costs de OpenAI y clasificación por cuotas.
- `ia_local_dos/database/db.py`: esquema SQLite de conversaciones y mensajes.
- `config.json`: OpenAI, modelos, cuotas, generación y actualizaciones.
- `portable_launcher.py`: bootstrap Windows que actualiza `app/`, preserva `userdata/` y ejecuta `_run_modular.py`.
- `scripts/build_portable.ps1`: empaquetado reproducible del ZIP portable.

## Reglas de diseño

- Mantén la UI liviana: no hagas trabajo lento en callbacks Tkinter; usa threads y comunica resultados por la cola de eventos.
- Preserva streaming para feedback visual durante la respuesta.
- Mantén los modelos limitados a OpenAI y a los grupos gratuitos configurados; no agregues Codex, nano/micro ni otros proveedores sin pedido explícito.
- Si cambias `providers` o `usage.quota_groups`, asegúrate de que los modelos usados para chat y para cálculo de cuota sigan sincronizados.
- Usage requiere una Admin API Key propia y representa la organización completa; las cuotas L1/L2 son estimaciones locales. El chat debe seguir funcionando cuando Usage se omite.
- Mantén `userdata/preferences.json` y `userdata/secrets.env` fuera del árbol actualizable y del repositorio.
- Si cambias auto-update, conserva el comportamiento seguro: solo fast-forward, ejecución en segundo plano y cierre ordenado después de actualizar.
- En modo portable, conserva la separación estricta entre código reemplazable (`app/`) y datos persistentes (`userdata/`). Nunca pongas conversaciones o secretos dentro del árbol que el lanzador reemplaza.
- El lanzador debe validar el ZIP, actualizar mediante staging/rollback y continuar con la versión instalada si la red falla.
- No agregues `try/except` alrededor de imports.
- Usa `rg` para buscar; evita recorridos recursivos lentos.
