import numpy as np
import pandas as pd
import pytest
from investigacion.historial import construir_historia, atributos_historia, SERIES
from investigacion.comparar_historial import cohorte_comun, elegibles, bases
from investigacion.ejemplos import construir, ATRIBUTOS


def datos(omitir=()):
    meses=pd.period_range("1993-01",periods=42,freq="M")
    p=pd.DataFrame({"account_id":1,"mes":meses.astype(str),"observado":True})
    for i,s in enumerate(SERIES): p[s]=np.arange(42)*100.+(i+1)*1000
    p.loc[list(omitir),list(SERIES)]=np.nan
    p.loc[list(omitir),"observado"]=False
    c=pd.DataFrame({"account_id":[1],"fecha_apertura":[pd.Timestamp("1993-01-01")]})
    return p,c


def test_tres_meses_no_exige_doce_y_respeta_apertura():
    p,c=datos()
    t=construir_historia(p,c,"1993-01","1996-06",3).set_index("mes_objetivo")
    assert not t.loc["1993-04","historia_observada"]
    assert t.loc["1993-05","historia_observada"]
    assert not any("_12" in a or "lag_6" in a for a in atributos_historia(3))
    assert t.loc["1993-05","flujo_neto_lag_1"]==p.loc[3,"flujo_neto"]
    assert t.loc["1993-05","escala_ingresos"]==np.median(p.loc[1:3,"entradas"])


def test_cambio_futuro_no_cambia_atributos_ni_escalas():
    p,c=datos()
    a=construir_historia(p,c,"1993-01","1996-06",6).set_index("mes_objetivo")
    p.loc[p.mes.ge("1995-06"),list(SERIES)]=9999999
    b=construir_historia(p,c,"1993-01","1996-06",6).set_index("mes_objetivo")
    columnas=atributos_historia(6)+["escala_ingresos","escala_mase"]
    pd.testing.assert_series_equal(a.loc["1995-06",columnas],b.loc["1995-06",columnas])


def test_hueco_no_es_cero_y_objetivo_no_cruza_corte():
    p,c=datos(omitir=(30,))
    t=construir_historia(p,c,"1993-01","1996-06",3).set_index("mes_objetivo")
    assert not t.loc["1995-08","historia_observada"]
    assert pd.isna(t.loc["1995-06","objetivo_3"])
    assert pd.isna(t.loc["1996-05","objetivo_3"])
    assert pd.notna(t.loc["1996-04","objetivo_3"])


def test_historia_24_reproduce_constructor_anterior():
    p,c=datos()
    anterior=construir(p,c,"1993-01","1996-06").set_index("mes_objetivo")
    nuevo=construir_historia(p,c,"1993-01","1996-06",24).set_index("mes_objetivo")
    pd.testing.assert_frame_equal(anterior[ATRIBUTOS],nuevo[atributos_historia(24)])
    np.testing.assert_allclose(anterior.escala_mase_24.astype(float),nuevo.escala_mase.astype(float),equal_nan=True)
    np.testing.assert_array_equal(anterior.historia_24_observada,nuevo.historia_observada)


def test_comun_intersecta_tambien_entrenamiento_y_escala():
    p,c=datos()
    d={n:{g:construir_historia(p,c,"1993-01","1996-06",n) for g in ("entrenamiento","validacion")} for n in (3,6,12,24)}
    for n in d:
        for g in d[n]: d[n][g]=d[n][g][d[n][g].historia_observada].copy()
    d[3]["entrenamiento"].loc[d[3]["entrenamiento"].mes_objetivo.eq("1995-06"),"escala_ingresos"]=0
    comunes=cohorte_comun(d,"entrenamiento",1)
    assert (1,"1995-06") not in comunes
    assert comunes.isin(pd.MultiIndex.from_frame(elegibles(d[24]["entrenamiento"],1)[["account_id","mes_objetivo"]])).all()
    assert "estacional" not in bases(elegibles(d[3]["validacion"],1),3,1)


def test_doce_y_24_tienen_mismas_variables_pero_distinta_elegibilidad():
    p,c=datos()
    a=construir_historia(p,c,"1993-01","1996-06",12).set_index("mes_objetivo")
    b=construir_historia(p,c,"1993-01","1996-06",24).set_index("mes_objetivo")
    assert atributos_historia(12)==atributos_historia(24)
    assert a.loc["1994-05","historia_observada"]
    assert not b.loc["1994-05","historia_observada"]
    pd.testing.assert_series_equal(a.loc["1995-06",atributos_historia(12)],b.loc["1995-06",atributos_historia(24)])
