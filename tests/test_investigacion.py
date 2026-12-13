import numpy as np
import pandas as pd
import pytest

from investigacion import comun
from investigacion.ejemplos import ATRIBUTOS, construir
from investigacion.eda_berka import serie_mensual
from investigacion.modelos import bootstrap_por_cuenta, division_interna, predicciones_base
from investigacion.viabilidad_berka import conclusiones_viabilidad


def transacciones(meses, cuenta=1, inicio="1993-01", omitir=()):
    filas = []
    for i, mes in enumerate(pd.period_range(inicio, periods=meses, freq="M")):
        if i in omitir:
            continue
        filas.append({"account_id": cuenta, "fecha": pd.Timestamp(mes.year, mes.month, 3), "type": "PRIJEM",
                      "monto": 100_000 + i * 100, "k_symbol": ""})
        filas.append({"account_id": cuenta, "fecha": pd.Timestamp(mes.year, mes.month, 11), "type": "VYDAJ",
                      "monto": 60_000, "k_symbol": "SIPO"})
    datos = pd.DataFrame(filas)
    datos["monto"] = datos.monto.astype("Int64")
    return datos


def panel_y_cuentas(meses=40, omitir=()):
    datos = transacciones(meses, omitir=omitir)
    panel = serie_mensual(datos, corte="1999-12-31")
    cuentas = pd.DataFrame({"account_id": [1], "fecha_apertura": [pd.Timestamp("1993-01-01")]})
    return panel, cuentas


def test_centavos_rechaza_fracciones_de_centavo():
    valores = comun.centavos(pd.Series(["700.00", "12.345", "abc", "0.10"]))
    assert valores.tolist() == [70000, pd.NA, pd.NA, 10]


def test_el_mes_de_corte_no_es_borde():
    primero, ultimo = pd.Period("1995-03", "M"), pd.Period("1997-12", "M")
    marcas = comun.es_borde(pd.period_range(primero, ultimo, freq="M"), primero, ultimo, "1997-12-31")
    assert marcas[0] and not marcas[-1]
    ultimo_previo = pd.Period("1997-06", "M")
    marcas = comun.es_borde(pd.period_range(primero, ultimo_previo, freq="M"), primero, ultimo_previo, "1997-12-31")
    assert marcas[-1]


def test_serie_mensual_conserva_meses_ausentes():
    datos = transacciones(6, omitir=(3,))
    panel = serie_mensual(datos, corte="1999-12-31")
    assert len(panel) == 6
    assert panel.observado.tolist() == [True, True, True, False, True, True]
    assert pd.isna(panel.loc[3, "flujo_neto"])
    assert panel.loc[0, "flujo_neto"] == 40_000


def test_rezagos_usan_solo_meses_anteriores():
    panel, cuentas = panel_y_cuentas()
    ejemplos = construir(panel, cuentas, "1993-01", "1996-04")
    utiles = ejemplos[ejemplos.motivo.eq("utilizable")]
    assert len(utiles) > 0
    flujo = panel.set_index("mes").flujo_neto.astype(float)
    for fila in utiles.itertuples():
        objetivo = pd.Period(fila.mes_objetivo, "M")
        assert fila.flujo_neto_lag_1 == flujo[str(objetivo - 1)]
        assert fila.flujo_neto_lag_12 == flujo[str(objetivo - 12)]
        assert fila.objetivo_flujo_centavos == flujo[str(objetivo)]
        assert fila.mes_origen < fila.mes_objetivo
    assert utiles[ATRIBUTOS].notna().all().all()


def test_un_hueco_en_el_pasado_bloquea_el_ejemplo():
    panel, cuentas = panel_y_cuentas(omitir=(30,))
    ejemplos = construir(panel, cuentas, "1993-01", "1996-04").set_index("mes_objetivo")
    assert ejemplos.loc["1995-06", "motivo"] == "utilizable"
    assert ejemplos.loc["1995-07", "motivo"] == "objetivo_no_observado"
    assert ejemplos.loc["1995-08", "motivo"] == "hueco_o_valor_desconocido_en_pasado"


def test_objetivo_acumulado_no_pasa_del_fin():
    panel, cuentas = panel_y_cuentas()
    ejemplos = construir(panel, cuentas, "1993-01", "1996-04").set_index("mes_objetivo")
    flujo = panel.set_index("mes").flujo_neto.astype(float)
    esperado = sum(flujo[str(pd.Period("1996-01", "M") + k)] for k in range(3))
    assert ejemplos.loc["1996-01", "objetivo_acumulado_3_centavos"] == esperado
    assert pd.isna(ejemplos.loc["1996-03", "objetivo_acumulado_3_centavos"])
    estacional = sum(flujo[str(pd.Period("1995-01", "M") + k)] for k in range(3))
    assert ejemplos.loc["1996-01", "base_estacional_3_centavos"] == estacional


def test_division_interna_no_comparte_meses_objetivo():
    meses = [str(m) for m in pd.period_range("1995-01", "1996-12", freq="M")]
    df = pd.DataFrame({"mes_objetivo": meses})
    ajuste, evaluacion = division_interna(df, 3)
    finales_ajuste = pd.PeriodIndex(ajuste.mes_objetivo, freq="M") + 2
    assert finales_ajuste.max() <= pd.Period("1996-06", "M")
    assert pd.PeriodIndex(evaluacion.mes_objetivo, freq="M").min() > pd.Period("1996-06", "M")
    assert (pd.PeriodIndex(evaluacion.mes_objetivo, freq="M") + 2).max() <= pd.Period("1996-12", "M")


def test_lineas_base_escalan_con_el_horizonte():
    df = pd.DataFrame({"flujo_neto_lag_1": [10.0], "flujo_neto_media_12": [4.0], "flujo_neto_mediana_12": [3.0],
                       "flujo_neto_lag_12": [7.0], "base_estacional_3_centavos": [20.0]})
    base = predicciones_base(df, 3)
    assert base["cero"][0] == 0 and base["ultimo_mes"][0] == 30 and base["mediana_12"][0] == 9
    assert base["estacional"][0] == 20
    assert predicciones_base(df, 1)["estacional"][0] == 7


def test_bootstrap_detecta_mejora_y_empate():
    cuentas = np.repeat(np.arange(50), 4)
    error_b = np.full(200, 1000.0)
    empate = bootstrap_por_cuenta(cuentas, error_b, error_b, repeticiones=200)
    assert empate["diferencia_mae"] == 0 and empate["ic95"][0] <= 0 <= empate["ic95"][1]
    mejora = bootstrap_por_cuenta(cuentas, error_b - 500, error_b, repeticiones=200)
    assert mejora["ic95"][1] < 0 and mejora["cuentas"] == 50


def test_conclusiones_se_calculan_de_los_criterios():
    criterios = {"a": {"umbral": 0.9, "observado": 0.95, "cumple": True},
                 "b": {"umbral": 0.95, "observado": 0.9, "cumple": False}}
    textos = conclusiones_viabilidad(criterios, 0, 0)
    assert textos[0] == "1 de 2 criterios operativos se cumplen."
    assert "b (0.900 frente a 0.95)" in textos[1]


def test_faltan_fuentes_da_un_error_claro(tmp_path):
    with pytest.raises(FileNotFoundError, match="asc originales"):
        comun.hashes_fuentes(tmp_path)


def test_metricas_dan_igual_peso_a_cuentas_y_excluyen_escala_cero():
    from investigacion.modelos import metricas
    m = metricas(np.array([100., 100., 1000.]), np.zeros(3), np.ones(3), 400.,
                 np.array([1, 1, 2]), np.array([100., 100., 0.]))
    assert m["mae"] == 4.0
    assert m["mae_macro_cuenta"] == 5.5
    assert m["mase_macro_cuenta"] == 1.0
    assert m["mase_cuentas_validas"] == 1
    assert m["mase_cobertura"] == pytest.approx(2/3)


def test_bootstrap_usa_media_por_cuenta_no_por_fila():
    r = bootstrap_por_cuenta([1, 1, 1, 2], [0., 0., 0., 1000.], np.zeros(4), repeticiones=100)
    assert r["diferencia_mae"] == 5.0


def test_escala_mase_y_atributos_no_usan_objetivo_ni_futuro():
    panel, cuentas = panel_y_cuentas()
    antes = construir(panel, cuentas, "1993-01", "1996-04").set_index("mes_objetivo")
    panel.loc[panel.mes.ge("1995-06"), "flujo_neto"] = 99999999
    despues = construir(panel, cuentas, "1993-01", "1996-04").set_index("mes_objetivo")
    columnas = ATRIBUTOS + ["escala_mase_24"]
    pd.testing.assert_series_equal(antes.loc["1995-06", columnas], despues.loc["1995-06", columnas])
