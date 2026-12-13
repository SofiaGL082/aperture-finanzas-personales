# Organización y estado real

Se conservan las rutas existentes para no romper importaciones, descargas ni hashes
referenciados por los protocolos. No se borran ni se trasladan datasets o registros.

## Aplicación

- app.py e interfaz/: pantallas y sesión de usuario.
- core/repositorio.py, autenticacion.py: SQLite, migraciones e identidad.
- core/reportes.py, metas.py, recomendaciones.py, monedas.py: lógica financiera.
- core/agente.py, agente_consultas.py, asistente.py: interpretación y herramientas.
- core/escenarios.py, finanzas_asistente.py, presupuestos.py: cálculos y avisos.
- data/conocimiento/: fichas consultadas por el asistente, búsqueda sencilla.
- scripts/iniciar_asistente.ps1 y vincular_perfil.py: operación local.

## Experimental pero conectado

core/clasificador_gastos.py lee data/processed/clasificador_gastos.joblib.
Su entrenamiento está en investigacion/clasificacion_gastos.py y la evaluación en
reports/clasificacion_gastos/. La app no lo reentrena al arrancar. Las reglas de
comercios y la revisión manual siguen disponibles. No es un predictor financiero.

## Investigación no conectada al usuario

Los demás módulos de investigacion/ construyen ejemplos, entrenan, calibran o
comparan modelos y fuentes externas. Los notebooks son exploraciones. Sus
resultados no se muestran como pronósticos fiables de gastos personales.
Berka y su evaluación con MoneyData aportan evidencia académica, incluida evidencia
negativa de generalización. TTRS conserva una revisión de viabilidad y limitaciones.
No se entrenaron redes neuronales para la app. No se accede a prueba/1998 al abrirla.

## Datos

La base privada no es un dataset de entrenamiento. Los ejemplos se cargan en una
base temporal por sesión y se descartan al salir. Los originales en data/demo/
y data/externos/ se conservan. Los artefactos predictivos en data/processed/ no son
el motor del asistente; la excepción conectada es el clasificador indicado arriba.

## Evidencia

Los JSON y CSV de reports/ documentan ejecuciones concretas. No se reescribieron
sus métricas durante esta organización. Los planes antiguos no describen
necesariamente funciones terminadas; se identifican en docs/README.md.
