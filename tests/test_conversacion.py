from datetime import date
import pytest
from core.conversacion import completar_consulta,entrada_simple,respuesta_telecom
from core.agente_consultas import ejecutar_agente
from core.repositorio import Repositorio
from core.dominio import Meta

@pytest.mark.parametrize('texto,opcion',[('es un plan de celular','servicio'),('es internet','servicio'),('una compra de teléfono','telefono'),('no es un plan',None),('no sé',None)])
def test_aclaracion_telecom_sin_adivinar(texto,opcion):
 assert respuesta_telecom(texto)==opcion

@pytest.mark.parametrize('texto,cat,monto',[('me gasté 25.000 en McDonald’s','restaurantes',2500000),('gasté 40k en Netflix','entretenimiento',4000000)])
def test_gasto_simple(texto,cat,monto):
 from core.asistente import preparar_movimientos
 r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP')
 b=preparar_movimientos([entrada_simple(texto)],u,date(2026,12,13))
 assert b.filas[0]['categoria']==cat and b.filas[0]['monto']==monto
 assert not r.listar_movimientos(u.id)
 r.cerrar()

@pytest.mark.parametrize('texto',['gasté 40k en Claro','gasté 100 en Netflix ayer','gasté 100 en Netflix y 200 en Uber'])
def test_no_extrae_registro_incompleto(texto):
 assert entrada_simple(texto) is None

def test_ahorro_y_plazo_se_recuerdan_sin_cambiar_meta():
 r=Repositorio(':memory:');u=r.crear_usuario('Estudiante','INR')
 r.guardar_meta(Meta(None,u.id,'Portátil',2000000,100000))
 antes=r._con.total_changes;m={};h=date(2026,12,13)
 completar_consulta('Qué reducir para la meta del portátil en noviembre de 2026',m)
 q=completar_consulta('puedo ahorrar 3500 INR al mes',m)
 out=ejecutar_agente(r,u,h,q)['resultados'][-1]['resultado']
 assert out['plan_declarado']['meses_necesarios']==6
 q=completar_consulta('para el 30/06/2027',m)
 out=ejecutar_agente(r,u,h,q)['resultados'][-1]['resultado']
 assert out['periodo']=='2026-11'
 assert out['plan_declarado']['alcanza'] and out['plan_declarado']['meses_hasta_plazo']==6
 q=completar_consulta('puedo ahorrar 1000 INR al mes',m)
 out=ejecutar_agente(r,u,h,q)['resultados'][-1]['resultado']
 assert not out['plan_declarado']['alcanza']
 assert r.listar_metas(u.id)[0].fecha_limite is None and r._con.total_changes==antes
 r.cerrar()

def test_cambio_de_meta_no_reutiliza_ahorro():
 m={};completar_consulta('Qué reducir para mi portátil, ahorro mensual de 3500 INR',m)
 completar_consulta('Qué reducir para mi meta de viaje',m)
 assert 'ahorro' not in m

def test_seguimiento_periodo_no_arrastra_importes():
 m={};completar_consulta('Mis gastos de noviembre',m)
 assert completar_consulta('y en febrero',m)=='Consulta mis gastos y en febrero'

@pytest.mark.parametrize('texto',['puedo ahorrar -100 al mes','para el 31/02/2027'])
def test_aclaracion_invalida(texto):
 m={};completar_consulta('Qué reducir para mi portátil',m)
 with pytest.raises(ValueError):completar_consulta(texto,m)
