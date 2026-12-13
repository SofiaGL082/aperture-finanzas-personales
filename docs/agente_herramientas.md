# Agente LangChain de consultas

El router reconoce analisis para metas y consultas combinadas. El agente usa
ChatOllama.bind_tools y un bucle de AIMessage.tool_calls -> StructuredTool.invoke
-> ToolMessage -> nueva decisión del modelo. Puede elegir varias herramientas en
un turno o encadenarlas en turnos. Máximo tres decisiones y seis llamadas por turno;
las consultas repetidas no se vuelven a ejecutar. No es solo un clasificador de intención.

Herramientas: consultar_gastos, consultar_pagos_pendientes, consultar_metas.
Todas cierran sobre repositorio, usuario activo, fecha y pregunta del servidor.
No se reenvían argumentos del modelo a las funciones: cualquier parámetro generado
se descarta. Usuario, periodo y cifras se obtienen en servidor, no del modelo.
La traza indica si se descartaron argumentos.
El periodo de gastos se resuelve mediante el analizador temporal existente.

La prosa final libre del LLM se descarta: la UI renderiza directamente el resultado
validado de las herramientas, con formato monetario del perfil. Se muestra una
traza de herramientas desplegable, no razonamiento interno. Si no llama ninguna,
se indica que no se obtuvieron datos. Errores y límite se anuncian sin inventar
consultas ni ocultar las que faltan. No se promete que el modelo siempre consulte
todo: el usuario ve exactamente qué se consultó.

No se expone ninguna herramienta de escritura. Los registros siguen en el flujo
anterior de borrador y confirmación. No se calcula dinero futuro disponible
restando obligaciones a un balance pasado: podría duplicar gastos ya registrados.
No se reutiliza el mismo ahorro en varias metas ni se convierte saldo declarado en
saldo bancario verificado. Sin auth, el selector de perfiles no garantiza privacidad
entre personas que compartan una instalación; mantener uso local con datos propios.

Verificación: 143 pruebas pasan. Pruebas de pasos sucesivos, ToolMessage, aislamiento,
parámetros no permitidos, herramientas de escritura bloqueadas y prosa inventada
omitida. AppTest: pregunta combinada renderiza las tres secciones sin excepciones
con motor controlado y base temporal. No se ha verificado este cambio en navegador
real ni lector de pantalla. La prueba real con Qwen se documenta por separado en
reports/agente_herramientas/verificacion_real.json cuando finaliza correctamente.

Referencia oficial: https://reference.langchain.com/python/langchain-core/messages/tool/ToolMessage
https://github.com/langchain-ai/docs/blob/main/src/oss/langchain/models.mdx

## Prueba real completada

Qwen2.5:7b eligió las tres herramientas para la pregunta combinada; todas finalizaron
sin errores en el primer paso. Se verificaron arriendo y meta de un perfil QA en
memoria, sin crear movimientos ni cambiar obligaciones/metas. El router también
clasificó la pregunta como analisis. Evidencia en verificacion_real.json.
El primer ensayo detectó parámetros espurios en consultar_gastos y fue bloqueado;
se corrigió descartando siempre argumentos del modelo antes de ejecutar cualquier
herramienta. El segundo ensayo confirmó las tres consultas sin errores.
El modelo local puede tardar; las pruebas controladas no sustituyen esta prueba real.

## Verificación en navegador real

Comprobadas las tres consultas y sus importes en una copia QA en COP, con meta
ficticia. Gastos 85.000 COP, arriendo pendiente 900.000 COP y meta con faltante
1.100.000 COP. Tres herramientas OK en la traza. Comparación SHA-256 del volcado
SQL confirma que la consulta no cambió la copia QA; la base demo original conserva
su hash. No se abrió la base personal. Evidencia en verificacion_navegador.json.
