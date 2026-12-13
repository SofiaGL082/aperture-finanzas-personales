# Caso externo MoneyData/MoneyVis: protocolo previo

13 de diciembre UTC / 12 de diciembre de 2026 en Colombia. Evaluación exploratoria
sin ajustar modelos, parámetros, correcciones ni reglas mirando errores externos.
No abre cuentas de prueba ni 1998 de Berka. No integra predicciones en la app.

Fuente: CSV de MoneyVis publicado por sus autores, commit y SHA en el manifiesto
local. No se ha probado identidad byte a byte con el depósito Mendeley. El artículo
MoneyVis (EuroVis 2023) documenta sus campos y advierte contabilización de fines de
semana en lunes. No se asume una moneda no especificada en el archivo: las cifras
se presentan como unidades originales, sin cambio a COP ni conversión cambiaria.
https://people.cs.nott.ac.uk/blaramee/research/financeVis/firat23moneyVis.pdf

## Modelo congelado y tarea

HGB en proporciones de los experimentos de cohortes propias, historias 3/6/12 y
horizontes acumulados 1/3/6. Usar los parámetros ya seleccionados en cada
`reports/historial_berka/historia_N/resumen.json`, sin nuevos intentos. Recrear el
ajuste con las cuentas originales de entrenamiento y objetivos completos hasta
1996, con escala positiva, exactamente como entonces. No se entrenan modelos con
MoneyData. Verificar las predicciones de validación de Berka contra los artefactos
anteriores antes de interpretar las externas; no se usan para elegir nada nuevo.
La calibración de intervalos es un procedimiento distinto: no se transfieren sus
correcciones a esta cuenta ni se anuncia cobertura externa.

## Adaptación de datos, antes de evaluar

- Entradas: Credit Amount; salidas: Debit Amount. Importes con Decimal en centavos,
  blancos de importe como cero solo en esas dos columnas. Inválidos o negativos
  detienen la ejecución. Tipo vacío no elimina movimientos con importe conocido.
- Objetivo: entradas menos salidas, incluidas transferencias, préstamos o retiros;
  no equivale a consumo ni ahorro personal completo.
- Movimientos: contar filas, sin deduplicar pagos legítimos parecidos.
- Intereses: créditos con descripción exacta normalizada INTEREST (GROSS/NET).
- Cargos principales: débitos de tipo FEE (el artículo lo define como servicio
  fijo) o descripción exacta CLUB LLOYDS FEE. Proxy explícito, no equivalencia
  verificada con SLUZBY/SANKC. UROK de Berka.
- Sensibilidad predefinida: ampliar cargos a descripciones bancarias exactas de
  NON-GBP/NON-STG PURCH/TRANS/CASH FEE y FOREIGN CASH FEE. Nunca buscar simplemente
  la subcadena FEE: también aparece en COFFEE.
- No usar códigos de categoría como etiquetas verdaderas ni inferir salarios.
- Excluir por precaución primer y último mes del extracto (julio 2015 y julio
  2022). Meses interiores ausentes quedan desconocidos, no cero. No se presume
  que tener movimientos garantice cobertura total del banco.

La edad real de la cuenta es desconocida. Adaptador principal: antigüedad del
historial observado como cota inferior/proxy, sin llamarla apertura real. Sensibilidad:
reemplazar solo esa variable por la mediana de antigüedad del ajuste de Berka,
calculada sin MoneyData. Los resultados dependen de esta adaptación; no se trata
de una transferencia sin discrepancias de esquema. No elegir el proxy que mejor
salga ni ocultar los demás. Se cuantifica cuántos orígenes quedan fuera del rango
observado de esa variable en entrenamiento.

## Evaluación cronológica

Reutilizar el constructor de variables prospectivas, con escala calculada de los
últimos min(N,12) meses anteriores. No interpolar meses faltantes. Para evaluar h
meses se requieren todas sus etiquetas observadas, dentro de junio de 2022.
Comparar cada modelo con cero, último mes, medias y medianas disponibles y
estacional solo cuando hay 12 meses. Sin optimizar ni ajustar modelos a esta
cuenta. La adaptación se fija antes de calcular errores.

Reportar MAE, RMSE, MASE con cobertura, error relativo a cada referencia y tabla
por año. Comparar historias también sobre los mismos orígenes. Una cuenta no
permite bootstrap por cuenta ni inferencia poblacional: no anunciar significancia
multiusuario. Mostrar tamaños y errores, sin presentar ranking de esta cuenta
como selección de producción. Conservar todos los resultados de sensibilidad.

Resultados favorables no demuestran funcionamiento en Colombia; resultados
negativos limitan la integración y deben conservarse. El resultado externo nunca
se utiliza para elegir hiperparámetros, corrección, umbral de confianza o adaptar
el modelo en esta ejecución. Ese sería otro experimento.
