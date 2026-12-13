"""Sesión autenticada y ejemplo aislado; ninguna página elige un usuario global."""
from __future__ import annotations
import os
from datetime import date
import streamlit as st
from core.config import ruta_base_datos
from core.repositorio import Repositorio
from core.autenticacion import Autenticacion,RepositorioPersonal
from core.monedas import MONEDAS_INICIALES
from core.dominio import Meta

@st.cache_resource
def _base():
    return Repositorio(ruta_base_datos()) # esquema v5: identidad y sesiones

def hoy():
    valor=os.environ.get('FINTWIN_HOY')
    return date.fromisoformat(valor) if valor else date.today()

def usuario_actual():
    if st.session_state.get('_modo_demo'):
        r=st.session_state.get('_demo_repo')
        return r.obtener_usuario(st.session_state['_demo_uid']) if r else None
    return Autenticacion(_base()).usuario(st.session_state.get('_sesion_token'))

def repo():
    if usuario_actual() is None:raise PermissionError('Inicia sesión para acceder a tus datos.')
    base=st.session_state['_demo_repo'] if st.session_state.get('_modo_demo') else _base()
    return RepositorioPersonal(base,usuario_actual)

def _limpiar():
    demo=st.session_state.get('_demo_repo')
    if demo:demo.cerrar()
    for clave in list(st.session_state):del st.session_state[clave]

def _salir():
    Autenticacion(_base()).salir(st.session_state.get('_sesion_token'))
    _limpiar()

def _ejemplo(tipo="cop"):
    _salir()
    from core.asistente import preparar_movimientos,confirmar
    r=Repositorio(':memory:')
    if tipo=='sara':
        import json
        from pathlib import Path
        from core.dominio import Movimiento,TipoMovimiento,Naturaleza
        datos=json.loads((Path(__file__).resolve().parents[1]/'data/ejemplos/sara.json').read_text(encoding='utf-8'))
        u=r.crear_usuario(datos['nombre'],datos['moneda'],es_demo=True)
        for fila in datos['movimientos']:
            r.agregar_movimiento(Movimiento(None,u.id,date.fromisoformat(fila['fecha']),fila['descripcion'],
                fila['monto'],TipoMovimiento(fila['tipo']),fila['categoria_id'],Naturaleza(fila['naturaleza'])))
        for fila in datos['metas']:
            r.guardar_meta(Meta(None,u.id,fila['nombre'],fila['monto_objetivo'],fila['ahorrado'],
                date.fromisoformat(fila['fecha_limite']) if fila['fecha_limite'] else None))
        st.session_state['_modo_demo']=True;st.session_state['_demo_repo']=r;st.session_state['_demo_uid']=u.id
        st.session_state['_ejemplo_elegido']='sara'
        return
    if tipo=='estudiante':
        from core.importadores import demo
        demo.cargar(r,hoy())
        u=next((u for u in r.listar_usuarios() if u.nombre=='Demo · Estudiante'),None)
        if u is None:
            r.cerrar();st.error('No se encontró el archivo del ejemplo de estudiante.');return
        r.guardar_meta(Meta(None,u.id,'Portátil (meta ficticia de ejemplo)',2000000,100000))
        st.session_state['_modo_demo']=True;st.session_state['_demo_repo']=r;st.session_state['_demo_uid']=u.id
        st.session_state['_ejemplo_elegido']='estudiante'
        return
    u=r.crear_usuario('Ejemplo ficticio','COP',es_demo=True)
    b=preparar_movimientos([{'descripcion':'Salario de ejemplo','tipo':'ingreso','monto':'3000000'},
        {'descripcion':'Netflix','monto':'85000'},{'descripcion':'Mercado','monto':'300000'}],u,hoy())
    confirmar(r,u,b,b.filas,hoy())
    r.guardar_meta(Meta(None,u.id,'Portátil',120000000,10000000))
    r.crear_obligacion(u.id,'Arriendo',90000000,'vivienda',hoy(),'mensual')
    r.guardar_presupuesto(u.id,'entretenimiento',hoy().strftime('%Y-%m'),10000000,80)
    st.session_state['_modo_demo']=True;st.session_state['_demo_repo']=r;st.session_state['_demo_uid']=u.id
    st.session_state['_ejemplo_elegido']='cop'

def _cambiar_ejemplo():
    _ejemplo(st.session_state['_ejemplo_elegido'])

def acceso():
    st.title('FinTwin')
    st.write('Accede a tu cuenta o explora un ejemplo.')
    entrar,crear=st.tabs(['Iniciar sesión','Crear cuenta'])
    with entrar:
        with st.form('acceso'):
            alias=st.text_input('Usuario',key='login_alias')
            clave=st.text_input('Contraseña',type='password',key='login_clave')
            enviar=st.form_submit_button('Entrar',type='primary')
        if enviar:
            try:
                token=Autenticacion(_base()).entrar(alias,clave)
                _limpiar();st.session_state['_sesion_token']=token;st.rerun()
            except ValueError as exc:st.error(str(exc))
    with crear:
        with st.form('alta'):
            nombre=st.text_input('Tu nombre',key='alta_nombre',max_chars=80)
            alias_nuevo=st.text_input('Elige tu nombre de usuario',help='De 3 a 64 letras sin tildes, números, punto, guion o guion bajo.',key='alta_alias')
            moneda=st.selectbox('Tu moneda principal',MONEDAS_INICIALES,key='alta_moneda')
            clave_nueva=st.text_input('Crea una contraseña',type='password',help='Entre 12 y 128 caracteres.',key='alta_clave')
            confirmar=st.text_input('Repite la contraseña',type='password',key='alta_confirmar')
            with st.expander('Ya tenía datos en esta instalación'):
                st.caption('Si ya registrabas gastos aquí, usa el código que te entregaron para recuperar ese perfil. Elige la misma moneda que usabas antes.')
                codigo=st.text_input('Código para recuperar tus registros (opcional)',type='password',key='alta_codigo')
            enviar_alta=st.form_submit_button('Crear mi cuenta',type='primary')
        if enviar_alta:
            try:
                if clave_nueva!=confirmar:raise ValueError('Las contraseñas no coinciden.')
                auth=Autenticacion(_base());auth.registrar(alias_nuevo,clave_nueva,nombre,moneda,codigo)
                token=auth.entrar(alias_nuevo,clave_nueva)
                _limpiar();st.session_state['_sesion_token']=token;st.rerun()
            except ValueError as exc:st.error(str(exc))
    st.divider()
    st.write('¿Quieres conocer la app antes de crear una cuenta?')
    if st.button('Explorar un ejemplo',on_click=_ejemplo):st.rerun()
    st.caption('El ejemplo usa datos ficticios y no modifica tu cuenta.')

def requerir_usuario():
    u=usuario_actual()
    if u is None:
        acceso();st.stop()
    return u

def selector_usuario():
    u=requerir_usuario()
    with st.sidebar:
        st.html('<div class="ft-brand">FinTwin<span> AI</span></div>')
        st.caption('TU ESPACIO FINANCIERO')
        st.text(u.nombre)
        st.caption('Moneda principal: '+u.moneda)
        if st.session_state.get('_modo_demo'):
            st.selectbox('Ejemplo',['cop','estudiante','sara'],format_func=lambda x:{'sara':'Sara · COP','cop':'Finanzas personales · COP','estudiante':'Estudiante · INR (rupias indias)'}[x],key='_ejemplo_elegido',on_change=_cambiar_ejemplo)
            st.info('Modo de prueba. Los cambios se pierden al salir y no afectan tu cuenta.')
            if st.button('Salir del ejemplo',on_click=_salir):st.rerun()
        else:
            if st.button('Cerrar sesión',on_click=_salir):st.rerun()
            if st.button('Explorar un ejemplo',on_click=_ejemplo):st.rerun()
