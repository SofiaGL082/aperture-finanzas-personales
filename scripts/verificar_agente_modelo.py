"""Prueba real optativa con Ollama: datos sintéticos, SQLite en memoria, sin datos personales."""
from datetime import date,datetime,timezone
from pathlib import Path
from time import perf_counter
import argparse,json
from core.repositorio import Repositorio
from core.dominio import Meta
from core.asistente import preparar_movimientos,confirmar
from core.agente_consultas import ejecutar_agente,herramientas_lectura


def crear_caso(moneda):
    r=Repositorio(':memory:');u=r.crear_usuario('Caso sintético de seis meses',moneda,es_demo=True)
    escala=100 if moneda=='COP' else 1
    for mes in range(6,12):
        items=[{'descripcion':'Salario ficticio','tipo':'ingreso','monto':str(18000*escala)},
               {'descripcion':'Arriendo ficticio','monto':str(6000*escala)},
               {'descripcion':'Mercado ficticio','monto':str(3000*escala)},
               {'descripcion':'Netflix','monto':str(500*escala)},
               {'descripcion':'Restaurante ficticio','monto':str((1000+mes*100)*escala)}]
        b=preparar_movimientos(items,u,date(2026,mes,5));confirmar(r,u,b,b.filas,date(2026,12,13))
    r.guardar_meta(Meta(None,u.id,'Portátil',2000000*escala,100000*escala))
    r.crear_obligacion(u.id,'Arriendo ficticio',600000*escala,'vivienda',date(2026,12,13),'mensual')
    return r,u


def ejecutar(destino):
    hoy=date(2026,12,13)
    triple='Revisa mis gastos de noviembre de 2026, mis pagos pendientes y mis metas. Solo consulta, no guardes cambios.'
    tres={'consultar_gastos','consultar_pagos_pendientes','consultar_metas'}
    casos=[('COP',triple,tres)]*3+[
       ('COP','¿Cuánto gasté en los últimos tres meses?',{'consultar_gastos'}),
       ('COP','¿Qué me falta pagar?',{'consultar_pagos_pendientes'}),
       ('COP','¿Cuáles son mis metas?',{'consultar_metas'}),
       ('INR','Qué gastos reducir para mi portátil en noviembre de 2026, ahorro mensual ficticio de 3500 INR',{'simular_escenarios_meta'}),
       ('COP','Ayúdame a entender mi situación económica de noviembre: lo que entró y salió, los compromisos sin saldar y el progreso de mi portátil',tres)]
    resultados=[]
    for i,(moneda,pregunta,esperadas) in enumerate(casos,1):
        r,u=crear_caso(moneda);antes=r._con.total_changes;inicio=perf_counter()
        salida=ejecutar_agente(r,u,hoy,pregunta,forzar_modelo=True)
        segundos=round(perf_counter()-inicio,3)
        reales={e['herramienta'] for e in salida['resultados']}
        tools=herramientas_lectura(r,u,hoy,pregunta)
        cifras=all(e['resultado']==tools[e['herramienta']].invoke({}) for e in salida['resultados'])
        emitidas={h for ev in salida.get('eventos_modelo',[]) for h in ev.get('herramientas_solicitadas',[])}
        elegidas_por_ia=reales<=emitidas and bool(reales)
        sin_cambios=r._con.total_changes==antes
        ok=esperadas<=reales and cifras and sin_cambios and elegidas_por_ia and not salida['errores']
        fila={'caso':i,'moneda':moneda,'pregunta':pregunta,'segundos':segundos,'correcto':ok,
              'herramientas_esperadas':sorted(esperadas),'herramientas_reales':sorted(reales),
              'cifras_coinciden_con_python':cifras,'elegidas_por_modelo':elegidas_por_ia,
              'sin_escrituras_durante_consulta':sin_cambios,'errores':salida['errores'],
              'eventos_modelo':salida.get('eventos_modelo',[])}
        resultados.append(fila);print(json.dumps(fila,ensure_ascii=False),flush=True);r.cerrar()
    reporte={'fecha_utc':datetime.now(timezone.utc).isoformat(),'tipo':'prueba real de integración, no benchmark poblacional',
             'datos':'Seis meses sintéticos en SQLite en memoria; no se abrió ninguna base personal ni dataset de investigación.',
             'casos':resultados,'aprobados':sum(x['correcto'] for x in resultados),'total':len(resultados)}
    destino.parent.mkdir(parents=True,exist_ok=True);destino.write_text(json.dumps(reporte,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return reporte

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--salida',type=Path,default=Path('reports/verificacion_agente_modelo.json'))
    a=p.parse_args();r=ejecutar(a.salida)
    print(f"Resultado: {r['aprobados']}/{r['total']}",flush=True)
    raise SystemExit(0 if r['aprobados']==r['total'] else 1)
