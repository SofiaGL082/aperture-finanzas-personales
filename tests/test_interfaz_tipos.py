from enum import StrEnum

from core.dominio import Usuario
from interfaz.ui import monto_con_signo


def test_signo_se_conserva_con_tipos_equivalentes_tras_recarga():
    class TipoAntesDeRecarga(StrEnum):
        INGRESO = "ingreso"
        GASTO = "gasto"

    usuario = Usuario(1, "Prueba", "COP", False)
    assert monto_con_signo(10000, TipoAntesDeRecarga.INGRESO, usuario).startswith("+")
    assert monto_con_signo(10000, TipoAntesDeRecarga.GASTO, usuario).startswith("−")
