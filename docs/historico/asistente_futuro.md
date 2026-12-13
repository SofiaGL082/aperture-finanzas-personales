# Asistente con herramientas: etapa posterior

Propuesta, todavía sin implementar. No sustituye la evaluación predictiva.

LangChain puede coordinar un LLM y funciones Python ya existentes. El flujo sería:
pregunta del usuario -> selección de herramienta -> validación de argumentos ->
cálculo en Python -> resultado JSON -> explicación. El número mostrado se conserva
del resultado de la herramienta, junto con periodo, moneda, fuente y limitaciones.

Herramientas previstas:
- consultar_resumen(periodo, categoria): acceso a consultas predefinidas del repositorio.
- proyectar_flujo(horizonte): valida historial, moneda, escala y modelo habilitado.
- simular_recorte(categoria, porcentaje): calcula escenarios explícitos, no causalidad.
- explicar_metodo(): devuelve la ficha y resultados verificables del experimento.

No exponer SQL arbitrario ni escritura/borrado de movimientos. La identidad se fija
en el servidor; el LLM no elige otro usuario. Los perfiles actuales no son cuentas
autenticadas y no permiten publicar datos reales en una demo multiusuario segura.
Con historial insuficiente, la herramienta devuelve estado no_disponible o una
referencia explícitamente identificada; nunca una cifra improvisada por el LLM.
No enviar extractos completos a servicios externos por defecto.

Respuesta estructurada propuesta: estado, explicacion, resultados, moneda,
periodo, metodo, datos_suficientes, limitaciones. La interfaz comprueba y muestra
los resultados de herramientas directamente. El texto libre del LLM no constituye
una fuente fiable de números. Evaluar consultas, exactitud numérica, selección de
herramientas, privacidad, abstención y tiempo de respuesta con preguntas preparadas.

Un modelo local es una opción sin coste por llamada, sujeta al equipo disponible.
No instalar dependencias ni seleccionar proveedor hasta cerrar la fase predictiva.
RAG se reservaría para documentos de metodología o educación financiera; no para
sumar transacciones ni calcular proyecciones.

Fuentes de referencia:
- https://docs.langchain.com/oss/python/langchain/agents
- https://docs.langchain.com/oss/python/langchain/structured-output
