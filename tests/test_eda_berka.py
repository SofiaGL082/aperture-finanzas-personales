import pandas as pd

from investigacion.eda_berka import serie_mensual, autocorrelaciones


def test_serie_preserva_huecos_y_cero_registrado():
    datos = pd.DataFrame({"account_id": [1, 1, 1],
        "fecha": pd.to_datetime(["1995-01-10", "1995-01-20", "1995-03-10"]),
        "monto": [100, 100, 500], "type": ["PRIJEM", "VYDAJ", "PRIJEM"],
        "k_symbol": ["", "", ""]})
    tabla = serie_mensual(datos).set_index("mes")
    assert tabla.loc["1995-01", "flujo_neto"] == 0
    assert tabla.loc["1995-01", "observado"]
    assert pd.isna(tabla.loc["1995-02", "flujo_neto"])
    assert not tabla.loc["1995-02", "observado"]
    assert tabla.loc["1995-03", "salidas"] == 0


def test_separacion_por_cuenta_evitar_mezclar_series():
    datos = pd.DataFrame({"account_id": [1, 2],
        "fecha": pd.to_datetime(["1995-01-10", "1995-03-10"]),
        "monto": [100, 500], "type": ["PRIJEM", "VYBER"], "k_symbol": ["UROK", ""]})
    tabla = serie_mensual(datos)
    assert len(tabla) == 2
    assert tabla.flujo_neto.tolist() == [100, -500]
    assert tabla.intereses.tolist() == [100, 0]


def test_autocorrelacion_no_comprime_meses_ausentes():
    meses = pd.period_range("1995-01", periods=18, freq="M").astype(str)
    tabla = pd.DataFrame({"account_id": [1] * 18, "mes": meses,
        "flujo_neto": list(range(18)), "borde": [False] * 18})
    tabla.loc[8, "flujo_neto"] = float("nan")
    acf = autocorrelaciones(tabla, rezagos=(1,))
    assert acf.iloc[0].pares == 15
