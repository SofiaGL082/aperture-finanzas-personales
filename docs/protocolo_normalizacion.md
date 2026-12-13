# Comparación de representaciones: paso 1

Definido el 12 de diciembre de 2026, antes de ejecutar esta comparación.

Se mantienen los ejemplos con 24 meses previos y las divisiones ya congeladas.
Se excluyen prueba y 1998. No se cambia el constructor de ejemplos.

Escala por origen: mediana de entradas de los 12 meses anteriores, estrictamente
positiva y finita. Se informa cuántos ejemplos quedan fuera por escala inválida.
Absolutos, proporciones y referencias se evalúan sobre exactamente las mismas filas
de cada horizonte. No se imputa escala a quienes no la tienen.

Se divide objetivo y variables monetarias por la escala de ese origen. No se dividen
conteos de movimientos, calendario ni antigüedad. No se incluye la escala absoluta
como variable del modelo normalizado. No se recortan extremos ni predicciones.

Ridge y gradient boosting usan las rejillas y cortes internos existentes. Cada
representación elige sus parámetros exclusivamente en evaluación interna del
entrenamiento. El criterio de selección sigue siendo MAE macro por cuenta en
unidades originales, reconvirtiendo las proporciones con la escala del origen.
El ajuste de objetivos normalizados cambia el peso implícito de las cuentas;
se trata de una comparación de procedimientos completos, no solo de columnas.

Se reportan MAE global y macro, RMSE global y macro y MASE con cobertura.
Comparaciones pareadas predefinidas: proporciones menos absolutos para cada
algoritmo y horizonte. Bootstrap por cuenta, 2.000 repeticiones. La comparación
del ganador con la mejor referencia es exploratoria. No hay ajuste por múltiples
comparaciones; los intervalos no son afirmaciones confirmatorias.

Se conservan predicciones por cuenta y origen para auditoría. No se guardan
modelos de producción ni se modifica la app. Un resultado favorable es evidencia
en Berka, no garantía de generalización monetaria, geográfica o temporal.
Después se estudiarán historias de 3, 6 y 12 meses con protocolo separado.
