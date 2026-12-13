import pandas as pd

from investigacion.viabilidad_berka import centavos, cobertura


def test_importes_invalidos_no_se_redondean_ni_desaparecen():
    valores = centavos(pd.Series(["12.30", "", "NaN", "Infinity", "0.001", "-1", "0"]))
    assert valores.iloc[0] == 1230
    assert valores.iloc[1:5].isna().all()
    assert valores.iloc[5:].tolist() == [-100, 0]


def test_continuidad_cuenta_meses_unicos_y_detecta_huecos():
    datos = pd.DataFrame({"account_id": [1, 1, 1, 2, 2],
                          "mes": pd.PeriodIndex(["1996-01", "1996-01", "1996-03",
                                                 "1996-01", "1996-02"], freq="M")})
    resultado = cobertura(datos)
    assert resultado.loc[1, "count"] == 2
    assert resultado.loc[1, "huecos"] == 1
    assert resultado.loc[2, "huecos"] == 0


def test_24_meses_observados_no_equivalen_a_24_sin_bordes():
    datos = pd.DataFrame({"account_id": [1] * 24,
                          "mes": pd.period_range("1995-01", periods=24, freq="M")})
    resultado = cobertura(datos)
    assert resultado.loc[1, "count"] == 24
    assert resultado.loc[1, "meses_sin_bordes"] == 22
