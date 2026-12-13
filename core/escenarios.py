"""Escenarios hipotéticos exactos: no predicen, recuperan ni asignan dinero."""
from decimal import Decimal,ROUND_HALF_UP
import re
from core.finanzas_asistente import importe
from core.metas import meses_entre,meses_para_reunir,sumar_meses
from core import asistente as fin,categorias

def es_consulta_escenario(texto):
    s=fin.normalizar(texto)
    return (any(x in s for x in ('reduc','recort')) and any(x in s for x in ('meta','portatil','ahorr'))) or ('ahorro mensual' in s and any(x in s for x in ('meta','portatil','alcanza')))

def escenarios_meta(repo,usuario,hoy,pregunta):
    desde,hasta=fin.resolver_periodos(pregunta,hoy,None)
    resumen=fin.resumen_rango(repo,usuario,hoy,desde,hasta)
    obligaciones=fin.pagos_pendientes(repo,usuario,hoy)['filas']
    protegidas={x['categoria_id'] for x in obligaciones}
    metas=repo.listar_metas(usuario.id)
    coincidencias=[m for m in metas if fin.normalizar(m.nombre) in fin.normalizar(pregunta) or ('portatil' in fin.normalizar(m.nombre) and 'portatil' in fin.normalizar(pregunta))]
    meta=coincidencias[0] if len(coincidencias)==1 else metas[0] if len(metas)==1 else None
    # Un plazo del chat es un supuesto temporal: no cambia la meta almacenada.
    plazo=re.search(r'plazo simulado (\d{4}-\d{2}-\d{2})',pregunta)
    if meta and plazo:
        from dataclasses import replace
        from datetime import date
        limite=date.fromisoformat(plazo.group(1))
        if limite<=hoy:raise ValueError('El plazo de la simulación debe ser posterior a hoy.')
        meta=replace(meta,fecha_limite=limite)
    preguntas=[]
    if meta is None:preguntas.append('¿Qué meta quieres analizar? Crea una meta o indica cuál de las registradas.')
    if not resumen['ingresos']:preguntas.append('¿Cuáles son tus ingresos netos esperados y qué otros gastos obligatorios debes cubrir? No hay ingresos registrados en este periodo; eso no demuestra que tus ingresos sean cero.')
    preguntas.append('¿Cuánto dinero tienes disponible hoy, sin incluir el ahorro ya reservado para la meta, y qué parte del arriendo y demás obligaciones sigue sin pagar?')
    if meta and not meta.fecha_limite:preguntas.append('¿Para qué fecha quieres alcanzar esta meta?')
    preguntas.append('¿Los registros del periodo están completos y cuáles de estos gastos se repetirán? Confirma el importe futuro que realmente podrías reducir.')
    plan=None
    declaracion=re.search(r'ahorro mensual(?:\s+(?:ficticio|disponible|neto))*(?:\s+de|\s*:)?\s+([0-9][0-9.,]*)(?:\s+(INR|COP|USD|EUR|GBP))?\b',pregunta,re.I)
    if declaracion:
        if declaracion.group(2) and declaracion.group(2).upper()!=usuario.moneda:
            raise ValueError('El ahorro mensual debe estar expresado en la moneda de la meta. No se convierte automáticamente.')
        texto=declaracion.group(1).rstrip('.,')
        ahorro=0 if re.fullmatch(r'0+(?:[.,]0+)?',texto) else importe(texto,usuario.moneda)
        if meta and meta.fecha_limite:
            n=meses_entre(hoy,meta.fecha_limite)
            meses=meses_para_reunir(meta.faltante,ahorro)
            plan={'ahorro_mensual':ahorro,'faltante':meta.faltante,'fecha_limite':meta.fecha_limite.isoformat(),
                'meses_hasta_plazo':n,'meses_necesarios':meses,
                'fecha_estimada':sumar_meses(hoy,meses).isoformat() if meses is not None else None,
                'total_aportes_al_plazo':ahorro*n,'faltante_al_plazo':max(0,meta.faltante-ahorro*n),
                'ahorro_mensual_necesario':(meta.faltante+n-1)//n if n else None,
                'alcanza':meta.faltante==0 or (n>0 and ahorro*n>=meta.faltante),
                'nota':'Simulación con el ahorro mensual que escribiste, no una predicción. Los aportes se cuentan desde el próximo mes hasta el mes del plazo, sin intereses. Se supone que ese dinero queda después de pagar tus gastos y obligaciones. No se suman los recortes al ahorro declarado para evitar contarlo dos veces. No se guarda ningún aporte.'}
            preguntas=[p for p in preguntas if '¿Para qué fecha' not in p]
        elif meta:
            meses=meses_para_reunir(meta.faltante,ahorro)
            plan={'ahorro_mensual':ahorro,'faltante':meta.faltante,'fecha_limite':None,
                  'meses_necesarios':meses,'alcanza':None,
                  'nota':'Simulación con el ahorro mensual que escribiste, sin intereses. Se supone que queda después de pagar gastos y obligaciones. Falta un plazo para comprobar si llegas a tiempo. No se guarda ningún aporte ni se suman los recortes a este ahorro.'}
    filas=[]
    for cat,monto in sorted(resumen['por_categoria'].items(),key=lambda x:-x[1]):
        if not cat or not categorias.por_id(cat).recortable or cat in protegidas or monto<=0:continue
        for pct in (10,20,30):
            liberado=int((Decimal(monto)*pct/100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            filas.append({'categoria':cat,'base_registrada':monto,'porcentaje':pct,'reduccion_hipotetica':liberado,
                'faltante_si_aportaras_esa_reduccion':max(0,meta.faltante-liberado) if meta else None,
                'aporte_al_faltante_pct':str(Decimal(min(liberado,meta.faltante))*100/meta.faltante) if meta and meta.faltante else None})
    return {'tipo':'escenarios_meta','moneda':usuario.moneda,'periodo':resumen['periodo'],'parcial':resumen['parcial'],
        'meta':{'nombre':meta.nombre,'faltante':meta.faltante,'fecha_limite':meta.fecha_limite.isoformat() if meta.fecha_limite else None} if meta else None,
        'obligaciones':[{k:f[k] for k in ('nombre','monto','vencimiento','categoria_id')} for f in obligaciones],
        'escenarios':filas,'preguntas':preguntas,'plan_declarado':plan,
        'nota':'Prioriza revisar categorías opcionales; vivienda, alimentación, transporte, salud, educación y deudas se protegen. También se excluyen categorías con pagos pendientes. Los porcentajes 10, 20 y 30 % son ejemplos, no recomendaciones de un importe viable. Cada fila es una alternativa independiente para una sola repetición futura de esa cesta: no se suman filas. Un gasto pasado no se recupera. No se deduce el arriendo del saldo ni se promete una fecha de cumplimiento. No se guarda ni se ejecuta ningún cambio.'}
