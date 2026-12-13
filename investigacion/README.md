# Investigación: separada de la app

Estos scripts no se ejecutan al abrir Streamlit. Se conservan para reproducir
los experimentos; no hace falta ejecutarlos para usar la aplicación.

**Excepción conectada:** clasificacion_gastos.py entrena el clasificador experimental
que la app puede leer desde data/processed/clasificador_gastos.joblib. Los modelos
predictivos de los otros scripts no están conectados a los gastos del usuario.

Los comandos de abajo conservan el recorrido de investigación, no una lista de
funciones pendientes que deban ejecutarse ahora. No se ha reabierto prueba ni 1998.

---

# Investigación predictiva

Orden: `viabilidad_berka`, `revisar_meses_unilaterales`, `eda_berka`,
`ejemplos` y `modelos`, ejecutados con `python -B -m investigacion.<modulo>`.
Instalar antes `requirements-investigacion.txt`.

`comun.py` centraliza carga, importes y verificación de fuentes. La división
congelada se conserva en `protocolo/division_cuentas_v1.json` y debe versionarse.
Las fuentes originales `.asc` y los Parquet no se suben a GitHub.

Entrenamiento hasta 1996 y validación en otras cuentas durante 1997. Los objetivos
acumulados deben terminar dentro de cada corte. Prueba y 1998 siguen reservados.
69 variables construidas exclusivamente con el pasado y calendario conocido.

Métrica principal: promedio del MAE por cuenta. Complementarias: MAE global,
RMSE global y por cuenta, MASE y cobertura de su denominador. Detalles en
`docs/metodologia.md`. Los intervalos cuantílicos están sin calibrar y los
intervalos bootstrap de validación son exploratorios tras selección.

Resultados reproducibles: `reports/modelos_berka/resultados_validacion.csv` y
`resumen.json`, con parámetros, versiones, hashes, tamaños y conclusiones.
Ejecutar `python -m pytest -q` para comprobar las pruebas.

Paso siguiente: `python -B -m investigacion.normalizacion` compara las
representaciones absolutas y en proporciones, con los mismos ejemplos y rejillas.
Protocolo previo en `docs/protocolo_normalizacion.md`; resultados independientes
en `reports/normalizacion_berka/`, conservando la comparación original.


Calibración: `python -B -m investigacion.calibracion --historia N` para N=3,6,12;
después `--resumir`. Cuentas y periodos separados según
`docs/protocolo_calibracion.md`, sin reutilizar las cuentas de calibración para
selección ni ajuste de esta ejecución. La corrección queda fija antes de evaluar
1997. La cobertura observada no garantiza cobertura en otros periodos.
