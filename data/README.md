# Datos: qué usa cada parte

| Ruta | Uso |
|---|---|
| fintwin.db | Cuentas y registros privados; ruta configurable con FINTWIN_DB |
| backups/ | Copias privadas; no publicar |
| demo/ | Datasets de demostración originales; estudiante INR disponible en la app |
| conocimiento/ | Fichas de educación financiera usadas por el asistente |
| processed/clasificador_gastos.joblib | Clasificador experimental leído por la app |
| processed/ (otros artefactos) | Preparación y resultados locales de investigación |
| externos/ | Fuentes externas de investigación: Berka, MoneyData, TTRS |
| raw/ | Datos originales conservados para preparación y análisis |

La app no entrena con fintwin.db. La demostración trabaja en memoria por sesión;
no modifica archivos originales ni mezcla sus movimientos con cuentas reales.
El Excel de Personal Finance no se carga como USD sin verificar su moneda.
No se convierten coronas checas o rupias a COP cambiando el símbolo.
No subir bases personales, fuentes confidenciales ni backups a GitHub.
