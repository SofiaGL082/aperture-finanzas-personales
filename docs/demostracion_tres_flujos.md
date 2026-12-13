# Tres demostraciones del asistente

Usar **Explorar un ejemplo**. Las consultas no guardan movimientos ni metas. La memoria dura la sesión y se borra con **Limpiar conversación**, al salir o al cambiar de perfil.

## 1. Preparar un gasto y aclarar su categoría

En Sara · COP:

1. Escribir «gasté 40k en Claro».
2. Responder «es un plan de celular». Debe conservar Claro y 40.000 COP y sugerir Vivienda y servicios.
3. Revisar el formulario. Sin marcar la casilla, Confirmar y guardar debe bloquear la operación.
4. Pulsar Descartar para una demo sin escrituras.
5. Probar «me gasté 25.000 en McDonald’s»: Restaurantes y domicilios.

El guardado positivo se prueba automáticamente en SQLite en memoria, nunca en la base personal.

## 2. Consultar gastos, obligaciones y metas

En Sara · COP, escribir «Mis gastos de noviembre de 2026, mis pagos pendientes y mis metas».
Resultado: ingresos 1.500.000, gastos 1.000.000, balance 500.000 COP y meta Portátil con 1.100.000 pendientes. No tiene obligaciones programadas: la app debe decirlo, sin inventarlas. Escribir «y en febrero»: debe consultar febrero y advertir que no hay movimientos; esto no demuestra gasto real cero.

El ejemplo Finanzas personales · COP sí trae un arriendo ficticio pendiente. Los tests comprueban su consulta sin marcarlo pagado.

## 3. Simular una meta en varios turnos

En Estudiante · INR:

1. «Qué gastos podría reducir para comprar el portátil de mi meta, revisa los últimos tres meses».
2. «puedo ahorrar 3500 INR al mes».
3. «para el 30/06/2027».

Faltante: 19.000 INR. Se necesitan 6 aportes de 3.500 INR, empezando en enero de 2027. Alcanzaría en ese plazo bajo el supuesto de que el ahorro mensual ya queda libre después de gastos y obligaciones. No se suman recortes al ahorro declarado. El mínimo mensual es 3.166,67 INR. La meta persistida sigue sin fecha límite: el plazo es solo de la simulación.

Los porcentajes de recorte se aplican a una futura cesta equivalente al periodo consultado; no son ahorro mensual garantizado ni recuperan dinero gastado. Se protegen gastos esenciales y obligaciones.

## Validación y límites

Verificación en navegador el 13 de diciembre de 2026: aclaración de Claro 0,622 s, preparación de McDonald’s 0,463 s y aclaración del plazo 0,531 s. Son mediciones individuales de esta máquina, no un benchmark ni garantía para otros equipos.

Las rutas rápidas usan reglas de Python y herramientas StructuredTool de LangChain. La memoria es estructurada, no entrenamiento del modelo. Las preguntas no reconocidas siguen dependiendo del modelo local y pueden tardar. Los gastos rápidos admiten frases simples sin fechas o múltiples movimientos; las demás siguen la interpretación revisable existente. La app no realiza pagos bancarios ni verifica saldos.


## Demostrar la elección de herramientas por el modelo

En el ejemplo Finanzas personales · COP, abrir «¿Qué puedo pedir?» y marcar «Usar IA para elegir las consultas». Escribir: «Revisa mis gastos de este mes, mis pagos pendientes y mis metas. Solo consulta, no guardes cambios».

En la prueba real del 13 de diciembre de 2026, el modelo solicitó `consultar_gastos`, `consultar_pagos_pendientes` y `consultar_metas`. Abrir «Cómo se obtuvo esta respuesta»: cada llamada identifica el origen modelo de IA. No se simularon llamadas ni se sustituyeron por respuestas fijas. LangChain expone y ejecuta las herramientas; Python fija la identidad, consulta y calcula. La prosa numérica libre del modelo no se muestra. La opción no añade permisos de escritura.

Desmarcar la opción permite comparar con la ruta rápida para la misma pregunta. Las llamadas directas muestran origen orquestador Python. El modo con modelo es más lento y sus decisiones pueden variar: una pregunta previa indirecta se interpretó como un resumen y omitió obligaciones/metas; no se considera un acierto completo. La prueba del modelo real es distinta de las pruebas automáticas, que usan dobles de prueba para comprobar el protocolo y la seguridad.
