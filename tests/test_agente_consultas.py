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
