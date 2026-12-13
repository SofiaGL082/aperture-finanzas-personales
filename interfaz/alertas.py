"""Un aviso agregado, sin multiplicar tarjetas ni usar el LLM."""
import streamlit as st
from core.presupuestos import estados
from core.formato import dinero


def mostrar(repo,usuario,hoy):
    alertas=[e for e in estados(repo,usuario,hoy) if e['estado']!='dentro']

    textos=[]
    for e in alertas:
        pct=float(e['porcentaje'])
        if e['estado']=='superado':textos.append(f"{e['nombre']}: superaste tu límite por {dinero(-e['restante'],usuario.moneda)}")
        elif e['estado']=='alcanzado':textos.append(f"{e['nombre']}: alcanzaste el límite mensual")
        else:textos.append(f"{e['nombre']}: {pct:.0f}% usado; quedan {dinero(e['restante'],usuario.moneda)}")
    from core.asistente import pagos_pendientes
    pagos=[p for p in pagos_pendientes(repo,usuario,hoy)['filas'] if p['estado'] in ('vencido','vence hoy','próximo')]
    textos.extend(f"{p['nombre']}: {p['estado']} ({p['vencimiento']})" for p in pagos)
    if not textos:return
    aviso=' · '.join(textos).replace('$',r'\$')
    if any(e['estado']=='superado' for e in alertas):st.error(aviso)
    else:st.warning(aviso)
