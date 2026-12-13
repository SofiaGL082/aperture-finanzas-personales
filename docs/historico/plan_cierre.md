# Plan de cierre: predicción y demo con LangChain

Decisión del 12 de diciembre de 2026. Sin deep learning, nuevos datasets,
clasificadores, RAG, OCR, autenticación ni rediseño de la aplicación.
Este plan sustituye la ampliación de investigación sugerida en las propuestas
anteriores. La calibración adaptativa queda como trabajo futuro, sin ejecutar.

## Resultado que vamos a entregar

Una demo en Streamlit que permita consultar movimientos, explicar un resultado
predictivo real del experimento y simular un recorte mediante funciones Python.
El asistente coordina herramientas; no genera los números financieros.
La demostración predictiva usa un caso histórico de Berka en su unidad original;
no aplica automáticamente un modelo checo a gastos personales en COP.
Los registros y simulaciones personales conservan su moneda y su fuente propias.

## 1. Cerrar la investigación existente

- Congelar informes de validación, parámetros, hashes y limitaciones actuales.
- Conservar Ridge y referencias en el informe como comparaciones ya realizadas.
- Elegir un único caso para la demo: HGB absoluto, 3 meses de historia, horizonte
  de un mes. Criterio: mejor MAE macro en la cohorte propia para esa tarea.
  No afirmar superioridad universal ni transferencia a Colombia.
- Documentar que la calibración v1 mejora cobertura, pero no cumple de manera
  consistente el 80%. No mostrar intervalos como calibrados ni tiempos de metas
  derivados de ellos. Conservar resultados negativos en el informe.
- Prueba y 1998 siguen reservados según las instrucciones actuales. El cierre es
  de desarrollo y demo; la evaluación independiente final continúa pendiente.

Listo cuando: una ficha breve enlaza datos, división, tarea, MAE macro/global,
referencias, versión del experimento, limitaciones y estado de evaluación.
No se vuelve a buscar hiperparámetros ni a comparar métodos nuevos.

## 2. Preparar un caso predictivo auditable

Reutilizar una predicción de validación ya guardada, elegida por una regla fija
sin mirar el error: primer par cuenta/mes elegible al ordenar IDs y fechas.
Guardar referencia y hash del artefacto, cuenta seudónima, mes de origen,
variables conocidas entonces, horizonte, cifra predicha y unidad original.
No hace falta reentrenar ni desplegar un modelo para reproducir ese resultado.
La interfaz lo identifica como demostración histórica, no predicción en vivo.
El valor observado puede mostrarse aparte para comparar, nunca como entrada.

Listo cuando: la cifra visible coincide con el Parquet del experimento y el
programa verifica que ningún atributo requiera meses posteriores al origen.
No se aplica esa predicción al saldo ni a las metas de otro perfil.

## 3. Exponer solo tres herramientas Python

1. consultar_resumen(periodo, categoria opcional): usa core/reportes.py y las
   consultas del repositorio con el perfil fijado por la aplicación.
2. consultar_prediccion_demo(): devuelve el caso histórico congelado del paso 2.
3. simular_recorte(categoria, porcentaje): devuelve gasto de referencia, ahorro
   aritmético adicional y supuestos. Reutiliza core/recomendaciones.py cuando su
   contrato corresponda; no convierte un escenario en probabilidad causal.

Contratos estructurados: estado, datos, moneda/unidad, periodo, metodo, fuente,
supuestos y limitaciones. Los montos conservan unidades explícitas y operaciones
monetarias exactas. No se exponen SQL libre, ejecución de código ni escritura.
El usuario no puede cambiar de identidad pasando un ID en el chat.

Listo cuando: las tres herramientas funcionan sin LLM y pasan casos normales,
datos insuficientes, fechas inválidas y mezcla de monedas/fuentes.

## 4. Conectar un único agente LangChain

- Un solo modelo de lenguaje, sin multiagentes ni RAG.
- Probar primero un modelo local con soporte de herramientas en el equipo real;
  elegir uno solo después de verificar latencia y compatibilidad. No prometer
  gratuidad de una API externa ni rendimiento local sin comprobarlo.
- El agente elige entre las tres herramientas y explica sus resultados.
- Mostrar los números desde el resultado validado de la herramienta; el texto
  libre del modelo no es una fuente numérica fiable. Usar salida estructurada
  para controlar estado y referencias, sin asumir que eso elimina alucinaciones.
- Si no puede responder, debe decirlo. Límite de pasos, timeout y errores claros.
- Si el proveedor no está disponible, mantener acceso directo a las herramientas
  y marcar el modo como sin asistente; no fingir que hubo una llamada al LLM.

Listo cuando: preguntas preparadas activan herramientas reales, sus cifras
coinciden con Python y una consulta no soportada produce abstención.

## 5. Integrar y comprobar la demo

Añadir el asistente dentro de Inicio o un contenedor existente, conservando las
pantallas actuales. Streamlit nativo, paleta naranja/amarillo, sin otro frontend.
Usar únicamente datos de demostración; los perfiles actuales no son autenticación.
No se despliega una aplicación con datos personales reales compartidos.

Recorrido cerrado:
1. Mostrar un perfil de demostración y consultar ingresos/gastos de un periodo.
2. Simular un recorte permitido y explicar el cálculo y sus supuestos.
3. Pedir el ejemplo predictivo histórico de Berka, con su moneda y fecha propias.
4. Mostrar el resultado observado y la comparación con la referencia.
5. Hacer una pregunta fuera de alcance para comprobar la abstención.

Listo cuando: se completa el recorrido desde una ejecución limpia, sin modificar
SQLite ni datasets durante el chat, sin mezclar las dos fuentes y sin errores.
Comprobar en navegador las pantallas afectadas y una anchura estrecha.

## 6. Cerrar documentación y presentación

README corto: instalación, ejecución, datos demo, proveedor/configuración del
asistente y límites. Ficha predictiva y tabla de resultados, incluidos negativos.
Preparar un guion y un video de respaldo. El modo sin LLM debe quedar claramente
identificado. No añadir funcionalidades después de que este recorrido funcione.

Criterio final: demo reproducible, herramientas verificables, limitaciones
visibles, pruebas relevantes aprobadas y material de presentación coherente.

## Organización para dos integrantes

- Integrante A: ficha predictiva, caso histórico, contratos y comprobación numérica.
- Integrante B: conexión LangChain, presentación en Streamlit y guion de demo.
- Ambos revisan el recorrido y comprueban que las cifras provienen de herramientas.
Los contratos del paso 3 se acuerdan antes de desarrollar en paralelo.

## Qué queda expresamente fuera

Calibración adaptativa, nuevos experimentos predictivos, MoneyData/TTRS,
transferencia a Colombia, redes neuronales, categorización automática, importación
PDF, RAG, conexión bancaria, nuevos sistemas de usuarios y despliegue productivo.
Las propuestas anteriores se conservan como antecedentes, no como tareas activas.

Referencia de implementación del agente:
https://docs.langchain.com/oss/python/langchain/agents
