# Historias cortas: protocolo previo a ejecución

12 de diciembre de 2026. Investigación exploratoria sobre desarrollo; se mantienen
las cuentas congeladas, entrenamiento hasta 1996 y validación en 1997. Prueba y
1998 quedan excluidos. No se consulta la cohorte retrospectiva del EDA.

Niveles: 3, 6, 12 y 24 meses consecutivos anteriores observados; se excluye el mes
de apertura. Ausencia no equivale a cero. Cada origen usa solo los rezagos <= n y
ventanas completas <= n de la especificación anterior. Antigüedad y calendario
son conocidos. Horizonte: flujo acumulado a 1, 3 y 6 meses, íntegramente dentro
de su partición. Se cuentan por separado historia insuficiente, escala inválida
y objetivos ausentes. Un mes observado no garantiza extracto completo.

Representaciones: absoluta y proporciones, Ridge y gradient boosting. Escala de
normalización: mediana de entradas de los últimos min(n,12) meses, positiva y
finita; mismas filas para todos los métodos de cada nivel. No se imputa escala.
Referencias: cero, último mes, media y mediana de cada ventana disponible; además
estacional si n >= 12. Todas se calculan con información disponible al origen.

Dos análisis separados:
1. Cohorte propia: cada nivel usa todas sus filas elegibles. Selección interna
   temporal purgada como antes; Ridge alpha 1,10,100,1000 y HGB con learning_rate
   .03/.1, max_leaf_nodes 15/31 y l2_regularization 1. Se mantiene max_iter 400.
   Rejilla HGB reducida a cuatro opciones, fijada antes de conocer los resultados.
2. Cohorte común: intersección de pares cuenta/mes entre los cuatro niveles,
   tanto para entrenamiento como validación. Parámetros fijados en el experimento
   previo de 24 meses, por algoritmo, representación y horizonte, sin seleccionar
   de nuevo con validación. Esto controla población y configuración al comparar
   información disponible. Permanece la antigüedad real conocida, no implica que
   las cuentas comunes sean usuarios nuevos. La escala MASE es la de 24 meses
   para todos los niveles en esta cohorte; normalización mantiene su escala n.

Selección principal: MAE macro por cuenta en unidades originales. Complementos:
MAE global, RMSE global/macro y MASE con cobertura. En cohortes propias MASE usa
las n-1 diferencias de los n meses previos; no comparar esos MASE entre niveles
como si compartieran denominador. Bootstrap pareado por cuenta, 2000 réplicas,
modelo menos mejor referencia, por nivel y horizonte. Selección y múltiples
comparaciones hacen que los intervalos sean exploratorios, no confirmatorios.

La historia mínima favorable se informa como el menor nivel estudiado con menor
MAE y límite superior de diferencia bootstrap <0, separadamente por horizonte
y representación, sin asumir que niveles intermedios o usuarios nuevos funcionan.
También se informan diferencias de cada nivel frente a 24 en la cohorte común.
No se integra el modelo, calibra intervalos ni evalúa tiempos de metas en esta fase.
