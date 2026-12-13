# FinTwin · Aperture

Aplicación de finanzas personales en Python y Streamlit. Permite registrar movimientos,
consultar reportes y explorar metas de ahorro. Guarda los datos locales en SQLite.

## Ejecutar en Windows

Desde la carpeta del proyecto, con Python 3.11 o superior:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Abrir http://localhost:8501. Para detener la app, presionar Ctrl + C.

## Investigación predictiva

El objetivo es evaluar si podemos predecir el flujo neto bancario mensual mejor que
líneas base como el último mes o la mediana. El flujo registrado puede incluir
transferencias y retiros, y requiere interpretación antes de llamarlo ahorro.

La viabilidad, el EDA y la comparación de líneas base, Ridge y gradient boosting
ya se ejecutaron sobre desarrollo. Los modelos todavía no están integrados en la
app; tampoco hay un agente LangChain.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-investigacion.txt
.\.venv\Scripts\python.exe -B -m investigacion.viabilidad_berka
.\.venv\Scripts\python.exe -B -m investigacion.revisar_meses_unilaterales
.\.venv\Scripts\python.exe -B -m investigacion.eda_berka
.\.venv\Scripts\python.exe -B -m investigacion.ejemplos
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

- Datos Berka originales en `data/externos/berka/account.asc` y `trans.asc`.
- División congelada en `investigacion/protocolo/division_cuentas_v1.json`.
- Viabilidad en `reports/viabilidad_berka/`.
- EDA, gráficos y conclusiones JSON en `reports/eda_berka/`.
- Serie mensual de desarrollo en `data/processed/berka/mensual_desarrollo.parquet`.
- Notebook de investigación en `notebooks/04_eda_berka.ipynb`.
- Ejemplos de entrenamiento y validación en la ruta que registra
  `reports/ejemplos_berka/manifest.json`; recuentos en `conteos_por_mes.csv`.

Se reservan las cuentas de prueba y 1998. El EDA usa desarrollo hasta diciembre de
1997. Los orígenes temporales, las variables y las métricas están documentados.
La cobertura se comprobará con el pasado disponible en cada origen predictivo.

El flujo de trabajo, los cortes temporales y los criterios de evaluación están en
[docs/metodologia.md](metodologia.md).

Fuente oficial: https://relational.fel.cvut.cz/dataset/Financial

La descarga actual procede del espejo https://github.com/jlacko/berka-dataset
porque la conexión oficial agotó el tiempo de espera. El manifiesto de descarga
registra versión y hashes. La licencia de los datos queda pendiente de verificación.
PersonaLedger es opcional y sintético; todavía no se ha descargado.

## Carpetas principales

- `core/` contiene lógica financiera y acceso a SQLite.
- `interfaz/` contiene pantallas Streamlit y gráficos Plotly.
- `investigacion/` contiene diagnósticos y análisis reproducibles.
- `tests/` contiene pruebas automáticas.
- `notebooks/` y `reports/` contienen análisis y resultados.

## Datos y limitaciones

La base local es `data/fintwin.db`; `FINTWIN_DB` permite elegir otra ruta.
Los perfiles actuales no tienen autenticación: una demo pública debe utilizar datos
apropiados para demostración. No subir bases privadas ni datasets externos a GitHub.

La demo de Kaggle puede desplazar fechas y conserva las originales. Personal Finance
requiere confirmar su moneda antes de importarlo. Berka conserva su contexto histórico
checo y no demuestra representatividad de usuarios colombianos.

Las metas usan la mediana de hasta 12 meses anteriores con registros; con menos de
3 meses requieren un aporte declarado. Los recortes tienen un tope del 30% en
categorías permitidas. El rango bootstrap es una simulación sin calibración predictiva.
Un mes con registros no garantiza cobertura completa. Cada meta se evalúa por separado.

Los montos se almacenan en unidades menores enteras y las conversiones usan Decimal.
El tema visual usa fondo claro, naranja oscuro y acentos ámbar.


### Comparación predictiva de investigación

Instala `requirements-investigacion.txt`. Ejecuta en orden:

```powershell
python -B -m investigacion.ejemplos
python -B -m investigacion.modelos
```

Compara cero, último mes, media, mediana y referencia estacional con Ridge y
gradient boosting, para flujo neto a 1, 3 y 6 meses. Resultados en
`reports/modelos_berka/`: CSV y resumen JSON. La métrica principal es MAE por
cuenta; también se reportan MAE global, RMSE y MASE con cobertura.
La app todavía no utiliza estos modelos. Los intervalos no están calibrados.
Las cuentas de prueba y 1998 siguen reservados. Protocolo en `docs/metodologia.md`.

Para comparar montos absolutos y proporciones con los mismos ejemplos:

```powershell
python -B -m investigacion.normalizacion
python -B -m investigacion.resumir_normalizacion
```

Resultados en `reports/normalizacion_berka/`, con errores, cobertura de la escala
de ingresos y comparaciones por cuenta. Las predicciones de auditoría quedan en
`data/processed/berka/` (ignorado por Git). Este paso conserva la historia mínima
de 24 meses; todavía no evalúa historias cortas ni transferencia a Colombia.
El diseño está en `docs/protocolo_normalizacion.md`.
La lectura de los resultados y la decisión provisional están en
`reports/normalizacion_berka/interpretacion.json`.


### Historias de 3, 6, 12 y 24 meses

```powershell
python -B -m investigacion.comparar_historial --construir
foreach ($meses in 3, 6, 12, 24) {
    python -B -m investigacion.comparar_historial --historia $meses
}
python -B -m investigacion.comparar_historial --resumir
python -B -m investigacion.auditar_historial
```

Protocolo en `docs/protocolo_historial.md`. Resultados, recuentos, conclusiones JSON
y curva interactiva en `reports/historial_berka/`. Se comparan cohortes propias y
una cohorte con cuentas/fechas comunes tanto para entrenamiento como validación.
No se usan cuentas de prueba ni 1998; no se integra aún el modelo en la app.
La propuesta posterior de asistente está en `docs/historico/asistente_futuro.md`.

Lectura breve: `reports/historial_berka/resumen_ejecutivo.json`.
Curva interactiva: `reports/historial_berka/curva_historial.html`.
La auditoría vuelve a calcular el MAE desde las predicciones guardadas y comprueba
que todas pertenezcan a validación y que los objetivos terminen antes de 1998.


### Calibración de intervalos al 80 %

```powershell
foreach ($meses in 3, 6, 12) {
    python -B -m investigacion.calibracion --historia $meses
}
python -B -m investigacion.calibracion --resumir
python -B -m investigacion.auditar_calibracion
```

La división de las cuentas originales de entrenamiento está congelada en
`investigacion/protocolo/calibracion_cuentas_v1.json`: 2160 de ajuste y 540 de
calibración. Ajuste hasta 1995, calibración en 1996, validación en 1997.
Protocolo y límites en `docs/protocolo_calibracion.md`. Resultados antes/después,
amplitud y cobertura por mes en `reports/calibracion_berka/`.
No se retoca la corrección con validación. Prueba y 1998 siguen reservados.

Conclusiones breves en `reports/calibracion_berka/resumen_ejecutivo.json` y gráfico
interactivo en `reports/calibracion_berka/cobertura.html`. La auditoría comprueba
cuentas, periodos, selección de un origen por cuenta, scores, rango conformal,
correcciones y cobertura de los intervalos guardados.


### Diagnóstico de cobertura 1996/1997

```powershell
python -B -m investigacion.diagnostico_cobertura --construir
foreach ($meses in 3, 6, 12) {
    python -B -m investigacion.diagnostico_cobertura --historia $meses
}
python -B -m investigacion.diagnostico_cobertura --resumir
python -B -m investigacion.resumir_diagnostico
```

Se conservan parámetros y correcciones; se reproducen las predicciones originales
antes de comparar ambos grupos en ambos años y pares cuenta/mes comunes.
Resultados en `reports/diagnostico_cobertura/interpretacion.json`.
El siguiente experimento está propuesto, todavía sin ejecutar, en
`docs/propuesta_calibracion_adaptativa.md`. No se utilizaron prueba ni 1998.

Cobertura del 70% significa que el rango contiene el valor real en unos 70 de
cada 100 casos evaluados; no significa que el 70% de las predicciones puntuales
sean correctas. Se informa junto con amplitud y errores monetarios.


## Alcance de cierre acordado

El plan de esa etapa se conserva en [histórico](historico/plan_cierre.md); no describe necesariamente la aplicación actual.
Se cierra la investigación actual y se prepara una demo con tres herramientas:
resumen, ejemplo predictivo histórico y simulación de recorte. LangChain coordina
las herramientas. No se amplían modelos ni datasets; la calibración adaptativa
queda como trabajo futuro. Prueba y 1998 continúan reservados.


## Caso externo MoneyData (evaluación sin adaptación del modelo)

```powershell
python -B -m investigacion.moneydata --preparar
foreach ($meses in 3, 6, 12) {
    python -B -m investigacion.moneydata --historia $meses
}
python -B -m investigacion.moneydata --resumir
python -B -m investigacion.auditar_moneydata
```

Protocolo: `docs/protocolo_moneydata.md`. Se usan modelos HGB en proporciones
con parámetros previamente fijados en Berka; ningún ajuste usa MoneyData.
Los resultados y sensibilidades están en `reports/moneydata_externo/`.
Lectura breve: `resumen_ejecutivo.json`. Fuente: copia MoneyVis de los autores,
con SHA verificado, sin identidad byte a byte confirmada con el depósito Mendeley.
No convertir montos a COP ni asumir que una cuenta representa a Colombia.
El plan de cierre anterior es un antecedente: la prioridad posterior acordada fue
verificar transferencia antes de integrar predicciones personales.
