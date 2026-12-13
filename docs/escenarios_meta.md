# Escenarios de recorte para metas

Herramienta LangChain simular_escenarios_meta, disponible al agente de solo lectura.
Python cruza movimientos del periodo solicitado, obligaciones activas y metas del
perfil. No acepta importes, usuario ni filtros del modelo. El router dirige peticiones
de reducir/recortar para metas al agente. Si el modelo omite la herramienta, el
orquestador la ejecuta como verificación explícita; la traza lo identifica.

Se proponen para revisión categorías opcionales ordenadas por gasto registrado.
Se excluyen esenciales (incluido arriendo) y cualquier categoría con obligaciones
activas, aunque sea opcional. No se recomienda incumplir pagos. Los porcentajes
10/20/30 son presets ilustrativos, no valores obtenidos de una institución ni una
optimización o recomendación viable para la persona.

Cada fila usa una sola cesta futura equivalente a la base observada; si el periodo
es parcial o incluye varios meses no se trata como gasto mensual. Reducción =
base * porcentaje / 100, redondeada a unidad monetaria menor. Faltante hipotético =
max(0, faltante declarado - reducción). No se suman filas alternativas, no se guardan
aportes ni se recuperan gastos pasados. Sin meta elegida no se inventa objetivo.

La meta se elige si es la única o si hay coincidencia explícita no ambigua; de lo
contrario se pregunta cuál. Se pide saldo disponible separado del ahorro reservado,
obligaciones restantes, ingresos esperados si no hay registros, fecha si falta y
confirmación de integridad/repetición de los gastos. No se estima capacidad neta ni
fecha de cumplimiento con estos supuestos. Contestar estas preguntas no guarda datos
ni crea automáticamente un plan: por ahora los datos persistentes se corrigen en
sus formularios y el escenario se vuelve a consultar.

Pruebas: importes exactos 8.500/17.000/25.500 COP para base 85.000; faltante tras
aporte hipotético de 17.000 = 1.083.000 COP. Protección de arriendo y obligaciones
opcionales, ausencia de metas, garantía de ejecución y ausencia de escrituras.
147 pruebas aprobadas en la suite completa.

Verificación real en navegador: Qwen llamó las cuatro herramientas en el paso 1,
todas OK. Se observaron los tres importes y faltantes calculados, el arriendo
protegido y las cuatro preguntas. Hash del volcado SQL QA y hash de la base original
sin cambios después de consultar. Evidencia: escenarios_meta_navegador.json.

## Ahorro mensual declarado y plazo

Ahora la pregunta puede incluir `ahorro mensual ficticio de 3500 INR`. Si la meta
ya tiene fecha límite, Python calcula aportes desde el próximo mes hasta el mes
límite, faltante/ahorro mensual redondeado hacia arriba y mínimo mensual necesario.
Se utiliza el importe literal validado y se rechaza una moneda distinta; el modelo
no inventa ni convierte esa cantidad. No se suma ningún recorte al ahorro declarado
para evitar doble conteo. No se actualiza el ahorro guardado de la meta.

Ejemplo académico: objetivo INR 20.000, ahorrado 1.000, faltante 19.000, fecha límite
30/06/2027, fecha de referencia 13/12/2026. Seis aportes posibles (enero-junio),
ahorro declarado 3.500 al mes, tiempo necesario seis meses; mínimo mensual INR
3.166,67. Es un supuesto disponible después de cubrir obligaciones, no una predicción
basada en el ahorro histórico del estudiante ni una verificación bancaria.
157 pruebas aprobadas, incluidos plazo, suficiencia/insuficiencia, moneda y ausencia
de escrituras. La fecha se cambió únicamente en la meta de la sesión demo en memoria.

Verificación en navegador: plazo 30/06/2027 guardado solo en meta temporal INR,
ahorro ficticio 3.500 extraído del mensaje. La respuesta muestra seis meses, mínimo
3.166,67 INR y que los supuestos alcanzarían. El ahorro guardado sigue en 1.000 INR;
no se guardaron aportes. Se evita volver a consultar al modelo cuando ya están
gastos, metas y escenario y no se solicitaron obligaciones adicionales.
