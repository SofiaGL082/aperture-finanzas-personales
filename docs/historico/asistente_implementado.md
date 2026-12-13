# Asistente implementado · 13 de diciembre de 2026

## Arquitectura real

`core/agente.py`: LangChain, ChatOllama qwen2.5:7b y esquemas Pydantic. Dos etapas:
clasificar intención y extraer parámetros. No hay agente con ejecución arbitraria.
El despachador solo permite las funciones financieras definidas. Resumen y recorte
se exponen mediante StructuredTool. Preparar movimientos crea un objeto de sesión;
la función de escritura no es una herramienta accesible al LLM.

`core/asistente.py`: categorías sugeridas, borradores vinculados al perfil, consultas,
recortes y búsqueda léxica de fichas. La clasificación de comercios conocidos usa
reglas; el modelo interpreta el resto. No se publican probabilidades de confianza
inventadas. Una categoría sugerida siempre puede corregirse.

`core/finanzas_asistente.py`: importes con Decimal, reparto orientativo y amortización.
Las tasas y porcentajes de escenarios se toman del texto explícito, no de una
fracción reinterpretada por el LLM. Si falta la unidad temporal de la tasa, pide
aclaración. La última cuota ajusta redondeo y el saldo final debe ser cero.

`interfaz/paginas/asistente.py`: cuatro pestañas, acciones claras y detalles plegables.
Confirma movimientos con categoría, importe y fecha visibles. Solo tras revisar
se hace una escritura atómica mediante el repositorio. El borrador no puede
confirmarse dos veces; cambiar de perfil limpia conversación y propuestas.

## Educación financiera

`data/conocimiento/guias.json` contiene resúmenes propios, institución, enlace,
fecha de revisión y límites de nueve fichas. Se recuperan por tema, sin embeddings,
sin entrenamiento y sin navegar por páginas a petición del modelo. No se presenta
esta recuperación simple como un sistema RAG vectorial completo.

Fuentes:
- FTC: https://consumidor.gov/su-dinero/como-hacer-un-presupuesto
- CFPB: https://files.consumerfinance.gov/f/documents/cfpb_building_block_activities_analyzing-budgets_guide.pdf
- CONDUSEF: https://www.gob.mx/condusef/es/articulos/fondo-de-emergencia-tu-mejor-aliado-en-los-momentos-dificiles
- CFPB, amortización: https://www.consumerfinance.gov/ask-cfpb/what-is-amortization-and-how-could-it-affect-my-auto-loan-en-771/
- Banco de la República, UVR: https://www.banrep.gov.co/sites/default/files/SCE_GT_UVR_Ficha_metodologica_V3.pdf
- SFC, tasas: https://www.superfinanciera.gov.co/preguntas-frecuentes/12/12-tasas-de-interes/

Se distinguen referencias estadounidenses/mexicanas y conceptos colombianos.
La ficha de amortización es conceptual, no regulación de vivienda en Colombia.
No se ofrecen rendimientos, aprobación crediticia ni tasas actuales. La distribución
50/30/20 usa ingreso neto como referencia; adaptar a obligaciones reales.

## Verificación realizada

Pruebas unitarias con SQLite en memoria: confirmación, atomicidad, aislamiento,
doble envío, categorías, dinero exacto, tasa EA, recortes y protección de esenciales.

Pruebas reales con el modelo local: preparación de Netflix y almuerzo, consulta
de gastos, recorte, guías y extracción de condiciones de vivienda. Se detectaron
errores del modelo pequeño y una interpretación porcentual errónea; se cambió al
modelo 7b y se protege la tasa literal en Python. El modelo todavía puede extraer
mal otros campos: la revisión de parámetros y la confirmación son imprescindibles.

Streamlit AppTest con modelo real y SQLite de prueba separado: una frase produjo
dos borradores, no escribió antes de confirmar, confirmó y comprobó dos registros
en historial sin excepciones. No se modificó la base personal para estas pruebas.

Navegador: navegación a Asistente, cálculo de vivienda y fichas citadas. En el caso
ilustrativo 300 millones de vivienda, 90 millones de inicial, 12% EA, 20 años:
cuota base aproximada 2.223.109 COP, sin costos adicionales. Se corrigió un problema
visual donde dos símbolos $ se interpretaban como fórmula Markdown.

Pendiente de ampliar: pruebas con otras frases, accesibilidad con lector real,
móvil físico, rendimiento en otros equipos y costos adicionales de créditos.
No hay garantía de interpretación correcta de cualquier frase. El arranque en frío
puede tardar decenas de segundos; no ocultar esta limitación en la presentación.

## Modelo local y privacidad

Configuración por variables FINTWIN_OLLAMA_URL/FINTWIN_OLLAMA_MODEL, localhost
obligatorio, sin API externa. El modelo se ejecuta en este computador. La consulta
de SQLite fija el perfil en Python, no acepta un ID elegido por el modelo.
No se guarda el historial del chat en otra base ni se envían extractos completos.
La aplicación sigue sin autenticación; usar datos ficticios para una demo pública.

`.fintwin-local.json` contiene rutas de instalación específicas de este computador
y está ignorado por Git. No se incluyen pesos ni ejecutables del motor en el repo.
El script inicia el servicio oculto, limitado a localhost, y conserva SQLite.

## Monedas y modelos predictivos

Conversión para visualización requiere moneda y tasa histórica verificadas,
conservando montos originales. MoneyData no tiene una moneda explícita verificada
en el adaptador; Berka no debe recibir una tasa actual para toda su historia.
Convertir a COP no corrige hábitos, población, calendario ni semántica de variables.
Los modelos en proporciones ya reducen dependencia de escala; aun así fallaron en
el caso externo. No se presentan como predicción personal en esta interfaz.


## Presupuestos y obligaciones incorporados

Migraciones v3 y v4, anexadas sin modificar v1/v2. Presupuestos por perfil/categoría/
mes, en unidades mínimas de la moneda base. Umbral configurable (80% inicial),
comparaciones exactas antes de redondear porcentajes para pantalla. Aviso agregado
en Inicio, Registrar y Asistente. No es detección predictiva ni consejo institucional.

Obligaciones por perfil con nombre, monto, categoría, próximo vencimiento y
frecuencia mensual/anual/única. El pago marcado avanza un vencimiento; usa el día
original para meses cortos y evita doble marcado con vencimiento esperado.
No hay débitos automáticos ni conexión bancaria. Un pago marcado no se registra
como gasto para evitar duplicar un movimiento ya existente. Requiere registrar el
movimiento real aparte. Los avisos son al abrir la app, no email/push/calendario.

Consultas de meses: febrero sin año usa la ocurrencia más reciente no futura;
últimos N meses usa N meses completos, excluye el actual salvo petición expresa.
Se muestran fechas y comparación con el bloque anterior de igual duración.
Un mes vacío no demuestra gasto cero. La comparación se abstiene de afirmar
mejoría si el periodo es parcial o faltan registros comparables.

## Fuentes adicionales solicitadas

- Chase, JPMorgan Chase, seguimiento de presupuestos:
  https://www.chase.com/personal/banking/education/budgeting-saving/how-to-stick-to-a-budget
- Duke, oficina de préstamos y finanzas personales:
  https://personalfinance.duke.edu/finances-school/budgeting-school/
- Stanford, bienestar financiero:
  https://studentaffairs.stanford.edu/tip-month-take-care-financial-health

Referencias educativas, sin afiliación ni aval institucional. No se copiaron tasas
ni límites personales de esas fuentes. Jane Street se revisó como firma de trading
(https://www.janestreet.com/); no se encontró en la búsqueda realizada una guía
oficial pertinente para presupuestos personales y no se le atribuyen consejos.

## Verificación final ampliada

136 pruebas unitarias pasan. Además, pruebas reales del modelo local respondieron
las acciones pendientes, febrero y últimos tres meses con fechas esperadas.
AppTest verificó las seis pantallas mediante la navegación de app.py sin excepciones.
La prueba directa de páginas con st.page_link dio un error del harness por faltar
metadatos de navegación; se resolvió probando la aplicación completa, sin cambiar
el comportamiento de enlaces para ocultarlo. Script de arranque validado con el
parser de PowerShell. Sigue pendiente móvil físico y lector de pantalla real.
