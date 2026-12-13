import numpy as np
import pandas as pd
import pytest
from investigacion.calibracion import (comprobar_division, seleccionar_cuentas, correccion_conformal,
                                      puntajes, filtrar, metricas_intervalo)


def test_division_rechaza_solapamiento_y_cuentas_reservadas():
    original={"cuentas":{"entrenamiento":[1,2,3],"validacion":[4],"prueba":[5]}}
    comprobar_division(original,{"ajuste":[1,2],"calibracion":[3]})
    with pytest.raises(ValueError): comprobar_division(original,{"ajuste":[1,2],"calibracion":[2,3]})
    with pytest.raises(ValueError): comprobar_division(original,{"ajuste":[1,2],"calibracion":[5]})


def test_cuantil_conformal_usa_rango_finito_no_percentil_interpolado():
    q,k=correccion_conformal([0.,1.,2.,3.])
    assert k==4 and q==3.
    with pytest.raises(ValueError,match="suficientes"): correccion_conformal([1.,2.,3.])
    with pytest.raises(ValueError): correccion_conformal([1.,2.,3.,np.nan])


def test_seleccion_un_origen_por_cuenta_no_consulta_importes():
    t=pd.DataFrame({"account_id":[1,1,2,2],"mes_objetivo":["1996-01","1996-02"]*2,"y":[1.,2.,3.,4.]})
    claves=["account_id","mes_objetivo"]
    a=t.loc[seleccionar_cuentas(t),claves].sort_values(claves).reset_index(drop=True)
    t.y=-99999
    t=t.sample(frac=1,random_state=7)
    b=t.loc[seleccionar_cuentas(t),claves].sort_values(claves).reset_index(drop=True)
    pd.testing.assert_frame_equal(a,b)
    assert a.account_id.nunique()==len(a)==2


def test_filtro_purga_objetivos_que_cruzan_corte_y_otras_cuentas():
    t=pd.DataFrame({"account_id":[1,1,1,2],"mes_objetivo":["1995-10","1995-11","1995-12","1995-10"],
                    "escala_ingresos":[100.]*4,"objetivo_3":[1.,2.,3.,4.]})
    x,c=filtrar(t,[1],"1995-01","1995-12",3)
    assert x.mes_objetivo.tolist()==["1995-10"]
    assert c["cruzan_fin_periodo"]==2


def test_scores_y_ensanchamiento_no_reducen_cobertura():
    y=np.array([-2.,0.,3.]); lo=np.array([-1.,-1.,-1.]); hi=np.ones(3)
    np.testing.assert_array_equal(puntajes(y,lo,hi),[1.,0.,2.])
    antes=(y>=lo)&(y<=hi); despues=(y>=lo-2)&(y<=hi+2)
    assert (despues>=antes).all()


def test_cobertura_macro_no_pesa_mas_cuenta_con_mas_meses():
    t=pd.DataFrame({"account_id":[1,1,2],"y":[0.,0.,10.]})
    r=metricas_intervalo(t,np.full(3,-1.),np.ones(3))
    assert r["cobertura_global"]==pytest.approx(2/3)
    assert r["cobertura_macro_cuenta"]==.5
