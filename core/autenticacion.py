"""Identidad local, sesiones revocables y repositorio limitado a su propietario."""
import hashlib,hmac,secrets,time,re,sqlite3,inspect
from core.monedas import exponente

ITERACIONES=600000

def _alias(valor):
    valor=valor.strip().lower()
    if not re.fullmatch(r'[a-z0-9._-]{3,64}',valor):raise ValueError('Usa un usuario de 3 a 64 letras sin tildes, números, punto, guion o guion bajo.')
    return valor

def hash_clave(clave):
    if not 12<=len(clave)<=128:raise ValueError('La contraseña debe tener entre 12 y 128 caracteres.')
    salt=secrets.token_hex(16)
    digest=hashlib.pbkdf2_hmac('sha256',clave.encode(),bytes.fromhex(salt),ITERACIONES).hex()
    return f'pbkdf2_sha256${ITERACIONES}${salt}${digest}'

def verificar(clave,almacenada):
    if len(clave)>128:return False
    try:
        algoritmo,n,salt,digest=almacenada.split('$')
        if algoritmo!='pbkdf2_sha256' or int(n)!=ITERACIONES:return False
        actual=hashlib.pbkdf2_hmac('sha256',clave.encode(),bytes.fromhex(salt),int(n)).hex()
        return hmac.compare_digest(actual,digest)
    except (ValueError,TypeError):return False

def huella(token):return hashlib.sha256(token.encode()).hexdigest()

class Autenticacion:
    def __init__(self,repo):self.repo=repo
    def registrar(self,alias,clave,nombre,moneda,codigo=''):
        alias=_alias(alias);digest=hash_clave(clave);exponente(moneda)
        if not nombre.strip() or len(nombre)>80:raise ValueError('Escribe un nombre de hasta 80 caracteres.')
        try:
            with self.repo.unidad_trabajo():
                con=self.repo._con
                if codigo:
                    fila=con.execute('SELECT usuario_id FROM vinculaciones WHERE codigo_hash=? AND expira>?',(huella(codigo.strip()),time.time())).fetchone()
                    if not fila:raise ValueError('Código de vinculación inválido o vencido.')
                    u=self.repo.obtener_usuario(fila[0])
                    if u.es_demo or u.moneda!=moneda:raise ValueError('El perfil debe ser personal y conservar su moneda original.')
                    if con.execute('SELECT 1 FROM cuentas WHERE usuario_id=?',(u.id,)).fetchone():raise ValueError('Este perfil ya tiene una cuenta.')
                else:u=self.repo.crear_usuario(nombre,moneda)
                con.execute('INSERT INTO cuentas VALUES(?,?,?)',(u.id,alias,digest))
                if codigo:con.execute('DELETE FROM vinculaciones WHERE usuario_id=?',(u.id,))
            return u
        except sqlite3.IntegrityError:raise ValueError('No se pudo crear la cuenta. Elige otro nombre de usuario.')
    def entrar(self,alias,clave):
        try:alias=_alias(alias)
        except ValueError:raise ValueError('Usuario o contraseña incorrectos.')
        ahora=time.time()
        with self.repo.unidad_trabajo():
            con=self.repo._con
            intento=con.execute('SELECT cantidad,hasta FROM accesos_fallidos WHERE alias=?',(alias,)).fetchone()
            if intento and intento[0]>=5 and intento[1]>ahora:raise ValueError('Demasiados intentos. Vuelve a intentarlo en 15 minutos.')
            fila=con.execute('SELECT usuario_id,hash_clave FROM cuentas WHERE alias=?',(alias,)).fetchone()
            # Mismo trabajo criptográfico incluso cuando la cuenta no existe.
            dummy=f'pbkdf2_sha256${ITERACIONES}$'+('00'*16)+'$'+('00'*32)
            ok=verificar(clave,fila[1] if fila else dummy)
            if not ok:
                cantidad=(intento[0] if intento and intento[1]>ahora else 0)+1
                con.execute('INSERT INTO accesos_fallidos VALUES(?,?,?) ON CONFLICT(alias) DO UPDATE SET cantidad=excluded.cantidad,hasta=excluded.hasta',(alias,cantidad,ahora+900))
            else:
                con.execute('DELETE FROM accesos_fallidos WHERE alias=?',(alias,))
                con.execute('DELETE FROM sesiones WHERE expira<=?',(ahora,))
                token=secrets.token_urlsafe(32)
                con.execute('INSERT INTO sesiones VALUES(?,?,?)',(huella(token),fila[0],ahora+8*3600))
        if not ok:raise ValueError('Usuario o contraseña incorrectos.')
        return token
    def usuario(self,token):
        if not token:return None
        fila=self.repo._con.execute('SELECT usuario_id FROM sesiones WHERE token_hash=? AND expira>?',(huella(token),time.time())).fetchone()
        return self.repo.obtener_usuario(fila[0]) if fila else None
    def salir(self,token):
        if token:
            with self.repo.unidad_trabajo():self.repo._con.execute('DELETE FROM sesiones WHERE token_hash=?',(huella(token),))
    def codigo_local(self,usuario_id):
        u=self.repo.obtener_usuario(usuario_id)
        if not u or u.es_demo:raise ValueError('Perfil personal inexistente.')
        with self.repo.unidad_trabajo():
            if self.repo._con.execute('SELECT 1 FROM cuentas WHERE usuario_id=?',(usuario_id,)).fetchone():raise ValueError('El perfil ya tiene cuenta.')
            token=secrets.token_urlsafe(32)
            self.repo._con.execute('DELETE FROM vinculaciones WHERE usuario_id=?',(usuario_id,))
            self.repo._con.execute('INSERT INTO vinculaciones VALUES(?,?,?)',(huella(token),usuario_id,time.time()+86400))
        return token

class RepositorioPersonal:
    """Fachada de autorización. No expone conexión, usuarios ajenos ni métodos nuevos."""
    PERMITIDOS={'obtener_usuario','listar_movimientos','agregar_movimiento','agregar_movimientos',
        'actualizar_movimiento','eliminar_movimiento','eliminar_importados','normalizar_movimiento',
        'guardar_meta','listar_metas','eliminar_meta','guardar_presupuesto','listar_presupuestos',
        'crear_obligacion','listar_obligaciones','marcar_obligacion_pagada','guardar_tasa','obtener_tasa','unidad_trabajo'}
    def __init__(self,repo,resolver):self.__repo=repo;self.__resolver=resolver
    def __getattr__(self,nombre):
        if nombre not in self.PERMITIDOS:raise AttributeError('Operación no disponible.')
        funcion=getattr(self.__repo,nombre)
        def invocar(*args,**kwargs):
            u=self.__resolver()
            if u is None:raise PermissionError('Inicia sesión de nuevo.')
            ligados=inspect.signature(funcion).bind(*args,**kwargs).arguments
            if 'usuario_id' in ligados and ligados['usuario_id']!=u.id:raise PermissionError('Acceso no autorizado.')
            for key in ('m','meta'):
                if key in ligados and ligados[key].usuario_id!=u.id:raise PermissionError('Acceso no autorizado.')
            if 'movimientos' in ligados:
                ligados['movimientos']=list(ligados['movimientos'])
                if any(m.usuario_id!=u.id for m in ligados['movimientos']):raise PermissionError('Acceso no autorizado.')
            return funcion(**ligados)
        return invocar
