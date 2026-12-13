import pandas as pd

from investigacion.revisar_meses_unilaterales import resumir_meses, verificar_cadena


def test_distingue_intereses_de_depositos_y_ceros_de_salidas():
    datos = pd.DataFrame({"account_id": [1, 1, 2, 3, 4],
                          "mes": pd.PeriodIndex(["1995-01"] * 5, freq="M"),
                          "type": ["PRIJEM", "VYDAJ", "PRIJEM", "VYDAJ", "PRIJEM"],
                          "monto": [100, 0, 300, 50, 200],
                          "k_symbol": ["UROK", "SLUZBY", "", "SLUZBY", "UROK"]})
    resumen = resumir_meses(datos)
    assert resumen.loc[1, "clase"].iloc[0] == "solo_entrada"
    assert not resumen.loc[1, "entrada_no_interes"].iloc[0]
    assert resumen.loc[2, "entrada_no_interes"].iloc[0]
    assert resumen.loc[3, "clase"].iloc[0] == "solo_salida"
    assert not resumen.loc[3, "salida_no_cargo"].iloc[0]


def test_reconstruye_un_solo_sentido_sin_depender_del_orden_del_archivo():
    abonos = pd.DataFrame({"saldo": [1500, 1000, 1400], "monto": [100, 1000, 400]})
    cargos = pd.DataFrame({"saldo": [300, 700, 500], "monto": [200, 300, 200]})
    assert verificar_cadena(abonos, True) == {"pares": 2, "exactos": 2, "tolerancia_010": 2}
    assert verificar_cadena(cargos, False) == {"pares": 2, "exactos": 2, "tolerancia_010": 2}


def test_una_discrepancia_grande_no_se_explica_por_redondeo():
    filas = pd.DataFrame({"saldo": [1000, 1600], "monto": [1000, 400]})
    assert verificar_cadena(filas, True)["tolerancia_010"] == 0
