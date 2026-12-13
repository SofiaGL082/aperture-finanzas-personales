# Calibración de intervalos: protocolo v1

Definido el 12 de diciembre de 2026 antes de ejecutar esta calibración.

## División por cuenta y por tiempo

Se subdividen las 2700 cuentas originales de entrenamiento: 2160 para ajuste y
540 para calibración. Ordenar IDs y permutarlos con numpy.default_rng(20261212);
los primeros 540 forman calibración. IDs y semilla quedan congelados en
`investigacion/protocolo/calibracion_cuentas_v1.json`, junto al SHA original.
Las 900 cuentas de validación y las 900 de prueba no se reasignan.

- Selección interna: exclusivamente cuentas de ajuste, etiquetas completas hasta
  junio de 1995 para ajustar y objetivos posteriores completos hasta diciembre de
  1995 para elegir parámetros. Se purgan horizontes que crucen cada corte.
- Ajuste final: exclusivamente cuentas de ajuste, objetivos completos hasta 1995-12.
- Calibración: exclusivamente cuentas de calibración, objetivos que empiecen en
  1996 y terminen como máximo en 1996-12. Sus movimientos previos pueden aportar
  variables; ninguna de sus etiquetas se usa para entrenar o seleccionar parámetros.
- Validación: otras cuentas, objetivos completos durante 1997. Modelo y corrección
  permanecen congelados. No se refita con 1996 después de calibrar.
- Prueba y 1998 permanecen excluidos.

Esta secuencia temporal evita calibrar predicciones históricas con un modelo
entrenado posteriormente a sus orígenes. Reduce el conjunto de ajuste frente al
experimento anterior: no comparar sus errores como si solo cambiara el intervalo.
Las cuentas ahora separadas ya participaron en investigación exploratoria previa;
la nueva ejecución evita su reutilización para ajustar, pero no constituye un
protocolo confirmatorio intacto desde el inicio del proyecto.

## Modelos e intervalos

Historias de 3, 6 y 12 meses, horizontes acumulados 1, 3 y 6. Representaciones
absoluta y proporciones; mismas reglas de escala positiva y observación previas.
Gradient boosting, cuatro configuraciones internas: learning_rate .03/.1,
max_leaf_nodes 15/31, l2_regularization 1, max_iter 400, early_stopping False.
Selección interna por MAE macro del predictor puntual. Esos parámetros se usan
para los predictores de cuantiles .1 y .9. Solo se entrenan con cuentas de ajuste.
Se ordenan cuantiles cruzados antes de calcular intervalos.

Para cada ejemplo de calibración, en la unidad en que aprendió el modelo:

    score = max(cuantil_inferior - objetivo, objetivo - cuantil_superior, 0)

Una sola observación por cuenta de calibración: elegir el menor SHA-256 de
`20261212:account_id:mes_objetivo`, sin consultar su importe ni error. Así no se
tratan meses correlacionados como observaciones independientes ni se da más peso
a cuentas largas. El rango tiene interpretación marginal sobre un origen elegido
por cuenta, no cobertura simultánea de todos los meses.

Con m cuentas, k=ceil((m+1)*.8); corrección = k-ésimo score ordenado. Si k>m,
no hay corrección finita y el experimento se detiene. La corrección no negativa
solo ensancha el intervalo. En proporciones se reconvierte multiplicando por la
escala conocida del origen. No se modifican las predicciones puntuales.

## Evaluación y límites

Reportar antes/después: cobertura global y macro por cuenta (principal), IC95
bootstrap de cuentas (2000 réplicas, calibración fija), ancho medio y mediano,
interval score al 80%, y cobertura por mes objetivo. Guardar predicciones y scores
para auditoría, recuentos de exclusiones y hashes. El porcentaje seleccionado por
cuenta también se informa para referencia; no basta con medir calibración.

Criterios descriptivos fijados: alcanza80 si cobertura macro >= .80; cerca80 si
está entre .77 y .83. Informar también sobrecobertura y amplitud. Ninguno autoriza
retocar calibración o elegir una variante para obligar el resultado de validación.
El bootstrap no incorpora la variabilidad de volver a entrenar o recalibrar.

La intercambiabilidad no está garantizada entre 1996 y 1997, ni entre meses
solapados. Esta adaptación con cuentas separadas y una observación por cuenta
no garantiza 80% exacto bajo deriva temporal, ni cobertura condicional por usuario,
mes o moneda. No se extrapola a Colombia ni a tiempos de consecución de metas.

Referencias:
- Romano, Patterson y Candès (2019), Conformalized Quantile Regression:
  https://arxiv.org/abs/1905.03222
- Angelopoulos y Bates (2022), A Gentle Introduction to Conformal Prediction:
  https://arxiv.org/abs/2107.07511
