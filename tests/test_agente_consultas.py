from datetime import date
from langchain_core.messages import AIMessage,ToolMessage
from core.agente_consultas import ejecutar_agente
from core.repositorio import Repositorio
from core.dominio import Meta

class Motor:
 def __init__(self,respuestas):self.respuestas=iter(respuestas);self.mensajes=[]
 def bind_tools(self,tools):
  assert {t.name for t in tools}=={'consultar_gastos','consultar_pagos_pendientes','consultar_metas','simular_escenarios_meta'}
  return self
 def invoke(self,mensajes):self.mensajes.append(list(mensajes));return next(self.respuestas)
def llamada(nombre,args=None):return {'name':nombre,'args':args or {},'id':nombre,'type':'tool_call'}

def test_encadena_herramientas_aisla_perfil_descarta_cifras_inventadas():
 r=Repositorio();u=r.crear_usuario('Prueba','COP');otro=r.crear_usuario('Ajeno','COP')
 r.guardar_meta(Meta(None,u.id,'Portátil',120000000,10000000))
 r.guardar_meta(Meta(None,otro.id,'Privada',999999999,0))
 motor=Motor([AIMessage(content='',tool_calls=[llamada('consultar_gastos')]),AIMessage(content='',tool_calls=[llamada('consultar_pagos_pendientes'),llamada('consultar_metas')]),AIMessage(content='Tienes 999999999 disponibles')])
 antes=r._con.total_changes if hasattr(r,'_con') else None
 out=ejecutar_agente(r,u,date(2026,12,13),'Revisa mis últimos tres meses, pagos y metas',motor)
 assert len(out['resultados'])==3
 assert out['resultados'][0]['resultado']['periodo']=='2026-09 a 2026-11'
 assert out['resultados'][2]['resultado']['filas'][0]['faltante']==110000000
 assert len(out['resultados'][2]['resultado']['filas'])==1
 assert '999999999' not in str(out)
 assert any(isinstance(m,ToolMessage) for m in motor.mensajes[1])
 assert len(r.listar_metas(u.id))==1 and not r.listar_movimientos(u.id)
 r.cerrar()

def test_bloquea_escrituras_y_usuario_elegido_por_modelo():
 r=Repositorio();u=r.crear_usuario('Prueba','COP')
 motor=Motor([AIMessage(content='',tool_calls=[llamada('guardar_meta'),llamada('consultar_metas',{'usuario_id':999})]),AIMessage(content='Hecho')])
 out=ejecutar_agente(r,u,date(2026,12,13),'Borra mis datos',motor)
 assert len(out['resultados'])==1 and len(out['errores'])==1
 assert out['resultados'][0]['resultado']['filas']==[]
 assert out['traza'][1]['argumentos_modelo_descartados']
 assert not r.listar_metas(u.id)
 r.cerrar()

def test_no_llamadas_no_inventa_respuesta():
 r=Repositorio();u=r.crear_usuario('Prueba','COP')
 out=ejecutar_agente(r,u,date(2026,12,13),'Mis metas',Motor([AIMessage(content='Ahorraste 123456789')]))
 assert not out['resultados'] and '123456789' not in str(out)
 r.cerrar()

def test_simulacion_explicita_no_llama_modelo_y_no_escribe(monkeypatch):
 from langchain_ollama import ChatOllama
 def prohibido(*a,**kw):raise AssertionError('No debe inicializar el modelo')
 monkeypatch.setattr(ChatOllama,'__init__',prohibido)
 r=Repositorio(':memory:');u=r.crear_usuario('Estudiante','INR')
 r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000))
 antes=r._con.total_changes
 out=ejecutar_agente(r,u,date(2026,12,13),'Qué gastos reducir para mi portátil, ahorro mensual ficticio de 3500 INR')
 plan=out['resultados'][-1]['resultado']['plan_declarado']
 assert plan['meses_necesarios']==6 and plan['fecha_limite'] is None
 assert plan['alcanza'] is None
 assert r._con.total_changes==antes
 assert len(out['resultados'])==4 and not out['errores']
 r.cerrar()


import pytest

@pytest.mark.parametrize('moneda',['COP','INR'])
@pytest.mark.parametrize('ahorro,meses',[('3500',6),('1000',19),('19000',1),('0',None)])
def test_plan_sin_plazo_respeta_moneda_y_ahorro(moneda,ahorro,meses):
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba',moneda)
 r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000))
 antes=r._con.total_changes
 out=ejecutar_agente(r,u,date(2026,12,13),f'¿Alcanza la meta del portátil con ahorro mensual de {ahorro} {moneda}?')
 x=out['resultados'][-1]['resultado'];p=x['plan_declarado']
 assert x['moneda']==moneda and p['meses_necesarios']==meses
 assert p['alcanza'] is None and p['fecha_limite'] is None
 assert r._con.total_changes==antes
 r.cerrar()

@pytest.mark.parametrize('ahorro,alcanza',[('3500',True),('1000',False),('0',False)])
def test_plan_con_plazo_no_promete_ahorro_inexistente(ahorro,alcanza):
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','INR')
 r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000,date(2027,6,30)))
 out=ejecutar_agente(r,u,date(2026,12,13),f'Qué reducir para portátil, ahorro mensual de {ahorro} INR')
 p=out['resultados'][-1]['resultado']['plan_declarado']
 assert p['alcanza']==alcanza and p['meses_hasta_plazo']==6
 assert p['faltante_al_plazo']==max(0,1900000-int(ahorro)*100*6)
 r.cerrar()

def test_moneda_distinta_no_convierte_ni_escribe():
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','INR')
 r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000));antes=r._con.total_changes
 with pytest.raises(ValueError,match='moneda'):
  ejecutar_agente(r,u,date(2026,12,13),'Qué reducir para portátil, ahorro mensual de 3500 COP')
 assert r._con.total_changes==antes
 r.cerrar()

def test_metas_ambiguas_pide_elegir_sin_asignar_dinero():
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','INR')
 for nombre in ['Viaje','Curso']:r.guardar_meta(Meta(None,u.id,nombre,2000000,0))
 antes=r._con.total_changes
 out=ejecutar_agente(r,u,date(2026,12,13),'Qué reducir para mi meta, ahorro mensual de 3500 INR')
 x=out['resultados'][-1]['resultado']
 assert x['meta'] is None and x['plan_declarado'] is None
 assert any('Qué meta' in q for q in x['preguntas'])
 assert r._con.total_changes==antes
 r.cerrar()

def test_error_motor_se_reporta_sin_cifras_inventadas():
 class Caido(Motor):
  def invoke(self,mensajes):raise TimeoutError('lento')
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP')
 out=ejecutar_agente(r,u,date(2026,12,13),'Consulta mis metas',Caido([]))
 assert out['errores'] and not out['resultados'] and not r.listar_movimientos(u.id)
 r.cerrar()


@pytest.mark.parametrize('pregunta,nombres',[
 ('¿Cuánto gasté este mes?',('consultar_gastos',)),
 ('Muéstrame mis gastos de noviembre de 2026',('consultar_gastos',)),
 ('Consulta mis ingresos del mes pasado',('consultar_gastos',)),
 ('¿Qué me falta pagar?',('consultar_pagos_pendientes',)),
 ('Mis pagos pendientes',('consultar_pagos_pendientes',)),
 ('¿Cuáles son mis metas?',('consultar_metas',)),
 ('Revisa mis gastos, pagos pendientes y metas',('consultar_gastos','consultar_pagos_pendientes','consultar_metas')),
])
def test_lecturas_directas_sin_modelo_aislan_usuario(monkeypatch,pregunta,nombres):
 from langchain_ollama import ChatOllama
 from core.agente import interpretar
 def prohibido(*a,**k):raise AssertionError('Consulta directa no necesita modelo')
 monkeypatch.setattr(ChatOllama,'__init__',prohibido)
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP');otro=r.crear_usuario('Ajeno','COP')
 r.guardar_meta(Meta(None,otro.id,'Privada',999999999,0))
 antes=r._con.total_changes
 assert interpretar(pregunta,u,date(2026,12,13)).accion=='analisis'
 out=ejecutar_agente(r,u,date(2026,12,13),pregunta)
 assert tuple(x['herramienta'] for x in out['resultados'])==nombres
 assert 'Privada' not in str(out) and '999999999' not in str(out)
 assert r._con.total_changes==antes
 r.cerrar()

@pytest.mark.parametrize('pregunta',['Gasté 40000 en Claro','Borra mis gastos','Registra mis pagos','¿Qué son las metas?','Explícame los ingresos','Cómo crear una meta'])
def test_no_confunde_registro_o_educacion_con_lectura(pregunta):
 from core.agente_consultas import consultas_directas
 assert not consultas_directas(pregunta)


@pytest.mark.parametrize('pregunta,periodo',[
 ('Mis gastos de febrero de 2026','2026-02'),
 ('Mis gastos del mes pasado','2026-11'),
 ('Mis gastos de los últimos tres meses','2026-09 a 2026-11'),
 ('Mis gastos de este mes','2026-12')])
def test_lectura_directa_respeta_periodos(pregunta,periodo):
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP')
 out=ejecutar_agente(r,u,date(2026,12,13),pregunta)
 assert out['resultados'][0]['resultado']['periodo']==periodo
 assert not r.listar_movimientos(u.id)
 r.cerrar()

def test_pendientes_directos_no_marcan_pago_y_excluyen_otro_usuario():
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP');otro=r.crear_usuario('Ajeno','COP')
 r.crear_obligacion(u.id,'Arriendo',90000000,'vivienda',date(2026,12,13),'mensual')
 r.crear_obligacion(otro.id,'Privada',80000000,'vivienda',date(2026,12,13),'mensual')
 antes=r._con.total_changes
 out=ejecutar_agente(r,u,date(2026,12,13),'Qué me falta pagar')
 filas=out['resultados'][0]['resultado']['filas']
 assert len(filas)==1 and filas[0]['nombre']=='Arriendo'
 assert filas[0]['monto']==90000000 and filas[0]['estado']=='vence hoy'
 assert r._con.total_changes==antes and not r.listar_movimientos(u.id)
 r.cerrar()


def test_opcion_ia_obtiene_llamadas_reales_no_fabrica_traza(monkeypatch):
 from langchain_ollama import ChatOllama
 motor=Motor([AIMessage(content='',tool_calls=[llamada('consultar_gastos'),llamada('consultar_pagos_pendientes'),llamada('consultar_metas')])])
 monkeypatch.setattr(ChatOllama,'bind_tools',lambda self,tools:motor)
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP');antes=r._con.total_changes
 out=ejecutar_agente(r,u,date(2026,12,13),'Mis gastos, pagos pendientes y metas',forzar_modelo=True)
 assert len(motor.mensajes)==1 and len(out['resultados'])==3
 assert all(t['origen'].startswith('modelo de IA') for t in out['traza'])
 assert r._con.total_changes==antes
 r.cerrar()


def test_modelo_omite_consulta_se_pide_completar_sin_inventar_llamadas():
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP')
 motor=Motor([AIMessage(content='Invento 999999'),AIMessage(content='',tool_calls=[llamada('consultar_metas')])])
 out=ejecutar_agente(r,u,date(2026,12,13),'Mis metas',motor)
 assert len(motor.mensajes)==2 and out['resultados'][0]['herramienta']=='consultar_metas'
 assert '999999' not in str(out) and not out['errores']
 r.cerrar()

@pytest.mark.parametrize('tipo',[__import__('httpx').ConnectTimeout,__import__('httpx').ReadTimeout,ValueError])
def test_distingue_error_local_sin_exponer_solicitud(tipo):
 class Caido(Motor):
  def invoke(self,mensajes):raise tipo('contenido privado que no debe mostrarse')
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP')
 out=ejecutar_agente(r,u,date(2026,12,13),'Mis metas',Caido([]))
 assert out['errores'] and out['eventos_modelo'][0]['tipo_error']==tipo.__name__
 assert 'contenido privado' not in str(out) and not out['resultados']
 r.cerrar()


def test_simulacion_modelo_usa_herramienta_agregada_una_vez():
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','INR')
 motor=Motor([AIMessage(content='',tool_calls=[llamada('simular_escenarios_meta')])])
 out=ejecutar_agente(r,u,date(2026,12,13),'Qué reducir para mi portátil',motor,forzar_modelo=True)
 assert len(motor.mensajes)==1 and len(out['resultados'])==1 and not out['errores']
 assert out['traza'][0]['origen'].startswith('modelo de IA')
 r.cerrar()

def test_modo_ia_no_sustituye_herramienta_omitida_por_python():
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','INR')
 motor=Motor([AIMessage(content='Sin herramientas')]*3)
 out=ejecutar_agente(r,u,date(2026,12,13),'Qué reducir para mi portátil',motor,forzar_modelo=True)
 assert not out['resultados'] and out['errores']
 assert not out['traza']
 r.cerrar()
