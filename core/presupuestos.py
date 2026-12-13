"""Seguimiento de límites definidos por el usuario; no es predicción."""
from decimal import Decimal
from core.dominio import TipoMovimiento
from core.asistente import periodo_limites
from core import categorias


def estados(repo,usuario,hoy,periodo=None):
    p,desde,hasta,parcial=periodo_limites(periodo,hoy)
    movimientos=repo.listar_movimientos(usuario.id,desde,hasta)
    gastos={}
    for m in movimientos:
        if m.tipo==TipoMovimiento.GASTO:gastos[m.categoria_id]=gastos.get(m.categoria_id,0)+m.monto
    filas=[]
    for b in repo.listar_presupuestos(usuario.id,p):
        gasto=gastos.get(b['categoria_id'],0);limite=b['limite']
        nivel='superado' if gasto>limite else 'alcanzado' if gasto==limite else 'cerca' if gasto*100>=limite*b['umbral'] else 'dentro'
        filas.append({**b,'nombre':categorias.nombre(b['categoria_id']),'gasto':gasto,'restante':limite-gasto,
                      'porcentaje':str(Decimal(gasto)*100/limite),'estado':nivel,'moneda':usuario.moneda,'parcial':parcial})
    return filas
