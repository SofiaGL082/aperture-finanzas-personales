# Siguiente experimento propuesto: calibración temporal con realimentación retrasada

Propuesta del 12 de diciembre de 2026; todavía no ejecutada. Se basa en el
diagnóstico factorial de 1996/1997, no es una hipótesis confirmatoria previa a
observar validación. Las cuentas de prueba y 1998 siguen reservados.

## Qué se intenta resolver

La calibración fija combina selección de un solo origen por cuenta, cohortes
distintas y desfase temporal. El diagnóstico encuentra caída también dentro de
pares de cuenta/mes comunes y aumento de fallos por encima del intervalo en
varios casos. No demuestra un único mecanismo causal ni que actualizar baste.

La intervención principal será actualizar la corrección con errores COMPLETADOS
de las cuentas de calibración; los modelos de cuantiles se mantienen congelados
para aislar el efecto de la actualización. No se cambia la regresión y la
calibración simultáneamente. Historia inicial: 3 meses, horizontes 1,3,6; ambas
representaciones. Extender a 6 y 12 meses solo después de fijar la política.

## Comparaciones predefinidas

A. CQR fijo v1, con la corrección original, como referencia.
B. CQR temporal: en cada origen, usar como máximo el score completado más reciente
   de cada cuenta de calibración. Ventana máxima de antigüedad del score: 6 o 12
   meses, elegida exclusivamente mediante la evaluación interna descrita abajo.
   Cuantil con corrección de rango finito como antes. El uso de scores dependientes
   y deriva impide heredar automáticamente las garantías de split conformal.
C. Misma política temporal, con correcciones separadas de colas: score inferior
   max(lo-y,0) y superior max(y-hi,0), cada una con alpha=.10. Busca evitar ampliar
   igual ambos extremos cuando los errores son asimétricos. No presupone mejora.

No usar todos los meses como filas independientes. Una cuenta aporta como máximo
un score activo por horizonte, representación y fecha. Si quedan menos de 100
cuentas, se usa la corrección inicial congelada y se informa el fallback. No se
reducen los límites por debajo de los cuantiles originales. No se recortan
predicciones negativas de flujo neto.

## Reloj de disponibilidad: regla obligatoria

Para proyectar los h meses que empiezan en m, solo se conoce hasta m-1. Un error
originado en j entra en la actualización únicamente si j+h-1 <= m-1. Ejemplo:
el error de una proyección enero-junio no puede entrar hasta julio. Actualizar la
corrección antes de conocer el último mes sería fuga de información.

La corrección de cada fecha se calcula antes de ver cualquier objetivo de esa
fecha. La fuente de actualización son EXCLUSIVAMENTE cuentas de calibración,
nunca errores de las cuentas de validación. Registrar en cada predicción la
fecha máxima de etiqueta utilizada y los IDs/hash de los scores activos.

## Elegir la política sin optimizar contra 1997

Subdividir únicamente las 2160 cuentas actuales de ajuste, con semilla e IDs
versionados antes de ejecutar: 60% ajuste interno, 20% pseudo-calibración y 20%
pseudo-evaluación. No usar las 540 cuentas de calibración real ni validación
para elegir ventanas, variantes o parámetros.

- Ajustar cuantiles con etiquetas completas hasta 1994 en ajuste interno. Toda
  selección de regresión debe usar también solo ese grupo y su pasado.
- Inicializar correcciones con pseudo-calibración de 1995.
- Simular cronológicamente 1996: actualizar con errores ya completados de
  pseudo-calibración y evaluar en pseudo-evaluación, sin usar sus errores para
  actualizar. Mantener disjuntas las tres cohortes.
- Comparar cobertura, amplitud e interval score macro. Elegir política por menor
  interval score macro entre las que tengan cobertura interna entre 77% y 83%;
  si ninguna entra, declarar que no hay candidata habilitada. Informar además
  grupos y meses por debajo del 70% y frecuencias de fallback. Las bandas son
  criterios operativos exploratorios, no garantías estadísticas.
- Congelar variante, ventanas y reglas en metodología antes de volver a evaluar
  1997. Reportar todas las variantes internas y resultados negativos.

## Ejecución posterior, solo si la política interna es útil

Reentrenar el mismo modelo con las 2160 cuentas de ajuste y etiquetas hasta
1995. Inicializar con las 540 cuentas de calibración durante 1996. En 1997 se
pueden incorporar errores COMPLETADOS de esas 540 cuentas según el reloj anterior;
validación sigue siendo solo evaluación. Esto es evaluación secuencial de una
política adaptativa, no evaluación de una corrección estática.

Comparar A/B/C sobre las mismas cuentas/fechas y modelos. Reportar por horizonte:
cobertura macro/global y por mes, IC por bloques de cuenta condicionado a la
política realizada, anchura macro/mediana, interval score, colas, scores activos
y retraso de etiquetas. El bootstrap de cuentas no captura la incertidumbre de
re-ejecutar toda la política que comparte una corrección entre cuentas.

No garantizar 80% puntual ni por usuario y no integrar en la app por obtener una
media cercana a 80%. Exigir estabilidad, amplitud razonable y revisión de casos.
1997 ya está explorado: cualquier resultado posterior seguirá siendo desarrollo;
la confirmación independiente permanece en el conjunto de prueba aún reservado.
MoneyData seguirá siendo un caso externo posterior, sin seleccionar políticas con él.

## Referencia

La motivación de adaptación temporal procede de Gibbs y Candès (2021), Adaptive
Conformal Inference Under Distribution Shift:
https://arxiv.org/abs/2106.00170
La política B/C propuesta no es una implementación literal de ACI y no reclama
sus garantías teóricas. Primero se probará la alternativa sencilla y auditable.
