# Revisión de textos de la interfaz

Alcance: textos, etiquetas, botones y mensajes. No se cambiaron colores, columnas,
tamaños, navegación principal, fórmulas ni movimientos personales.

Ejemplos: Balance del periodo -> Ingresos menos gastos; Tasa de ahorro -> Porcentaje
sin gastar, aclarando que no es ahorro separado; Disponible del presupuesto -> Queda
del límite; Guardar -> Guardar gasto/ingreso según lo seleccionado; Sugerir categoría
con el modelo -> Sugerir categoría; Marcar pagado -> Ya lo pagué, aclarando que solo
actualiza el recordatorio. Las explicaciones del asistente muestran nombres de
consultas comprensibles, no nombres de funciones Python. Se conservan moneda y %.

A petición de la usuaria se restauró el ejemplo original del estudiante: Explorar
un ejemplo -> selector Ejemplo -> Estudiante · INR (rupias indias). El archivo
expense_data_1.csv se carga en una base en memoria por sesión usando el importador
existente. Contiene 277 movimientos; no se convierten importes a COP. El importador
ajusta las fechas para la demostración y conserva la fecha original. La meta
Portátil añadida en este modo está identificada como ficticia. Salir o cambiar de
ejemplo descarta la sesión de prueba sin tocar cuentas ni el archivo original.
El segundo ejemplo, Finanzas personales · COP, permanece disponible.

Verificación: 155 pruebas aprobadas; AppTest recorrió seis pantallas en COP y seis
en INR sin excepciones. La demo no creó usuarios en la base de cuentas temporal.
Navegador real: Inicio, Registrar (Guardar gasto y Sugerir categoría), Historial,
Reporte (Ingresos menos gastos y Porcentaje sin gastar), Metas (Cómo se calcula),
asistente y sus pestañas de vivienda, guías y Mi plan. Los controles de porcentaje
muestran 80 % y la moneda INR se identifica en los formularios del estudiante.
Se comprobó el hash original del CSV y los 277 movimientos del perfil demo guardado.
No se guardaron formularios ni se borraron registros de la cuenta personal.

Consulta real con Qwen en el navegador: el estudiante devolvió gastos de noviembre
2026 en INR (225), ingresos (500), diferencia registrada (275) y meta ficticia con
faltante INR 19.000. Consultas de movimientos y metas completadas. El texto aclara
que son gastos registrados y no asegura que los meses tengan todos los movimientos.
