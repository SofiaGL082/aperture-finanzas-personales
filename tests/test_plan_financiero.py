from datetime import date
import pytest
from core.repositorio import Repositorio
from core.asistente import preparar_movimientos,confirmar,resolver_periodos,resumen_rango,pagos_pendientes
from core.presupuestos import estados

HOY=date(2026,12,13)


def test_limite_persistente_aislado_y_alertas_por_gasto(tmp_path):
    p=tmp_path/'plan.db';r=Repositorio(p);u=r.crear_usuario('A','COP');otro=r.crear_usuario('B','COP')
    r.guardar_presupuesto(u.id,'entretenimiento','2026-12',10000,80)
    b=preparar_movimientos([{'descripcion':'Netflix','monto':'80'}],u,HOY);confirmar(r,u,b,b.filas,HOY)
    assert estados(r,u,HOY)[0]['estado']=='cerca'
    assert estados(r,otro,HOY)==[]
    r.cerrar();r=Repositorio(p)
    assert r.listar_presupuestos(u.id,'2026-12')[0]['limite']==10000
    b=preparar_movimientos([{'descripcion':'Netflix','monto':'30'}],u,HOY);confirmar(r,u,b,b.filas,HOY)
    assert estados(r,u,HOY)[0]['estado']=='superado'
    r.cerrar()


def test_presupuesto_valida_categoria_periodo_y_limite():
    r=Repositorio();u=r.crear_usuario('A','COP')
    with pytest.raises(ValueError):r.guardar_presupuesto(u.id,'salario','2026-12',100)
    with pytest.raises(ValueError):r.guardar_presupuesto(u.id,'entretenimiento','2026-99',100)
    with pytest.raises(ValueError):r.guardar_presupuesto(u.id,'entretenimiento','2026-12',0)


def test_obligacion_no_es_gasto_y_no_duplica_pago():
    r=Repositorio();u=r.crear_usuario('A','COP');otro=r.crear_usuario('B','COP')
    id=r.crear_obligacion(u.id,'Arriendo',90000000,'vivienda',date(2026,12,10),'mensual')
    assert pagos_pendientes(r,u,HOY)['filas'][0]['estado']=='vencido'
    assert pagos_pendientes(r,otro,HOY)['filas']==[]
    assert r.listar_movimientos(u.id)==[]
    with pytest.raises(ValueError):r.marcar_obligacion_pagada(otro.id,id,HOY,'2026-12-10')
    r.marcar_obligacion_pagada(u.id,id,HOY,'2026-12-10')
    assert r.listar_obligaciones(u.id)[0]['vencimiento']=='2027-01-10'
    with pytest.raises(ValueError):r.marcar_obligacion_pagada(u.id,id,HOY,'2026-12-10')
    assert r.listar_movimientos(u.id)==[]


def test_recurrencia_preserva_dia_y_anual():
    r=Repositorio();u=r.crear_usuario('A','COP')
    id=r.crear_obligacion(u.id,'Fin de mes',100,'vivienda',date(2026,1,31),'mensual')
    r.marcar_obligacion_pagada(u.id,id,HOY,'2026-01-31')
    assert r.listar_obligaciones(u.id)[0]['vencimiento']=='2026-02-28'
    r.marcar_obligacion_pagada(u.id,id,HOY,'2026-02-28')
    assert r.listar_obligaciones(u.id)[0]['vencimiento']=='2026-03-31'
    id2=r.crear_obligacion(u.id,'SOAT',100,'transporte',date(2026,12,15),'anual')
    r.marcar_obligacion_pagada(u.id,id2,HOY,'2026-12-15')
    assert next(f for f in r.listar_obligaciones(u.id) if f['id']==id2)['vencimiento']=='2027-12-15'


def test_consulta_meses_y_comparacion_no_inventa_registros():
    assert resolver_periodos('los ultimos tres meses',HOY)==('2026-09','2026-11')
    assert resolver_periodos('en febrero',HOY)==('2026-02','2026-02')
    assert resolver_periodos('mes pasado',HOY)==('2026-11','2026-11')
    r=Repositorio();u=r.crear_usuario('A','COP')
    for fecha,monto in [('2026-01-10','120'),('2026-02-10','100')]:
        b=preparar_movimientos([{'descripcion':'Netflix','monto':monto,'fecha':fecha}],u,HOY);confirmar(r,u,b,b.filas,HOY)
    s=resumen_rango(r,u,HOY,'2026-02','2026-02')
    assert s['comparacion']['diferencia']==-2000 and s['comparacion']['comparable']
    s=resumen_rango(r,u,HOY,'2026-11','2026-11')
    assert not s['comparacion']['comparable']
