import numpy as np
import pandas as pd
import pytest

from investigacion.normalizacion import representar, escala_ingresos, ajustar_predecir


def ejemplo():
    return pd.DataFrame({"entradas_mediana_12": [100., 200., 300., 400.],
                         "flujo_neto_lag_1": [10., 40., -30., 80.],
                         "movimientos_media_3": [2., 3., 4., 5.],
                         "mes_objetivo_seno": [0., 1., 0., -1.],
                         "y": [20., 10., -50., 100.]})


ATRIBUTOS = ["entradas_mediana_12", "flujo_neto_lag_1", "movimientos_media_3", "mes_objetivo_seno"]


def test_normaliza_solo_montos_y_no_muta_original():
    df = ejemplo()
    original = df.copy(deep=True)
    x = representar(df, ATRIBUTOS, True)
    np.testing.assert_allclose(x.entradas_mediana_12, 1.)
    np.testing.assert_allclose(x.flujo_neto_lag_1, [.1, .2, -.1, .2])
    pd.testing.assert_series_equal(x.movimientos_media_3, df.movimientos_media_3)
    pd.testing.assert_frame_equal(df, original)


def test_rechaza_escala_cero_negativa_y_ausente():
    df = ejemplo()
    df.entradas_mediana_12 = [0., -1., np.nan, np.inf]
    assert np.isnan(escala_ingresos(df)).all()
    with pytest.raises(ValueError, match="Escala"):
        representar(df, ATRIBUTOS, True)


def test_transformacion_no_lee_objetivo_y_es_invariante_a_unidad():
    df = ejemplo()
    otro = df.copy()
    otro[["entradas_mediana_12", "flujo_neto_lag_1", "y"]] *= 1000
    pd.testing.assert_frame_equal(representar(df, ATRIBUTOS, True), representar(otro, ATRIBUTOS, True))
    otro.y = -999999
    pd.testing.assert_frame_equal(representar(df, ATRIBUTOS, True), representar(otro, ATRIBUTOS, True))


def test_prediccion_normalizada_recupera_unidad_del_usuario():
    tr = ejemplo()
    va = tr.iloc[:2].copy()
    p = ajustar_predecir("ridge", {"alpha": 1.}, tr, va, ATRIBUTOS, True)
    otra = va.copy()
    otra[["entradas_mediana_12", "flujo_neto_lag_1"]] *= 500
    nueva = ajustar_predecir("ridge", {"alpha": 1.}, tr, otra, ATRIBUTOS, True)
    np.testing.assert_allclose(nueva, p * 500)
