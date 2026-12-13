from datetime import date
from core.repositorio import Repositorio
from core.dominio import Meta
from core.asistente import preparar_movimientos,confirmar
from core.escenarios import escenarios_meta
from core.agente_consultas import ejecutar_agente
from langchain_core.messages import AIMessage

HOY=date(2026,12,13)
def preparar():
 r=Repositorio();u=r.crear_usuario('QA','COP')
 b=preparar_movimientos([{'descripcion':'Netflix','monto':'85000'},{'descripcion':'Arriendo','monto':'900000'}],u,HOY)
 confirmar(r,u,b,b.filas,HOY)
 r.crear_obligacion(u.id,'Arriendo',90000000,'vivienda',HOY,'mensual')
 r.guardar_meta(Meta(None,u.id,'Portátil',120000000,10000000))
 return r,u

def test_escenarios_exactos_no_recortan_arriendo_ni_guardan():
 r,u=preparar();antes=list(r._con.iterdump()) if hasattr(r,'_con') else None
 x=escenarios_meta(r,u,HOY,'Qué reducir este mes para el portátil')
 assert [f['reduccion_hipotetica'] for f in x['escenarios']]==[850000,1700000,2550000]
 assert x['escenarios'][1]['faltante_si_aportaras_esa_reduccion']==108300000
 assert {f['categoria'] for f in x['escenarios']}=={'entretenimiento'}
 assert x['obligaciones'][0]['monto']==90000000
 assert x['parcial'] and len(x['preguntas'])==4
 assert len(r.listar_movimientos(u.id))==2 and r.listar_metas(u.id)[0].ahorrado==10000000
 assert r.listar_obligaciones(u.id)[0]['ultimo_pago'] is None
 r.cerrar()

def test_protege_tambien_obligacion_en_categoria_opcional():
 r,u=preparar();r.crear_obligacion(u.id,'Netflix pendiente',8500000,'entretenimiento',HOY,'mensual')
 assert not escenarios_meta(r,u,HOY,'Recortar para meta')['escenarios'];r.cerrar()

def test_sin_metas_pide_meta_no_inventa_objetivo():
 r=Repositorio();u=r.crear_usuario('QA','COP');x=escenarios_meta(r,u,HOY,'Qué reducir para meta')
 assert x['meta'] is None and not x['escenarios'] and 'Qué meta' in x['preguntas'][0];r.cerrar()

def test_orquestador_no_omite_escenario_si_modelo_termina_sin_llamar():
 class Motor:
  def bind_tools(self,tools):return self
  def invoke(self,mensajes):return AIMessage(content='Tienes millones disponibles')
 r,u=preparar();x=ejecutar_agente(r,u,HOY,'Qué reducir para la meta del portátil',Motor())
 assert x['resultados'][0]['herramienta']=='simular_escenarios_meta'
 assert x['traza'][0]['origen']=='orquestador Python'
 assert 'millones' not in str(x);r.cerrar()


def test_ahorro_declarado_y_plazo_sin_modificar_meta():
 r=Repositorio();u=r.crear_usuario('Estudiante','INR')
 r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000,date(2027,6,30)))
 antes=list(r._con.iterdump())
 x=escenarios_meta(r,u,HOY,'Qué reducir para el portátil, ahorro mensual ficticio de 3500 INR')
 p=x['plan_declarado']
 assert p['meses_hasta_plazo']==6 and p['meses_necesarios']==6
 assert p['alcanza'] and p['total_aportes_al_plazo']==2100000
 assert p['ahorro_mensual_necesario']==316667
 assert antes==list(r._con.iterdump())
 r.cerrar()

def test_ahorro_insuficiente_y_moneda_no_se_inventa():
 import pytest
 r=Repositorio();u=r.crear_usuario('Estudiante','INR');r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000,date(2027,6,30)))
 p=escenarios_meta(r,u,HOY,'Qué reducir para meta, ahorro mensual de 1000 INR')['plan_declarado']
 assert not p['alcanza'] and p['faltante_al_plazo']==1300000
 with pytest.raises(ValueError,match='moneda'):escenarios_meta(r,u,HOY,'Qué reducir para meta, ahorro mensual de 3500 COP')
 r.cerrar()


def test_no_consulta_otra_vez_modelo_si_plan_ya_esta_completo():
 class Motor:
  llamadas=0
  def bind_tools(self,tools):return self
  def invoke(self,mensajes):
   self.llamadas+=1
   assert self.llamadas==1
   return AIMessage(content='',tool_calls=[{'name':n,'args':{},'id':n,'type':'tool_call'} for n in ['consultar_gastos','consultar_metas','simular_escenarios_meta']])
 r,u=preparar();m=Motor();x=ejecutar_agente(r,u,HOY,'Qué reducir para el portátil',m)
 assert m.llamadas==1 and not x['errores'] and len(x['resultados'])==3
 r.cerrar()
