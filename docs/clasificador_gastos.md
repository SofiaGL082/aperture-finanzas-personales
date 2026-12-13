# Clasificador experimental de gastos

Se revisaron los archivos locales My Expenses (277 filas) y Personal Transactions
(806 filas). Tienen descripciones y categorías originales, pero no etiquetas
verificadas de forma independiente. El segundo Excel se usa solo para texto y
categoría: su moneda sin verificar no interviene. No se convierten montos.
Berka tiene códigos bancarios, no etiquetas de consumo compatibles. MoneyData y
TTRS no se incorporan a este experimento. La revisión estructural previa de TTRS
mostró códigos sin descripción libre ni diccionario semántico; MoneyData tiene
descripciones, pero no categorías de gasto verificadas. Sus etiquetas por reglas
no se utilizan como verdad de entrenamiento. No se accede a Berka, sus cuentas reservadas ni a 1998.

## Protocolo previo a la evaluación

Solo gastos identificados por Expense/debit. Se excluyen transferencias, ingresos,
Food (no distingue mercado y restaurante), Other y categorías ambiguas sin mapeo.
Home Improvement y Household tampoco se fuerzan a vivienda. Netflix conserva su
regla explícita y entretenimiento no tiene suficientes descripciones para entrenar.
El mapeo explícito está en el script; requiere futura revisión humana de etiquetas.

Normalizar texto (acentos, minúsculas, letras), eliminar conflictos de etiquetas y
deduplicar antes de dividir. Una descripción normalizada pertenece a una sola
partición. Categorías con al menos seis descripciones únicas: restaurantes, ropa,
transporte y vivienda. Esto no garantiza comercios/familias semánticas disjuntos.
Split por categoría aproximadamente 60/20/20 con semilla 20261213: 52 entrenamiento,
14 validación y 14 prueba. El manifiesto publica hashes de textos, no notas personales.
TF-IDF se ajusta únicamente con entrenamiento, sin montos, fecha ni categoría como
variable de entrada. Se comparan mayoritaria, logística y Naive Bayes; gana el F1
macro de validación. No se reajusta con validación ni prueba. La prueba se evalúa
solo después de seleccionar. No debe usarse este resultado para ajustar y volver
a reportar la misma prueba como independiente.

## Resultado real

Validación F1 macro: mayoritaria 0,150; Naive Bayes 0,385; logística 0,581.
Prueba final de logística: 12/14 aciertos, accuracy 0,857 y F1 macro 0,689.
F1 por categoría: restaurantes 0,833 (6), transporte 0,923 (6), ropa 1,0 (1),
vivienda 0,0 (1). Paréntesis: soporte de prueba. Un solo ejemplo no permite
concluir calidad en ropa ni vivienda. Matriz y valores completos en metricas.json.

## Integración y límites

Modelo persistido localmente con joblib; no se guarda en Git. Solo se carga el
artefacto generado por este proyecto, nunca un archivo aportado por el usuario.
Umbral operativo 0,60 fijado antes de la prueba; no se ajusta con prueba, no es
probabilidad calibrada ni garantía de exactitud. Sin vocabulario o con puntuación
baja, se abstiene. En el chat las reglas conocidas tienen prioridad, después ML,
y finalmente la propuesta del LLM/manual. Origen visible, confirmación obligatoria.
En Registrar hay un botón explícito: sugiere categoría, no guarda el gasto.

Datos pequeños, mayormente en inglés y de pocos contextos. La evaluación solo
representa las cuatro clases retenidas, no todas las categorías de la app.
No demuestra generalización a español, Colombia ni comercios nuevos. Entrenar no
convierte este módulo en predictor de gastos futuros. Para ampliarlo se necesita
un corpus español etiquetado y auditado, y una nueva prueba externa independiente.

## Verificación de integración

140 pruebas pasan. AppTest ejecutó la app completa, navegó a Registrar, introdujo
Thai Restaurant y pulsó Sugerir categoría: restaurantes, sin excepciones.
La preparación del chat devuelve origen clasificador experimental, sin guardar.
No se ha comprobado este nuevo botón en un navegador real ni con lector de pantalla.
El primer ensayo AppTest terminó con bloqueo de limpieza de SQLite temporal en
Windows; la comprobación funcional pasó y el ensayo se repitió con limpieza temporal
compatible, exit code 0. Ningún perfil personal se modificó.
