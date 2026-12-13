import pandas as pd
import pytest
from investigacion.diagnostico_cobertura import agregar,diferencia_pareada


def test_diagnostico_mantiene_igual_peso_por_cuenta():
    t=pd.DataFrame({"account_id":[1,1,2],"dentro":[1.,1.,0.],"falla_inferior":[0.,0.,1.],
                    "falla_superior":[0.,0.,0.],"ancho_ingreso":[2.,2.,4.],"magnitud_ingreso":[1.,1.,3.],"escala_ingresos":[100.,100.,200.]})
    r=agregar(t)
    assert r["cobertura_macro"]==.5
    assert r["ancho_ingreso_macro"]==3.
    assert r["falla_inferior_macro"]==.5


def test_diferencia_pareada_controla_cuenta_y_no_pesa_filas():
    t=pd.DataFrame({"account_id":[1,1,2],"dentro_1996":[1.,1.,0.],"dentro_1997":[0.,0.,0.]})
    r=diferencia_pareada(t)
    assert r["diferencia_1997_menos_1996"]==-.5
    assert r["cuentas"]==2 and r["pares"]==3
    assert r["ic95_diferencia"][1]<=0
