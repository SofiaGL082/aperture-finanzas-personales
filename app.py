"""Punto de entrada de FinTwin.

    streamlit run app.py

Define la navegación y la barra lateral; cada pantalla vive en interfaz/paginas/.
"""

import streamlit as st

from interfaz import estado, ui

st.set_page_config(page_title="FinTwin AI | Aperture", page_icon="💰", layout="wide")
ui.estilos()

# Comprobar identidad antes de registrar o ejecutar cualquier pantalla financiera.
autenticado = estado.usuario_actual() is not None

navegacion = st.navigation(
    {
        "": [
            st.Page(ui.PAGINAS["inicio"], title="Inicio", icon=":material/home:", default=True),
        ],
        "Mis movimientos": [
            st.Page(ui.PAGINAS["registrar"], title="Registrar", icon=":material/add_circle:"),
            st.Page(ui.PAGINAS["historial"], title="Historial", icon=":material/receipt_long:"),
        ],
        "Análisis": [
            st.Page("interfaz/paginas/asistente.py", title="Asistente", icon=":material/chat:"),
            st.Page(ui.PAGINAS["reporte"], title="Reporte mensual", icon=":material/bar_chart:"),
            st.Page(ui.PAGINAS["metas"], title="Metas de ahorro", icon=":material/savings:"),
        ],
    },
    position="sidebar" if autenticado else "hidden",
)
if not autenticado:
    estado.acceso()
    st.stop()
estado.selector_usuario()
navegacion.run()
