"""Pruebas de navegación sobre bases temporales; no requieren un LLM activo."""
import pytest
from streamlit.testing.v1 import AppTest

@pytest.fixture
def app_temporal(tmp_path,monkeypatch):
    from interfaz import estado
    estado._base.clear()
    monkeypatch.setenv('FINTWIN_DB',str(tmp_path/'qa.db'))
    monkeypatch.setenv('FINTWIN_HOY','2026-12-13')
    app=AppTest.from_file('app.py',default_timeout=30).run()
    yield app
    demo=app.session_state.filtered_state.get('_demo_repo')
    if demo:demo.cerrar()
    estado._base().cerrar()
    estado._base.clear()

def boton(app,nombre):return next(b for b in app.button if b.label==nombre)

def test_url_directa_no_omite_login(app_temporal):
    app=app_temporal
    app.switch_page('interfaz/paginas/historial.py').run()
    assert not app.exception
    assert any(b.label=='Entrar' for b in app.button)
    assert len(app.metric)==0


def test_dos_ejemplos_seis_pantallas_sin_escribir_cuentas(app_temporal):
    from interfaz import estado
    app=app_temporal
    boton(app,'Explorar un ejemplo').click().run()
    for ejemplo,moneda,total in [('cop','COP',3),('estudiante','INR',277),('sara','COP',4)]:
        app.selectbox(key='_ejemplo_elegido').set_value(ejemplo).run()
        assert not app.exception
        r=app.session_state['_demo_repo'];uid=app.session_state['_demo_uid']
        assert r.obtener_usuario(uid).moneda==moneda
        assert len(r.listar_movimientos(uid))==total
        for pantalla in ['inicio','registrar','historial','reporte','metas','asistente']:
            app.switch_page('interfaz/paginas/'+pantalla+'.py').run()
            assert not app.exception,(ejemplo,pantalla)
    assert estado._base().listar_usuarios()==[]
    boton(app,'Salir del ejemplo').click().run()
    assert not app.exception and any(b.label=='Entrar' for b in app.button)

@pytest.mark.parametrize('opcion,categoria',[('Plan de celular o internet','vivienda'),('Compra de teléfono','compras')])
def test_telecom_aclara_antes_de_preparar_y_no_guarda(app_temporal,monkeypatch,opcion,categoria):
    from core import agente
    monkeypatch.setattr(agente,'estado_motor',lambda:(True,'prueba'))
    app=app_temporal
    boton(app,'Explorar un ejemplo').click().run()
    app.selectbox(key='_ejemplo_elegido').set_value('sara').run()
    app.switch_page('interfaz/paginas/asistente.py').run()
    app.chat_input[0].set_value('gasté 40k en Claro').run()
    assert app.session_state['ai_borrador'] is None
    assert app.session_state['ai_telecom']['descripcion']=='Claro'
    boton(app,opcion).click().run()
    b=app.session_state['ai_borrador']
    assert b.filas[0]['monto']==4000000
    assert b.filas[0]['categoria']==categoria
    boton(app,'Confirmar y guardar').click().run()
    assert any('Marca la confirmación' in x.value for x in app.warning)
    r=app.session_state['_demo_repo'];uid=app.session_state['_demo_uid']
    assert len(r.listar_movimientos(uid))==4
    assert not app.exception


def test_conversacion_telecom_y_guardado_solo_con_confirmacion(app_temporal,monkeypatch):
    from core import agente
    from langchain_ollama import ChatOllama
    def prohibido(*a,**k):raise AssertionError('No debe usar el modelo')
    monkeypatch.setattr(ChatOllama,'__init__',prohibido)
    monkeypatch.setattr(agente,'estado_motor',lambda:(False,'apagado'))
    app=app_temporal
    boton(app,'Explorar un ejemplo').click().run()
    app.switch_page('interfaz/paginas/asistente.py').run()
    r=app.session_state['_demo_repo'];uid=app.session_state['_demo_uid'];antes=len(r.listar_movimientos(uid))
    app.chat_input[0].set_value('gasté 40k en Claro').run()
    app.chat_input[0].set_value('es un plan de celular').run()
    b=app.session_state['ai_borrador']
    assert b.filas[0]['categoria']=='vivienda' and b.filas[0]['monto']==4000000
    assert len(r.listar_movimientos(uid))==antes
    boton(app,'Confirmar y guardar').click().run()
    assert len(r.listar_movimientos(uid))==antes
    next(x for x in app.checkbox if x.label=='Revisé los datos y quiero guardar estos movimientos').check().run()
    boton(app,'Confirmar y guardar').click().run()
    assert len(r.listar_movimientos(uid))==antes+1
    assert app.session_state['ai_borrador'] is None and not app.exception


def test_conversacion_meta_guarda_contexto_no_datos(app_temporal,monkeypatch):
    from core import agente
    from langchain_ollama import ChatOllama
    def prohibido(*a,**k):raise AssertionError('No debe usar el modelo')
    monkeypatch.setattr(ChatOllama,'__init__',prohibido)
    monkeypatch.setattr(agente,'estado_motor',lambda:(False,'apagado'))
    app=app_temporal
    boton(app,'Explorar un ejemplo').click().run()
    app.selectbox(key='_ejemplo_elegido').set_value('estudiante').run()
    app.switch_page('interfaz/paginas/asistente.py').run()
    r=app.session_state['_demo_repo'];uid=app.session_state['_demo_uid'];antes=r._con.total_changes
    for texto in ['Qué gastos reducir para comprar el portátil de mi meta, últimos tres meses','puedo ahorrar 3500 INR al mes','para el 30/06/2027']:
        app.chat_input[0].set_value(texto).run()
        assert not app.exception
    salida=app.session_state['ai_mensajes'][-1]['resultado']['resultados'][-1]['resultado']
    assert salida['plan_declarado']['meses_necesarios']==6 and salida['plan_declarado']['alcanza']
    assert r.listar_metas(uid)[0].fecha_limite is None and r._con.total_changes==antes
    boton(app,'Limpiar conversación').click().run()
    assert not app.session_state.filtered_state.get('ai_memoria')
