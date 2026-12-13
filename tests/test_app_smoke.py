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
    for ejemplo,moneda,total in [('cop','COP',3),('estudiante','INR',277)]:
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
