# Usuarios del prototipo académico

- Crear cuenta: nombre, usuario, contraseña y moneda principal.
- Iniciar sesión: solo se muestran los datos de esa cuenta.
- Cerrar sesión: se limpia la sesión y el chat.
- Explorar un ejemplo: datos ficticios COP en memoria, separados de las cuentas.
  Al salir se descartan los cambios. No se crea una cuenta de ejemplo compartida.

No se añadieron correos, procesos legales ni cambios al resto del diseño.
Las contraseñas se guardan como hash PBKDF2-SHA256 con sal y 600.000 iteraciones,
no en texto plano. Sesiones de ocho horas, revocables; cinco intentos fallidos
bloquean el usuario 15 minutos. La autorización se comprueba en servidor, no solo
ocultando el selector. El agente usa el mismo acceso limitado al perfil.
Referencia técnica: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

## Registros anteriores

No se borraron perfiles de prueba ni datos personales. Se creó una copia privada
en data/backups/ (ignorada por Git). Las filas de las tablas existentes coinciden
con esa copia; las tablas de presupuestos/obligaciones ausentes en la base antigua
se crearon vacías. Los perfiles sin credenciales no se exponen en la web.

Para vincular tus registros anteriores a una cuenta, en la terminal local:

```powershell
python scripts/vincular_perfil.py
python scripts/vincular_perfil.py --perfil ID
```

La primera instrucción lista los perfiles personales sin cuenta. La segunda genera
un código de un solo uso, válido 24 horas. En Crear cuenta -> Ya tenía datos en esta
instalación introduces ese código y la moneda original. No se ha asignado ningún
perfil antiguo automáticamente. No compartas códigos ni archivos de la base.

Se elige moneda al crear la cuenta; cambiarla después requeriría una conversión
explícita y no se hace automáticamente. No hay recuperación de contraseña por
correo; guarda tu contraseña. La app continúa local, sin publicar Cloudflare.

Verificación: 155 pruebas aprobadas; registro/login y seis pantallas con AppTest;
acceso, moneda de registro, ejemplo y salida comprobados en navegador real.
