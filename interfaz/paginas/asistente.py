"""Interfaz del asistente local: interpretar -> revisar -> confirmar."""
from datetime import date
from decimal import Decimal
import json,re
from core.agente_consultas import consultas_directas
import pandas as pd
import streamlit as st
from core import asistente as fin,categorias,formato
from core.conversacion import entrada_simple,respuesta_telecom,completar_consulta
from core.dominio import TipoMovimiento
from core.finanzas_asistente import importe,credito_fijo
from core.monedas import exponente
from core.agente import interpretar,estado_motor,Servicio,Decision,Credito
from interfaz import estado,ui
from core.presupuestos import estados as estados_presupuestos
from interfaz.alertas import mostrar as mostrar_alertas

usuario=estado.requerir_usuario();repo=estado.repo();hoy=estado.hoy()
ui.encabezado('Tu asistente','Registra, entiende y organiza tu dinero.')
if st.session_state.get('ai_perfil')!=usuario.id:
    for k in list(st.session_state):
        if k.startswith('ai_'):del st.session_state[k]
    st.session_state['ai_perfil']=usuario.id
st.session_state.setdefault('ai_mensajes',[])
st.session_state.setdefault('ai_borrador',None)


def dinero(x):return formato.dinero(x,usuario.moneda)


def fuentes(fichas):
    for f in fichas:
        st.markdown(f"**{f['titulo']}**")
        st.write(f['explicacion'])
        st.caption(f['limites'])
        st.markdown(f"Fuente: [{f['entidad']}]({f['url']}) · revisada {f['consultado']}")


def mostrar(r,clave="manual"):
    tipo=r['tipo']
    if tipo=='agente_consultas':
        if not r['resultados']:st.info('No se obtuvieron datos. Pide consultar gastos, pagos pendientes o metas.')
        etiquetas={'consultar_gastos':'Tus movimientos','consultar_pagos_pendientes':'Tus pagos pendientes','consultar_metas':'Tus metas','simular_escenarios_meta':'Opciones para tu meta'}
        for i,entrada in enumerate(r['resultados']):
            st.subheader(etiquetas[entrada['herramienta']])
            mostrar(entrada['resultado'],f'{clave}_herramienta_{i}')
        for error in r['errores']:st.warning(error)
        if r['limite_alcanzado']:st.caption('Se alcanzó el límite de pasos; se muestran las consultas realizadas.')
        st.caption('Solo se consultaron tus datos. No se guardaron cambios ni se repartió dinero entre metas.')
        with st.expander('Cómo se obtuvo esta respuesta'):
            for evento in r.get('eventos_modelo',[]):
                st.caption('Modelo · paso '+str(evento['paso'])+' · '+str(evento['segundos'])+' s · '+evento['estado'])
                if evento.get('tipo_error'):st.caption('Tipo de error: '+evento['tipo_error'])
            for paso in r['traza']:
                st.text(f"{etiquetas.get(paso['herramienta'], 'Consulta')} · {'Consultado' if paso['ok'] else 'No disponible'}")
                st.code(paso['herramienta'],language=None)
                if paso.get('origen'):st.caption(paso['origen'])
    elif tipo=='escenarios_meta':
        st.caption('Gastos registrados de: '+r['periodo']+' · '+r['moneda'])
        if r['meta']:
            st.text(r['meta']['nombre']+' · faltante: '+dinero(r['meta']['faltante']))
        plan=r.get('plan_declarado')
        if plan and not plan['fecha_limite']:
            st.write('Con el ahorro mensual que indicaste:')
            st.text('Ahorro al mes: '+dinero(plan['ahorro_mensual']))
            if plan['meses_necesarios'] is not None:
                st.text('Tiempo necesario para reunir el faltante: '+str(plan['meses_necesarios'])+' meses.')
            else:
                st.info('Con un ahorro mensual de cero no se puede reunir el faltante.')
            st.caption(plan['nota'])
        if plan and plan['fecha_limite']:
            st.write('Con el ahorro mensual que indicaste:')
            st.text('Ahorro al mes: '+dinero(plan['ahorro_mensual'])+' · plazo: '+date.fromisoformat(plan['fecha_limite']).strftime('%d/%m/%Y'))
            st.text('Aportes disponibles hasta el plazo: '+str(plan['meses_hasta_plazo'])+' meses. Empezarían el próximo mes.')
            if plan['meses_necesarios'] is not None:
                st.text('Tiempo necesario para reunir el faltante: '+str(plan['meses_necesarios'])+' meses.')
            if plan['alcanza']:
                st.success('Con estos supuestos, el ahorro alcanzaría para la meta dentro del plazo.')
            else:
                st.info('Con estos supuestos, al llegar al plazo todavía faltarían '+dinero(plan['faltante_al_plazo'])+'.')
            if plan['ahorro_mensual_necesario'] is not None:
                st.text('Para alcanzar el plazo necesitarías aportar al menos '+dinero(plan['ahorro_mensual_necesario'])+' al mes.')
            st.caption(plan['nota'])
        if r['obligaciones']:
            st.write('Pagos pendientes que no se proponen reducir:')
            for pago in r['obligaciones']:st.text(pago['nombre']+' · '+dinero(pago['monto'])+' · '+pago['vencimiento'])
        if r['escenarios']:
            st.write('Puedes revisar estas categorías opcionales. Son alternativas hipotéticas para gastos futuros, no dinero que ya tengas:')
            st.dataframe(pd.DataFrame([{'Categoría':categorias.nombre(f['categoria']),'Base registrada':dinero(f['base_registrada']),'Porcentaje de reducción':str(f['porcentaje'])+' %','Ahorro si reduces ese gasto':dinero(f['reduccion_hipotetica']),'Te faltaría para la meta':dinero(f['faltante_si_aportaras_esa_reduccion']) if f['faltante_si_aportaras_esa_reduccion'] is not None else 'Elige una meta'} for f in r['escenarios']]),hide_index=True,use_container_width=True)
        else:st.info('No hay categorías opcionales con gasto registrado que puedan incluirse en estos escenarios.')
        if r['parcial']:st.caption('El periodo está en curso: esta base es parcial y no se extrapola al mes completo.')
        st.write('Para comprobar si es viable, necesito saber:')
        for pregunta in r['preguntas']:st.write('• '+pregunta)
        st.caption(r['nota'])
    elif tipo=='metas_consulta':
        if not r['filas']:st.info('No tienes metas registradas. Puedes crearlas en Metas de ahorro.')
        else:
            st.dataframe(pd.DataFrame([{'Meta':f['nombre'],'Objetivo':dinero(f['objetivo']),'Ahorrado declarado':dinero(f['ahorrado']),'Faltante':dinero(f['faltante']),'Plazo':f['fecha_limite'] or 'Sin plazo'} for f in r['filas']]),hide_index=True,use_container_width=True)
        st.caption(r['nota'])
    elif tipo=='borrador':
        for fila in r.get('movimientos',[]):
            st.write(fila['descripcion']+' · '+dinero(fila['monto'])+' · '+categorias.nombre(fila['categoria']))
        st.caption(r['texto'])
    elif tipo=='resumen':
        st.write(f"Periodo: **{r['periodo']} · {r['moneda']}**")
        a,b,c=st.columns(3);a.metric('Ingresos',dinero(r['ingresos']));b.metric('Gastos',dinero(r['gastos']));c.metric('Ingresos menos gastos',dinero(r['balance']))
        if r['por_categoria']:st.dataframe(pd.DataFrame([{'Categoría':categorias.nombre(k),'Gastos':dinero(v)} for k,v in r['por_categoria'].items()]),hide_index=True,use_container_width=True)
        if r['parcial']:st.warning('Periodo en curso: sus totales son parciales.')
        if not r['movimientos']:st.info('No hay movimientos para esos filtros.')
        st.caption(r['nota'])
        if 'meses' in r and len(r['meses'])>1:
            t=pd.DataFrame(r['meses'])
            t['ingresos']=t['ingresos'].map(dinero);t['gastos']=t['gastos'].map(dinero)
            st.dataframe(t.rename(columns={'mes':'Mes','ingresos':'Ingresos','gastos':'Gastos','con_registros':'Hay registros'}),hide_index=True,use_container_width=True)
        if 'comparacion' in r:
            c=r['comparacion']
            if c['comparable']:
                sentido='menos' if c['diferencia']<0 else 'más' if c['diferencia']>0 else 'lo mismo'
                st.text(f"Gasto registrado: {sentido} que en {c['periodo']} (diferencia: {dinero(abs(c['diferencia']))}).")
                if c['variacion_pct'] is not None:st.caption('Variación del gasto: '+str(round(Decimal(c['variacion_pct']),1))+' %.')
            else:st.caption('No hay periodos suficientemente comparables para afirmar que gastaste más o menos.')
    elif tipo=='pendientes':
        if not r['filas']:st.info('Todavía no has configurado pagos. Puedes hacerlo en Mi plan.')
        else:
            t=pd.DataFrame([{'Pago':f['nombre'],'Monto':dinero(f['monto']),'Vencimiento':f['vencimiento'],'Estado':f['estado']} for f in r['filas']])
            st.dataframe(t,hide_index=True,use_container_width=True)
        st.caption(r['nota'])
    elif tipo=='recorte':
        st.write(f"**{r['categoria']} · {r['periodo']}**")
        st.metric('Dinero que liberarías en ese periodo',dinero(r['liberado']))
        st.text(f"Gasto registrado: {dinero(r['gasto_registrado'])}. Con el recorte del {r['porcentaje']}%: {dinero(r['nuevo_gasto'])}.")
        if r['parcial']:st.warning('El periodo está incompleto: este no es un gasto mensual total.')
        st.caption(r['nota'])
    elif tipo=='guia':
        if not r['fichas']:st.info('No tengo una ficha oficial revisada que responda esa pregunta. Pregunta sobre presupuesto, ahorro, tasas, crédito o UVR.')
        fuentes(r['fichas'])
        if 'reparto' in r:
            st.write('Ejemplo orientativo 50/30/20 aplicado al ingreso que indicaste:')
            st.dataframe(pd.DataFrame([{'Destino':k.replace('_',' ').capitalize(),'Monto':dinero(v)} for k,v in r['reparto'].items()]),hide_index=True,use_container_width=True)
            st.caption('No es una distribución obligatoria ni una recomendación personalizada: revisa tus gastos esenciales y obligaciones.')
        st.caption(r['nota'])
    elif tipo=='credito':
        a,b,c=st.columns(3);a.metric('Monto financiado',dinero(r['principal']));b.metric('Cuota mensual sin gastos adicionales',dinero(r['cuota']));c.metric('Intereses totales',dinero(r['total_intereses']))
        st.write(f"Plazo: {r['meses']} meses. Tasa efectiva anual: {Decimal(r['tasa_ea']):.4f}%. Tasa efectiva mensual equivalente: {Decimal(r['tasa_mensual_pct']):.4f}%.")
        st.text('Vivienda: '+dinero(r['valor_vivienda'])+' · Inicial: '+dinero(r['inicial']))
        st.warning(r['nota'])
        with st.expander('Tabla de amortización y descarga'):
            t=pd.DataFrame(r['tabla']);vista=t.copy()
            for col in ('cuota','intereses','capital','saldo'):vista[col]=vista[col].map(dinero)
            st.dataframe(vista,hide_index=True,use_container_width=True)
            st.download_button('Descargar tabla CSV',vista.to_csv(index=False).encode('utf-8-sig'),'amortizacion.csv','text/csv',key=clave+'_tabla_'+str(r['principal'])+'_'+str(r['meses']))
        with st.expander('¿Cómo se calcula?'):
            st.latex(r'i_m=(1+i_{EA})^{1/12}-1,\quad C=P\frac{i_m}{1-(1+i_m)^{-n}}')
            st.write('Cada mes se calcula el interés sobre el saldo y el resto de la cuota abona capital. La última cuota se ajusta por redondeo. No se guarda una deuda ni un gasto por hacer esta simulación.')
            fuentes(r.get('fuentes',[]))
    else:st.info(r.get('texto','Consulta no disponible.'))


mostrar_alertas(repo,usuario,hoy)
chat,simulador,guias,plan=st.tabs(['Conversar','Simular vivienda','Aprender finanzas','Mi plan'])
with chat:
    disponible,modelo=estado_motor()
    st.caption(('Asistente disponible') if disponible else 'Consultas rápidas disponibles. Las preguntas que requieren el modelo local no están disponibles en este momento.')
    with st.popover('¿Qué puedo pedir?'):
        st.markdown('- Gasté 30.000 en Netflix y 18.000 en almuerzo.\n- ¿Cuánto gasté este mes?\n- Reduce entretenimiento un 15%.\n- ¿Qué es la UVR?\n- Revisa mis últimos tres meses, mis pagos pendientes y mis metas.')
        st.checkbox('Usar IA para elegir las consultas',key='ai_usar_modelo',help='Para consultar gastos, pagos y metas con el modelo local. La traza muestra las herramientas que solicite. No permite guardar datos. Las demás solicitudes conservan su flujo normal.')
        st.caption('Puedes corregir las categorías sugeridas. No se guarda ningún movimiento sin que lo revises y confirmes.')
    if st.button('Limpiar conversación',key='ai_limpiar'):
        st.session_state['ai_mensajes']=[];st.session_state['ai_borrador']=None;st.session_state.pop('ai_telecom',None);st.session_state.pop('ai_memoria',None);st.rerun()
    for numero,mensaje in enumerate(st.session_state['ai_mensajes']):
        with st.chat_message(mensaje['rol']):
            if mensaje['rol']=='user':st.write(mensaje['texto'])
            else:mostrar(mensaje['resultado'],f'mensaje_{numero}')
    mensaje_nuevo=st.container()
    texto=st.chat_input('Escribe un movimiento o una pregunta',max_chars=2000)
    if texto:
        contexto=' | '.join(m['texto'] for m in st.session_state['ai_mensajes'][-4:] if m['rol']=='user')
        st.session_state['ai_mensajes'].append({'rol':'user','texto':texto})
        with mensaje_nuevo:
            with st.chat_message('user'):st.write(texto)
        with st.spinner('Preparando la respuesta… Puede tardar unos momentos.'):
            try:
                pendiente=st.session_state.get('ai_telecom')
                opcion=respuesta_telecom(texto) if pendiente else None
                telecom=fin.gasto_telecomunicaciones(texto)
                simple=entrada_simple(texto)
                if opcion:
                    entrada=fin.resolver_telecomunicaciones(pendiente,opcion)
                    borrador_nuevo=fin.preparar_movimientos([entrada],usuario,hoy)
                    st.session_state['ai_borrador']=borrador_nuevo
                    st.session_state.pop('ai_telecom',None)
                    resultado={'tipo':'borrador','texto':'Revisa la propuesta y confirma abajo para guardarla. Nada se ha guardado todavía.','movimientos':[dict(f) for f in borrador_nuevo.filas]}
                elif telecom:
                    st.session_state['ai_telecom']=telecom
                    st.session_state['ai_borrador']=None
                    resultado={'tipo':'aclaracion','texto':'¿Ese pago a '+telecom['descripcion']+' fue por un plan de celular/internet o por la compra de un teléfono? Puedes responder aquí o elegir abajo. No se ha guardado nada.'}
                elif pendiente and not re.search(r'\d',texto) and not consultas_directas(texto):
                    resultado={'tipo':'aclaracion','texto':'¿Fue un servicio de celular/internet o una compra de teléfono? Todavía no se ha guardado nada.'}
                elif simple:
                    nuevo=fin.preparar_movimientos([simple],usuario,hoy)
                    st.session_state['ai_borrador']=nuevo
                    st.session_state.pop('ai_telecom',None)
                    resultado={'tipo':'borrador','texto':'Revisa la propuesta y confirma abajo para guardarla. Nada se ha guardado todavía.','movimientos':[dict(f) for f in nuevo.filas]}
                else:
                    st.session_state.pop('ai_telecom',None)
                    memoria=dict(st.session_state.get('ai_memoria',{}))
                    consulta=completar_consulta(texto,memoria)
                    decision=interpretar(consulta,usuario,hoy,contexto)
                    servicio=Servicio(repo,usuario,hoy,usar_modelo=st.session_state.get('ai_usar_modelo',False))
                    resultado=servicio.ejecutar(decision,consulta)
                    st.session_state['ai_memoria']=memoria
                    if servicio.borrador is not None:st.session_state['ai_borrador']=servicio.borrador
            except ValueError as exc:resultado={'tipo':'aclaracion','texto':str(exc)}
            except Exception:resultado={'tipo':'aclaracion','texto':'No pude interpretar la solicitud. No se guardó nada. Intenta una frase más corta o utiliza el formulario Registrar.'}
        st.session_state['ai_mensajes'].append({'rol':'assistant','resultado':resultado})
        st.session_state['ai_mensajes']=st.session_state['ai_mensajes'][-20:]
        st.rerun()
    telecom=st.session_state.get('ai_telecom')
    if telecom:
        st.write('¿Qué pagaste a '+telecom['descripcion']+'?')
        a,b=st.columns(2)
        servicio_elegido=a.button('Plan de celular o internet',key='ai_telecom_servicio')
        telefono_elegido=b.button('Compra de teléfono',key='ai_telecom_telefono')
        if servicio_elegido or telefono_elegido:
            entrada=fin.resolver_telecomunicaciones(telecom,'servicio' if servicio_elegido else 'telefono')
            st.session_state['ai_borrador']=fin.preparar_movimientos([entrada],usuario,hoy)
            st.session_state.pop('ai_telecom',None)
            st.session_state['ai_mensajes'].append({'rol':'assistant','resultado':{'tipo':'borrador','texto':'Revisa la propuesta y confirma abajo para guardarla. Nada se ha guardado todavía.','movimientos':[dict(f) for f in st.session_state['ai_borrador'].filas]}})
            st.rerun()
    borrador=st.session_state.get('ai_borrador')
    if borrador is not None:
        with st.container(border=False):
            st.subheader('Confirma tus movimientos')
            st.caption('Moneda: '+borrador.moneda+'. Si no indicaste fecha, se propuso hoy. Puedes cambiar categorías y montos.')
            with st.form('revision_'+borrador.token):
                filas=[]
                for i,f in enumerate(borrador.filas):
                    st.markdown(f"**Movimiento {i+1} · {f['tipo']}**")
                    a,b=st.columns(2)
                    desc=a.text_input('Descripción',value=f['descripcion'],key=f'ai_desc_{borrador.token}_{i}')
                    monto=b.text_input('Monto ('+usuario.moneda+')',value=str(Decimal(f['monto'])/(10**exponente(usuario.moneda))),key=f'ai_monto_{borrador.token}_{i}')
                    cats=categorias.de_tipo(TipoMovimiento(f['tipo']))
                    ids=[c.id for c in cats]
                    c,d,e=st.columns(3)
                    cat=c.selectbox('Categoría',ids,index=ids.index(f['categoria']),format_func=categorias.nombre,key=f'ai_cat_{borrador.token}_{i}')
                    fecha=d.date_input('Fecha',value=date.fromisoformat(f['fecha']),max_value=hoy,key=f'ai_fecha_{borrador.token}_{i}')
                    naturaleza=e.selectbox('Frecuencia',['fijo','variable'],index=0 if f['naturaleza']=='fijo' else 1,key=f'ai_nat_{borrador.token}_{i}')
                    st.caption('Categoría sugerida automáticamente. Puedes cambiarla.')
                    filas.append({**f,'descripcion':desc,'monto_texto':monto,'categoria':cat,'fecha':fecha.isoformat(),'naturaleza':naturaleza})
                confirmar=st.checkbox('Revisé los datos y quiero guardar estos movimientos')
                guardar=st.form_submit_button('Confirmar y guardar',type='primary')
                cancelar=st.form_submit_button('Descartar')
            if cancelar:st.session_state['ai_borrador']=None;st.rerun()
            if guardar:
                if not confirmar:st.warning('Marca la confirmación después de revisar los datos.')
                else:
                    try:
                        for f in filas:
                            if not f['descripcion'].strip():raise ValueError('La descripción no puede estar vacía.')
                            f['monto']=importe(f['monto_texto'],usuario.moneda)
                        total=fin.confirmar(repo,usuario,borrador,filas,hoy)
                        st.session_state['ai_borrador']=None
                        st.session_state['ai_mensajes'].append({'rol':'assistant','resultado':{'tipo':'aclaracion','texto':f'{total} movimientos guardados en tu historial.'}})
                        st.rerun()
                    except ValueError as exc:st.error(str(exc))

with simulador:
    st.subheader('Crédito de vivienda de cuota fija')
    st.write('Escribe el valor de la vivienda, la cuota inicial, la tasa que te ofrecieron y el plazo.')
    with st.form('ai_form_credito'):
        a,b=st.columns(2)
        valor=a.text_input('Valor de la vivienda ('+usuario.moneda+')',value='300000000')
        inicial=b.text_input('Cuota inicial ('+usuario.moneda+')',value='90000000')
        c,d=st.columns(2)
        tasa=c.text_input('Tasa efectiva anual (%)',value='12')
        anios=d.number_input('Plazo (años)',min_value=1,max_value=40,value=20,step=1)
        st.caption('Valores iniciales ilustrativos; no son tasas actuales ni una oferta de financiación.')
        calcular=st.form_submit_button('Simular crédito',type='primary')
    if calcular:
        try:
            decision=Decision(accion='credito',credito=Credito(valor=valor,inicial=inicial,tasa=tasa,tasa_tipo='ea',anios=int(anios)))
            resultado=Servicio(repo,usuario,hoy).ejecutar(decision,f'simular credito vivienda con tasa {tasa}% EA')
            st.session_state['ai_credito_resultado']=resultado
        except (ValueError,ArithmeticError) as exc:st.error(str(exc))
    if 'ai_credito_resultado' in st.session_state:mostrar(st.session_state['ai_credito_resultado'])
with guias:
    st.subheader('Educación financiera con fuentes oficiales')
    pregunta=st.text_input('Busca un tema',value='presupuesto ahorro',key='ai_buscar_guia')
    fuentes(fin.buscar_guias(pregunta))
    with st.expander('Sobre estas fuentes'):
        st.caption('Fichas oficiales resumidas y revisadas. No se navega automáticamente ni se prometen condiciones de crédito o rendimientos.')

with plan:
    periodo=st.text_input('Mes del límite de gastos (año-mes, ej.: 2026-12)',value=hoy.strftime('%Y-%m'),key='ai_plan_mes')
    with st.expander('Definir o cambiar un límite mensual'):
        with st.form('ai_presupuesto'):
            c1,c2,c3=st.columns([2,2,1])
            opciones=[c.id for c in categorias.de_tipo(TipoMovimiento.GASTO)]
            cat=c1.selectbox('Categoría de gasto',opciones,format_func=categorias.nombre,key='ai_lim_cat')
            limite=c2.text_input('Máximo que quieres gastar ('+usuario.moneda+')',placeholder='Ej.: 150000',key='ai_lim_monto')
            umbral=c3.select_slider('Porcentaje para activar la alerta (%)',options=list(range(1,101)),value=80,format_func=lambda valor: f'{valor} %',help='Ejemplo: 80 % avisa cuando hayas usado el 80 % del límite mensual.',key='ai_lim_umbral')
            aceptar=st.form_submit_button('Guardar límite',type='primary')
        if aceptar:
            try:
                repo.guardar_presupuesto(usuario.id,cat,periodo,importe(limite,usuario.moneda),int(umbral))
                st.success('Límite guardado. Se conserva al cerrar la app.')
            except ValueError as exc:st.error(str(exc))
    try:
        limites=estados_presupuestos(repo,usuario,hoy,periodo)
        if limites:
            st.dataframe(pd.DataFrame([{'Categoría':x['nombre'],'Límite':dinero(x['limite']),'Gastado':dinero(x['gasto']),'Queda del límite':dinero(x['restante']),'Porcentaje usado':f"{float(x['porcentaje']):.0f}%"} for x in limites]),hide_index=True,use_container_width=True)
        else:st.caption('Aún no has definido límites para este mes. Tú eliges cuánto gastar y cuándo recibir el aviso.')
    except ValueError as exc:st.caption(str(exc))
    st.subheader('Pagos que no quieres olvidar')
    with st.expander('Añadir arriendo, SOAT u otro pago'):
        with st.form('ai_obligacion'):
            a,b=st.columns(2)
            nombre=a.text_input('Nombre del pago',placeholder='Ej.: Arriendo o SOAT',key='ai_ob_nombre')
            monto=b.text_input('Monto ('+usuario.moneda+')',key='ai_ob_monto')
            c,d,e=st.columns(3)
            vencimiento=c.date_input('Próximo vencimiento',value=hoy,key='ai_ob_fecha')
            frecuencia=d.selectbox('Se repite',['mensual','anual','unica'],format_func=lambda x:{'mensual':'Cada mes','anual':'Cada año','unica':'Una sola vez'}[x],key='ai_ob_freq')
            cat=e.selectbox('Categoría',opciones,format_func=categorias.nombre,key='ai_ob_cat')
            agregar=st.form_submit_button('Guardar recordatorio',type='primary')
        if agregar:
            try:
                repo.crear_obligacion(usuario.id,nombre,importe(monto,usuario.moneda),cat,vencimiento,frecuencia)
                st.success('Pago programado. Todavía no se ha registrado como gasto.')
            except (ValueError,KeyError) as exc:st.error(str(exc))
    pendientes=fin.pagos_pendientes(repo,usuario,hoy)
    for f in pendientes['filas']:
        a,b=st.columns([4,1])
        a.text(f"{f['nombre']} · {dinero(f['monto'])} · {f['vencimiento']} · {f['estado']}")
        if b.button('Ya lo pagué',key='ai_pago_'+str(f['id'])):
            try:
                repo.marcar_obligacion_pagada(usuario.id,f['id'],hoy,f['vencimiento'])
                st.rerun()
            except ValueError as exc:st.error(str(exc))
    st.caption('«Ya lo pagué» solo actualiza el recordatorio. Si no registraste ese gasto, añádelo en Registrar. Los avisos aparecen dentro de la app; no se envían por correo ni al celular.')
