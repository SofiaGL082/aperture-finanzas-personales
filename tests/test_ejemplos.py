import pandas as pd
import pytest

from investigacion.ejemplos import ATRIBUTOS, SERIES, construir


def panel_prueba():
    meses = pd.period_range("1993-01", periods=48, freq="M")
    panel = pd.DataFrame({"account_id": 1, "mes": meses.astype(str),
        "flujo_neto": [i * 100 for i in range(48)],
        "entradas": [10000 + i * 100 for i in range(48)], "salidas": 10000,
        "intereses": 0, "cargos": 0, "movimientos": 2, "observado": True})
    cuentas = pd.DataFrame({"account_id": [1], "fecha_apertura": pd.to_datetime(["1993-01-01"])})
    return panel, cuentas


def test_24_meses_excluyen_apertura_y_rezagos_apuntan_al_pasado():
    panel, cuentas = panel_prueba()
    tabla = construir(panel, cuentas, "1995-01", "1995-02").set_index("mes_objetivo")
    assert tabla.loc["1995-01", "motivo"] == "historia_insuficiente"
    fila = tabla.loc["1995-02"]
    assert fila.motivo == "utilizable"
    assert fila.mes_origen == "1995-01"
    assert fila.inicio_ventana_24 == "1993-02"
    assert fila.flujo_neto_lag_1 == 2400
    assert fila.flujo_neto_lag_12 == 1300
    assert fila.flujo_neto_media_12 == 1850
    assert fila.objetivo_flujo_centavos == 2500


def test_cambiar_objetivo_y_futuro_no_cambia_atributos_ni_elegibilidad():
    panel, cuentas = panel_prueba()
    antes = construir(panel, cuentas, "1995-02", "1995-02")
    panel.loc[panel.mes.ge("1995-02"), list(SERIES)] = 987654321
    despues = construir(panel, cuentas, "1995-02", "1995-02")
    pd.testing.assert_frame_equal(antes[ATRIBUTOS + ["historia_24_observada"]],
                                  despues[ATRIBUTOS + ["historia_24_observada"]])
    assert antes.objetivo_flujo_centavos.iloc[0] != despues.objetivo_flujo_centavos.iloc[0]


def test_objetivo_ausente_no_quita_la_elegibilidad_por_historia():
    panel, cuentas = panel_prueba()
    con_etiqueta = construir(panel, cuentas, "1995-02", "1995-02")
    truncado = panel[panel.mes.le("1995-01")]
    sin_etiqueta = construir(truncado, cuentas, "1995-02", "1995-02")
    pd.testing.assert_frame_equal(con_etiqueta[ATRIBUTOS], sin_etiqueta[ATRIBUTOS])
    assert sin_etiqueta.historia_24_observada.iloc[0]
    assert sin_etiqueta.motivo.iloc[0] == "objetivo_no_observado"
    assert pd.isna(sin_etiqueta.objetivo_flujo_centavos.iloc[0])


def test_hueco_no_se_comprime_y_cero_observado_si_cuenta():
    panel, cuentas = panel_prueba()
    panel.loc[panel.mes.eq("1994-01"), "flujo_neto"] = 0
    assert construir(panel, cuentas, "1995-02", "1995-02").historia_24_observada.iloc[0]
    panel = panel[panel.mes.ne("1994-01")]
    tabla = construir(panel, cuentas, "1995-02", "1995-02")
    assert tabla.motivo.iloc[0] == "hueco_o_valor_desconocido_en_pasado"


def test_otras_cuentas_no_contaminan_variables_y_duplicados_fallan():
    panel, cuentas = panel_prueba()
    referencia = construir(panel, cuentas, "1995-02", "1995-02")
    otra = panel.assign(account_id=2, flujo_neto=999999)
    ampliado = construir(pd.concat([panel, otra], ignore_index=True), cuentas, "1995-02", "1995-02")
    pd.testing.assert_frame_equal(referencia, ampliado)
    with pytest.raises(ValueError, match="duplicados"):
        construir(pd.concat([panel, panel.iloc[:1]], ignore_index=True), cuentas, "1995-02", "1995-02")
