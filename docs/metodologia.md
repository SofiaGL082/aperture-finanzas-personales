# FinTwin · metodología y flujo de trabajo

Estado del protocolo: propuesta organizada antes del entrenamiento. Fecha de revisión:
12 de diciembre de 2026, America/Bogota. Los cambios posteriores al primer entrenamiento
deben registrar motivo, fecha y efecto sobre la comparabilidad de los experimentos.

## 1. Pregunta y alcance inicial

¿Un modelo global puede pronosticar el flujo neto bancario registrado del próximo mes
con menor error que las líneas base históricas, en cuentas y fechas reservadas?

- Unidad: cuenta y mes calendario.
- Objetivo: abonos registrados menos cargos registrados del mes siguiente.
- Horizonte inicial: un mes. Un ejemplo tiene una fecha de origen y una fecha objetivo.
- Moneda: unidad original de Berka, conservada en la investigación y pendiente de
  documentar formalmente en la ficha del dataset. No convertir a COP para entrenar.
- Interpretación: flujo bancario; depósitos, préstamos y transferencias requieren
  semántica adicional antes de describir el resultado como ahorro personal.
- Alcance del resultado: experimento histórico en Berka. Su aplicación a personas
  colombianas requiere evaluación externa.

Los componentes ya disponibles son la aplicación Streamlit, el registro SQLite,
los reportes, las metas por reglas, la viabilidad y el EDA de desarrollo. La prioridad
ahora es el experimento predictivo reproducible. LangChain y clasificación de texto
son extensiones posteriores al núcleo predictivo.

## 2. Datos y reglas de cobertura

Conservar originales, hashes y la división congelada en `data/externos/berka/`.
Los archivos externos y derivados permanecen excluidos de Git.

El EDA trabajó con 1.764 cuentas de desarrollo, seleccionadas por cobertura hasta
1997. Su panel sirve como diagnóstico. El constructor predictivo debe partir de
los datos de desarrollo y comprobar elegibilidad en cada origen, incluyendo cuentas
que cumplan las condiciones en ese momento. Exigir actividad posterior produciría
selección por información futura.

Reglas para construir ejemplos:

1. Utilizar únicamente registros disponibles hasta el cierre del mes de origen.
2. Exigir al menos 24 meses calendarios previos observados para el experimento
   inicial. Informar cuántas cuentas y ejemplos quedan por fecha y motivo de exclusión.
   En la construcción v1 se excluye conservadoramente el mes de apertura, incluso
   cuando la cuenta se abrió el primer día. Se exigen 24 meses consecutivos posteriores
   a ese mes y anteriores al objetivo. Esta regla es más estricta que solo contar meses.
3. Mantener meses completamente ausentes como desconocidos. Bloquear ventanas que
   necesiten esos meses; conservar el motivo de exclusión.
4. Conservar meses con entradas o salidas en un solo sentido y ceros registrados.
5. Distinguir fecha de apertura, periodos de borde y cierre del archivo. No descartar
   automáticamente el último mes de cada ventana como si siempre fuera incompleto.
6. Para evaluar un objetivo se necesita observación de ese mes. Informar también
   los casos sin objetivo observable para hacer visible el sesgo de seguimiento.
7. Mantener montos extremos inicialmente. Cualquier tratamiento se define y ajusta
   con entrenamiento, y se compara mediante sensibilidad.
8. PRIJEM es abono; VYDAJ es cargo. VYBER adicional en `type` se interpreta como
   cargo con respaldo de conciliación, registrando la omisión del diccionario.
9. Intereses, cargos, pagos de préstamos y transferencias se identifican por sus
   códigos cuando es posible. No inferir salario a partir de cualquier abono.
10. Construir sumas financieras en unidades menores enteras. La representación
    numérica del modelo puede usar floats; su salida se redondea al presentar dinero.

## 3. Separación por cuentas y tiempo

Mantener los grupos ya congelados, semilla 2026: 2.700 cuentas de entrenamiento,
900 de validación y 900 de prueba. La elegibilidad posterior reducirá esos números.

| Etapa | Cuentas | Objetivos temporales | Uso |
| --- | --- | --- | --- |
| Ajuste inicial | Entrenamiento | Hasta diciembre de 1996 | Aprender transformaciones y parámetros |
| Selección | Validación | Enero a diciembre de 1997 | Elegir configuración y referencia principal |
| Reajuste final | Entrenamiento y validación | Hasta diciembre de 1997 | Ajustar una vez la configuración elegida |
| Evaluación final | Prueba | Enero a diciembre de 1998 | Medir futuro en cuentas reservadas |

En todas las filas los atributos terminan antes del mes objetivo. Al construir
atributos de las cuentas nuevas se utiliza su propio historial disponible, sin
entrenar el modelo con sus objetivos de prueba.

En la evaluación de 1998 se usará pronóstico rodante de un paso: el modelo permanece
congelado y cada mes puede utilizar los movimientos ya observados de meses anteriores.
Esto representa actualización mensual; no equivale a pronosticar doce meses de una vez.

Antes de entrenar, comprobar el tamaño del ajuste anterior a 1997. Si es insuficiente,
revisar el protocolo usando solo desarrollo, registrar el cambio y conservar prueba.
Escaladores, imputaciones y selección de variables se ajustan con entrenamiento.

## 4. Modelos y variables

Líneas base comunes a todos los ejemplos elegibles:

- Último mes observado.
- Media de los últimos 12 meses.
- Mediana de los últimos 12 meses.
- Valor del mismo mes del año anterior.

Comparar después Ridge y un gradient boosting para datos tabulares. Empezar con
una búsqueda pequeña de hiperparámetros y semilla fija. Registrar la versión de
scikit-learn y la configuración exacta. Considerar MLP solo después de establecer
las referencias y comprobar que aporta una comparación justificable.

Variables iniciales propuestas:

- Rezagos 1, 2, 3, 6 y 12 del flujo, entradas y salidas.
- Resúmenes móviles de 3, 6 y 12 meses, calculados hasta el origen.
- Número de movimientos del pasado y antigüedad conocida de la cuenta.
- Mes calendario del objetivo, conocido al emitir la predicción.
- Indicadores de intereses y pagos específicos calculados exclusivamente con el pasado.

Excluir identificadores de cuenta como predictores. Reservar el saldo de cierre para
una sensibilidad posterior por la ambigüedad del orden intradía. Los grupos DUCHOD
y UVER del EDA son descriptivos; sus versiones predictivas necesitan ventanas pasadas.

Prueba obligatoria: modificar movimientos posteriores a un origen no debe cambiar
sus atributos ni su elegibilidad. Añadir pruebas para límites de año, meses ausentes
y diferencias entre cuenta, fecha de origen y fecha objetivo.

## 5. Evaluación y decisión

Métrica principal: MAE calculado primero por cuenta y después promediado entre cuentas,
para que las cuentas con mayor seguimiento no dominen la comparación. Informar también
MAE global, RMSE y distribución de errores por mes y escala de cuenta.

Métrica complementaria: MASE con escala de diferencias de un mes del historial
disponible antes del periodo evaluado. Si la escala es cero o no está disponible,
marcar MASE como indefinido e informar cobertura; la cuenta sigue contando para MAE.

Elegir el modelo y la mejor línea base con validación. La comparación principal de
prueba queda definida antes de abrir sus resultados. Ejecutar una evaluación final
que incluya todos los métodos predefinidos, sin seleccionar retrospectivamente el ganador.

Informar diferencia de MAE y su intervalo de confianza mediante bootstrap pareado
por cuenta. Remuestrear cuentas completas conserva dependencia entre sus meses.
Reportar también el porcentaje de cuentas que mejora. Un resultado sin mejora se
conserva y limita las conclusiones del proyecto.

Los intervalos por cuantiles se incorporan en un experimento posterior. Para un
intervalo nominal del 80%, medir cobertura y amplitud por periodo y grupo. La cobertura
del flujo mensual no demuestra cobertura del plazo de una meta.

## 6. Secuencia y criterios de avance

| Paso | Entregable | Listo cuando |
| --- | --- | --- |
| 0. Revisar protocolo | Esta metodología y decisiones pendientes | Objetivo, divisiones, cobertura y métricas acordados |
| 1. Construir ejemplos | Panel y tabla de atributos con manifiesto | Recuentos por fecha y pruebas de ausencia de fugas aprobados |
| 2. Medir referencias | Resultados de las cuatro líneas base en validación | Mismos ejemplos, unidades y métricas para todos |
| 3. Entrenar candidatos | Ridge y boosting con versiones y parámetros | Selección explicada usando solo validación |
| 4. Evaluar una vez | Métricas finales, intervalos de diferencias y ficha | Comparación predefinida y limitaciones documentadas |
| 5. Integrar inferencia | Carga de artefacto y pantalla de resultados | Predicción reproducible, compatibilidad y datos insuficientes tratados |
| 6. Investigar metas | Trayectorias, política de aportes y evaluación de plazos | Seguimiento y metas no alcanzadas tratados explícitamente |
| 7. Asistente opcional | Herramientas LangChain y banco de preguntas | Números y contexto coinciden con funciones verificadas |

Las etapas de investigación producen primero resultados verificables; la interfaz
presenta esos resultados. El entrenamiento se ejecuta fuera de la sesión de Streamlit.
La app sigue ofreciendo el cálculo histórico cuando no existe un modelo compatible.

## 7. Organización práctica

Conservar `core/` para lógica financiera y futura inferencia, `interfaz/` para
presentación e `investigacion/` para preparación, atributos, modelos y evaluación.
Agregar módulos a medida que se implementen, reutilizando los diagnósticos actuales.
Los notebooks explican y visualizan resultados del código reproducible.

Cada ejecución futura guardará un `manifest.json` con hashes de datos y división,
versión del protocolo, versiones de bibliotecas, semilla, origen temporal y parámetros.
`metricas.json` contendrá resultados por método y cobertura. `conclusiones.json`
distinguirá observaciones, interpretación, limitaciones y decisión.

Para dos integrantes: una lidera datos, atributos y entrenamiento; la otra lidera
evaluación independiente, integración y experiencia de usuario. Ambas revisan la
metodología, los errores y cada cambio antes de integrarlo. Las pruebas financieras
y de fugas de información son criterios de cierre de cada etapa.

## 8. Condiciones pendientes antes del primer ajuste

- Comprobar cuántos ejemplos cumplen 24 meses de pasado antes de 1997.
- Documentar moneda, licencia y diccionario de Berka con sus fuentes.
- Precisar las ventanas de datos y exclusiones, y registrar sus recuentos.
- Mantener los parámetros de cada línea base y la comparación principal fijados.
- Revisar el alcance de metas: flujo futuro y plazo de ahorro requieren experimentos distintos.

La licencia pendiente no se transforma en una autorización de redistribución. Para
una demo pública se resolverán también autenticación, persistencia y privacidad antes
de aceptar datos financieros reales de terceros.


## Experimento reproducible de validación (diciembre de 2026)

Se añade predecir cero a las referencias, junto con último mes, media y mediana
históricas de 12 meses y referencia estacional. Se estudian horizontes acumulados
1, 3 y 6 meses. El objetivo completo debe terminar dentro de su partición;
los objetivos incompletos quedan nulos y se excluyen únicamente de ese horizonte.
Ridge y HistGradientBoosting seleccionan hiperparámetros con ajuste hasta junio de
1996 y evaluación interna posterior hasta diciembre de 1996, purgando objetivos
que crucen el corte. La selección interna y externa usa MAE macro por cuenta.

Se reportan MAE global, MAE macro, RMSE global y promedio del RMSE por cuenta.
MASE usa la media de las 23 diferencias absolutas consecutivas de los 24 meses
anteriores al objetivo; nunca se ajusta con objetivos futuros. Para acumulados se
mantiene esa escala mensual (comparar métodos dentro de cada horizonte).
Escalas nulas o cero no entran en MASE y se informa su cobertura; siguen entrando
en MAE. El error relativo a cero es una razón de MAE, no MASE.

El bootstrap remuestrea cuentas y estima la diferencia de MAE macro pareada.
Sus intervalos son exploratorios porque modelo y referencia se seleccionan en esa
validación; no constituyen confirmación independiente ni garantizan generalización
a otros periodos. Los cuantiles 10/90 son diagnóstico sin calibrar. No se usan para
promesas de ahorro ni se calibran sobre los mismos resultados ya seleccionados.
Prueba y 1998 permanecen reservados. La decisión de viabilidad consolidada es
seguir con condiciones, sustentada por el seguimiento de meses unilaterales.
