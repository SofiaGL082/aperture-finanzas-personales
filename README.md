# FinTwin · Aperture

Prototipo académico de finanzas personales con Python, Streamlit y SQLite.

## Qué usa la app hoy

- Cuentas con usuario, contraseña y moneda; datos separados por cuenta.
- Registro de ingresos y gastos, historial, reportes, límites y pagos pendientes.
- Metas y escenarios de ahorro calculados en Python. No son predicciones garantizadas.
- Asistente local con Qwen, Ollama y LangChain: consulta gastos, pagos y metas,
  y calcula escenarios mediante herramientas. Los registros requieren confirmación.
- Simulación educativa de crédito de vivienda y guías financieras con fuentes.
- Ejemplos aislados: ficticio COP y estudiante INR con 277 movimientos.

**La app no utiliza los modelos de Berka para predecir gastos personales.**
El clasificador TF-IDF es experimental y está conectado como sugerencia revisable;
no debe confundirse con el modelo de lenguaje ni con predicción de gastos futuros.

## Ejecutar

Desde la raíz del proyecto, con Python 3.11 (versión comprobada localmente):

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\scripts\iniciar_asistente.ps1
```

Para el chat instala [Ollama](https://ollama.com/download/windows) y descarga
`ollama pull qwen2.5:7b`. En este equipo el script también puede usar la configuración
local `.fintwin-local.json`, ignorada por Git. Sin Ollama siguen disponibles los
formularios, reportes y simuladores. No necesitas entrenar Berka para abrir la app.

Crea tu cuenta o pulsa **Explorar un ejemplo**. Dentro del ejemplo elige
**Estudiante · INR (rupias indias)** para probar con sus movimientos. Las fechas se
ajustan para la demostración, se conserva la moneda y las metas añadidas son ficticias.
Los cambios del ejemplo no se guardan en cuentas reales.

Tus registros anteriores se conservan. Para vincularlos a una cuenta consulta
[Usuarios](docs/cuentas_y_privacidad.md).

## Dónde está cada parte

| Ruta | Contenido |
|---|---|
| `app.py`, `interfaz/`, `.streamlit/` | Pantallas, navegación y apariencia de la app |
| `core/` | Cálculos, repositorio, cuentas, asistente y clasificador conectado |
| `scripts/` | Inicio de la app y vinculación local de registros anteriores |
| `data/` | Base privada, ejemplos, fichas, fuentes externas y artefactos locales |
| `investigacion/` | Entrenamiento y evaluación fuera del uso diario de la app |
| `notebooks/` | Exploración de datos; no se ejecuta al abrir la app |
| `reports/` | Resultados de investigación y verificaciones de la aplicación |
| `tests/` | Pruebas del funcionamiento y de los experimentos |
| `docs/` | Documentación actual y protocolos históricos identificados |

Mapa detallado: [Organización](docs/organizacion.md).

## Qué quedó como investigación

Berka, MoneyData y TTRS se estudiaron para evaluar viabilidad y predicción.
Sus resultados y limitaciones permanecen en `investigacion/`, `notebooks/` y
`reports/`. No se cargan automáticamente en la cuenta de una persona.
Las cuentas de prueba y 1998 de Berka continúan reservados.

El entrenamiento del clasificador está en `investigacion/clasificacion_gastos.py`;
la app solo lee su artefacto local, si existe. Tiene pocos ejemplos, principalmente
en inglés, y puede abstenerse. [Resultados y límites](docs/clasificador_gastos.md).

[Guía de investigación](investigacion/README.md) · [Índice de documentos](docs/README.md)

## Datos y dependencias

La base de cuentas es `data/fintwin.db`, salvo que se configure `FINTWIN_DB`.
No subas a GitHub bases personales, contraseñas, configuración local o copias de
seguridad. [Mapa de datos](data/README.md).

- `requirements.txt`: ejecutar la app y sus módulos conectados.
- `requirements-investigacion.txt`: añade herramientas para experimentos.
- `requirements-eda.txt`: añade ejecución de notebooks.

Para comprobar toda la suite:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-investigacion.txt
.\.venv\Scripts\python.exe -m pytest -q
```

La app se ejecuta localmente; esta organización no publica ni despliega el proyecto.

## Trabajar en VS Code

Abre esta carpeta como proyecto. El intérprete está configurado en `.venv`.
En **Terminal → Ejecutar tarea** puedes elegir:

- **FinTwin: abrir app**: inicia Streamlit y el motor local disponible.
- **FinTwin: ejecutar pruebas**: ejecuta la suite sin generar cachés.

Los planes antiguos están en `docs/historico/`. Los notebooks y scripts de
investigación no se ejecutan automáticamente. El cargador CLI antiguo de demos
se retiró: para probar datos usa **Explorar un ejemplo**, que no escribe en tu cuenta.

## Antes de subir a GitHub

La base privada, los backups, modelos locales y configuración de Ollama están
ignorados por Git. En una copia sin esos archivos, la suite obtiene **159 pruebas
aprobadas y una omitida**: la omitida requiere el artefacto local del clasificador.
Sin ese artefacto, la app permite elegir categorías manualmente y conserva las
reglas conocidas. Para reproducirlo con los datasets de demostración:

```powershell
.\.venv\Scripts\python.exe -B investigacion/clasificacion_gastos.py
```

Ollama y Qwen se instalan aparte en cada equipo. No se incluyen en el repositorio.
GitHub Actions ejecuta las pruebas al recibir un push o una solicitud de cambios.
La revisión local no implica que los cambios ya estén publicados en GitHub.

### Ejemplo Sara

En **Explorar un ejemplo → Ejemplo → Sara · COP** se pueden consultar los cuatro movimientos y la meta compartidos para la demostración académica. La copia está en `data/ejemplos/sara.json`, conserva las fechas originales y no contiene credenciales. Cada sesión usa una copia temporal: los cambios no modifican los registros originales ni se conservan al salir.

Para un gasto simple como «gasté 40k en Claro» (también Tigo, Somos y WOM), el chat pregunta si se trata de un servicio o un teléfono. Servicio sugiere **Vivienda y servicios**; teléfono, **Compras y tecnología**. Reconoce `k` como miles en estas frases y exige revisar y confirmar antes de guardar. Esta aclaración usa reglas de Python.

Las consultas explícitas de recortes para una meta se resuelven directamente con herramientas de LangChain y cálculos Python, sin esperar una selección del modelo. El detalle «Cómo se obtuvo esta respuesta» identifica esta ruta. Si se declara ahorro mensual sin fecha límite, se calcula el número de meses necesario y se pide el plazo; no se modifica la meta.

Consultas explícitas como «¿Cuánto gasté en noviembre?», «¿Qué me falta pagar?» y «¿Cuáles son mis metas?» también usan la ruta directa de herramientas LangChain, incluso combinadas. No requieren que el modelo seleccione herramientas; los periodos e identidad se fijan en Python. Otras solicitudes siguen utilizando el modelo local y pueden tardar.

Para repetir las tres demostraciones y sus aclaraciones sin modificar registros, consulta [el guion de demostración](docs/demostracion_tres_flujos.md). Las consultas rápidas y aclaraciones admitidas funcionan incluso si el modelo local está apagado; las preguntas generales aún lo necesitan.

Para demostrar la selección real de herramientas por el modelo: **Asistente → ¿Qué puedo pedir? → Usar IA para elegir las consultas**. Consulta gastos, pagos y metas y abre **Cómo se obtuvo esta respuesta**. La traza diferencia llamadas del modelo de las rutas directas de Python. No habilita escrituras.
