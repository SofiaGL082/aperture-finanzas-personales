import pytest
from datetime import date
from core.autenticacion import Autenticacion,RepositorioPersonal,hash_clave,verificar
from core.repositorio import Repositorio
from core.dominio import Meta

CLAVE='Ejemplo de clave segura 2026!'
@pytest.fixture
def auth():
 r=Repositorio();yield r,Autenticacion(r);r.cerrar()

def test_hash_salt_y_verificacion():
 a=hash_clave(CLAVE);b=hash_clave(CLAVE)
 assert a!=b and CLAVE not in a and verificar(CLAVE,a) and not verificar('otra',a)

def test_registro_login_revocacion_y_moneda(auth):
 r,a=auth;u=a.registrar('sara.test',CLAVE,'Sara','USD');token=a.entrar('SARA.TEST',CLAVE)
 assert a.usuario(token).id==u.id and a.usuario(token).moneda=='USD'
 assert not a.usuario('token-inventado')
 a.salir(token);assert a.usuario(token) is None

def test_bloqueo_persistente_tras_cinco_intentos(auth):
 r,a=auth;a.registrar('prueba',CLAVE,'QA','COP')
 for _ in range(5):
  with pytest.raises(ValueError,match='incorrectos'):a.entrar('prueba','mala')
 with pytest.raises(ValueError,match='Demasiados'):a.entrar('prueba',CLAVE)
 assert r._con.execute('SELECT cantidad FROM accesos_fallidos').fetchone()[0]==5

def test_fachada_no_acepta_id_ajeno_ni_objetos_ajenos(auth):
 r,a=auth;u=a.registrar('uno',CLAVE,'Uno','COP');otro=a.registrar('dos',CLAVE,'Dos','USD')
 token=a.entrar('uno',CLAVE);f=RepositorioPersonal(r,lambda:a.usuario(token))
 r.guardar_meta(Meta(None,otro.id,'Privada',10000,0))
 with pytest.raises(PermissionError):f.listar_metas(otro.id)
 with pytest.raises(PermissionError):f.guardar_meta(Meta(None,otro.id,'Ataque',1000,0))
 with pytest.raises(PermissionError):f.crear_obligacion(otro.id,'Ataque',1000,'vivienda',date(2026,12,13),'mensual')
 with pytest.raises(AttributeError):f.listar_usuarios()
 with pytest.raises(AttributeError):_ = f._con
 assert f.listar_metas(u.id)==[]
 a.salir(token)
 with pytest.raises(PermissionError):f.listar_metas(u.id)

def test_legado_no_se_reclama_por_nombre(auth):
 r,a=auth;viejo=r.crear_usuario('Sara','COP');r.guardar_meta(Meta(None,viejo.id,'Portátil',120000000,10000000))
 nuevo=a.registrar('sara.nueva',CLAVE,'Sara','COP')
 assert nuevo.id!=viejo.id and r.listar_metas(nuevo.id)==[]
 codigo=a.codigo_local(viejo.id)
 assert codigo not in str(r._con.execute('SELECT * FROM vinculaciones').fetchall())
 vinculado=a.registrar('sara.original',CLAVE,'Sara','COP',codigo)
 assert vinculado.id==viejo.id and r.listar_metas(vinculado.id)[0].ahorrado==10000000
 with pytest.raises(ValueError):a.registrar('sara.otra',CLAVE,'Sara','COP',codigo)
 assert len(r.listar_metas(viejo.id))==1

def test_rechaza_reetiquetar_moneda_y_codigo_no_se_consume(auth):
 r,a=auth;u=r.crear_usuario('Original','USD');codigo=a.codigo_local(u.id)
 with pytest.raises(ValueError,match='moneda'):a.registrar('prueba',CLAVE,'QA','COP',codigo)
 assert r.obtener_usuario(u.id).moneda=='USD'
 assert a.registrar('prueba',CLAVE,'QA','USD',codigo).id==u.id

def test_cuenta_duplicada_no_deja_perfil_huerfano(auth):
 r,a=auth;a.registrar('prueba',CLAVE,'QA','COP');n=len(r.listar_usuarios())
 with pytest.raises(ValueError):a.registrar('prueba',CLAVE,'Otro','COP')
 assert len(r.listar_usuarios())==n

def test_sesion_expirada_no_accede(auth):
 r,a=auth;a.registrar('prueba',CLAVE,'QA','COP');token=a.entrar('prueba',CLAVE)
 r._con.execute('UPDATE sesiones SET expira=0');r._con.commit()
 assert a.usuario(token) is None
