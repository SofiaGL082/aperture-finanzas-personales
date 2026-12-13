from datetime import date
from decimal import Decimal
import pytest
from core.repositorio import Repositorio
from core.agente import Servicio,Decision,Credito
from core.asistente import preparar_movimientos,confirmar,resumen,recorte,buscar_guias
from core.finanzas_asistente import importe,credito_fijo,repartir_503020

HOY=date(2026,12,13)

@pytest.fixture
def perfil():
    r=Repositorio(':memory:');u=r.crear_usuario('Prueba','COP')
    yield r,u
    r.cerrar()


def test_confirmacion_obligatoria_y_una_sola_vez(perfil):
    r,u=perfil
    b=preparar_movimientos([{'descripcion':'Netflix','monto':'30.000'},{'descripcion':'Almuerzo','monto':'18.000'}],u,HOY)
    assert r.listar_movimientos(u.id)==[]
    assert b.filas[0]['categoria']=='entretenimiento'
    assert b.filas[0]['monto']==3000000
    assert b.filas[1]['categoria']=='restaurantes'
    confirmar(r,u,b,b.filas,HOY)
    assert resumen(r,u,HOY)['gastos']==4800000
    with pytest.raises(ValueError,match='ya se'):confirmar(r,u,b,b.filas,HOY)
    assert len(r.listar_movimientos(u.id))==2


def test_aisla_perfiles_y_revierte_lote(perfil):
    r,u=perfil;otro=r.crear_usuario('Otro','COP')
    b=preparar_movimientos([{'descripcion':'Netflix','monto':'100'}],u,HOY)
    with pytest.raises(ValueError,match='otro perfil'):confirmar(r,otro,b,b.filas,HOY)
    assert r.listar_movimientos(u.id)==[]
    b=preparar_movimientos([{'descripcion':'Netflix','monto':'100'},{'descripcion':'Almuerzo','monto':'50'}],u,HOY)
    filas=[dict(f) for f in b.filas];filas[-1]['categoria']='no_existe'
    with pytest.raises(ValueError):confirmar(r,u,b,filas,HOY)
    assert not b.usado and not r.listar_movimientos(u.id)


def test_recorte_es_exacto_y_protege_esenciales(perfil):
    r,u=perfil;b=preparar_movimientos([{'descripcion':'Netflix','monto':'30000'}],u,HOY);confirmar(r,u,b,b.filas,HOY)
    s=recorte(r,u,HOY,'entretenimiento','15')
    assert s['liberado']==450000 and s['nuevo_gasto']==2550000
    with pytest.raises(ValueError,match='esencial'):recorte(r,u,HOY,'vivienda','15')
    with pytest.raises(ValueError):recorte(r,u,HOY,'entretenimiento','31')


def test_importes_fechas_y_moneda_validos(perfil):
    r,u=perfil
    for valor in ('nan','-1','0','1.2345'):
        with pytest.raises(ValueError):importe(valor,'COP')
    assert importe('1.234,56','COP')==123456
    assert importe('30.000','COP')==3000000
    with pytest.raises(ValueError,match='otra moneda'):preparar_movimientos([{'descripcion':'Netflix','monto':'100','moneda':'USD'}],u,HOY)
    with pytest.raises(ValueError,match='futura'):preparar_movimientos([{'descripcion':'Netflix','monto':'100','fecha':'2027-01-01'}],u,HOY)


def test_credito_cuadra_capital_y_saldo_y_cero_interes():
    r=credito_fijo(1200000,0,'0',1)
    assert r['cuota']==100000 and r['total_intereses']==0
    assert r['tabla'][-1]['saldo']==0
    r=credito_fijo(30000000000,9000000000,'12',20)
    assert sum(f['capital'] for f in r['tabla'])==r['principal']
    assert r['tabla'][-1]['saldo']==0
    assert r['total_cuotas']==r['principal']+r['total_intereses']
    rm=Decimal(r['tasa_mensual_pct'])/100
    assert abs((1+rm)**12-Decimal('1.12'))<Decimal('1e-25')
    assert credito_fijo(30000000000,9000000000,'12',10)['total_intereses']<r['total_intereses']


def test_guia_citada_y_reparto_cuadrado(perfil):
    r,u=perfil
    assert buscar_guias('regla 50/30/20')[0]['id']=='503020'
    assert buscar_guias('que es UVR')[0]['id']=='uvr'
    assert buscar_guias('xyzabc')==[]
    assert sum(repartir_503020(101).values())==101
    salida=Servicio(r,u,HOY).ejecutar(Decision(accion='guia',ingreso='3000000'),'distribuir mi sueldo de 3000000 con 50 30 20')
    assert sum(salida['reparto'].values())==300000000
    assert all(x['url'].startswith('https://') for x in salida['fichas'])
    assert r.listar_movimientos(u.id)==[]


def test_credito_pide_tipo_tasa_y_no_acepta_uvr(perfil):
    r,u=perfil;s=Servicio(r,u,HOY)
    c=Credito(valor='300000000',inicial='90000000',tasa='12',anios=20)
    with pytest.raises(ValueError,match='tasa'):s.ejecutar(Decision(accion='credito',credito=c),'')
    c.modalidad='uvr'
    with pytest.raises(ValueError,match='UVR'):s.ejecutar(Decision(accion='credito',credito=c),'')


def test_porcentaje_y_tasa_se_toman_del_texto_no_de_la_interpretacion(perfil):
    r,u=perfil;s=Servicio(r,u,HOY)
    d=Decision(accion='recorte',categoria='entretenimiento',porcentaje='0.15')
    assert s.ejecutar(d,'Reduce entretenimiento un 15%')['porcentaje']=='15'
    c=Credito(valor='300000000',inicial='90000000',tasa='0.12',tasa_tipo='ea',anios=20)
    resultado=s.ejecutar(Decision(accion='credito',credito=c),'Vivienda de 300 millones, inicial 90 millones, 12% EA a 20 años')
    assert resultado['tasa_ea']=='12'
    assert resultado['cuota']==credito_fijo(30000000000,9000000000,'12',20)['cuota']


def test_guia_no_usa_porcentajes_como_ingreso(perfil):
    r,u=perfil
    salida=Servicio(r,u,HOY).ejecutar(Decision(accion='guia',ingreso='3000000'),'Como distribuyo mi sueldo con 50 30 20?')
    assert 'reparto' not in salida


def test_tasa_no_confunde_porcentaje_de_inicial():
    from core.finanzas_asistente import tasa_literal
    assert tasa_literal('Inicial 20% y tasa de 12% EA a 20 años')==('ea','12')
    assert tasa_literal('Tasa efectiva mensual del 1%')==('mensual','1')
    with pytest.raises(ValueError):tasa_literal('12% EA o 10% EA')


@pytest.mark.parametrize('pregunta',['¿Qué es EA?','Que significa E.A.?','Explícame efectivo anual','EA','¿Qué es la tasa efectiva anual?'])
def test_definicion_ea_sin_motor_y_con_fuente(pregunta,perfil):
    from core.agente import interpretar
    r,u=perfil
    d=interpretar(pregunta,u,HOY)
    assert d.accion=='guia'
    salida=Servicio(r,u,HOY).ejecutar(d,pregunta)
    assert salida['fichas'][0]['id']=='tasas'
    assert 'EA significa tasa efectiva anual' in salida['fichas'][0]['explicacion']
    assert salida['fichas'][0]['url'].startswith('https://www.superfinanciera.gov.co/')
    assert r.listar_movimientos(u.id)==[]


def test_ea_no_confunde_simulacion_con_definicion():
    from core.asistente import pregunta_definicion_ea
    assert not pregunta_definicion_ea('Simula vivienda de 300 millones, inicial 90 millones, tasa 12% EA a 20 años')

@pytest.mark.parametrize('descripcion',["McDonald’s","McDonald's","McDonalds","mc donalds","mconalds"])
def test_mcdonalds_sugiere_restaurantes_sin_guardar(perfil,descripcion):
    r,u=perfil
    b=preparar_movimientos([{'descripcion':descripcion,'monto':'25.000','categoria':'entretenimiento'}],u,HOY)
    assert b.filas[0]['categoria']=='restaurantes'
    assert b.filas[0]['monto']==2500000
    assert r.listar_movimientos(u.id)==[]
    confirmar(r,u,b,b.filas,HOY)
    assert len(r.listar_movimientos(u.id))==1

@pytest.mark.parametrize('operador',['Claro','Tigo','Somos','WOM'])
@pytest.mark.parametrize('producto,categoria',[('servicio','vivienda'),('telefono','compras')])
def test_telecom_requiere_aclaracion_y_confirmacion(perfil,operador,producto,categoria):
    from core.asistente import gasto_telecomunicaciones,resolver_telecomunicaciones
    r,u=perfil
    entrada=gasto_telecomunicaciones('gasté 40k en '+operador)
    assert 'categoria' not in entrada
    assert importe(entrada['monto'],'COP')==4000000
    b=preparar_movimientos([resolver_telecomunicaciones(entrada,producto)],u,HOY)
    assert b.filas[0]['categoria']==categoria
    assert r.listar_movimientos(u.id)==[]

@pytest.mark.parametrize('texto',['¿Cuánto gasté en Claro?','gasté 40k en Claro ayer','gasté 40k en Claro y 10k en Netflix','claro que sí','gasté 40k en otra tienda'])
def test_telecom_no_adivina_otros_mensajes(texto):
    from core.asistente import gasto_telecomunicaciones
    assert gasto_telecomunicaciones(texto) is None
