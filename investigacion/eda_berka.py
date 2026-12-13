"""EDA mensual de desarrollo. Ejecutar python -B -m investigacion.eda_berka."""

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.io as pio

from investigacion.comun import (CORTE, ORIGEN, RAIZ, cargar_desarrollo, es_borde, hash_division,
                                 leer_cuentas)


def serie_mensual(datos, corte=CORTE):
    """Reindexa dentro de cada cuenta. Un mes ausente conserva montos nulos."""
    datos = datos.copy()
    datos["mes"] = datos.fecha.dt.to_period("M")
    datos["entrada"] = datos.monto.where(datos.type.eq("PRIJEM"), 0)
    datos["salida"] = datos.monto.where(datos.type.isin(["VYDAJ", "VYBER"]), 0)
    datos["intereses"] = datos.monto.where(datos.k_symbol.eq("UROK"), 0)
    datos["cargos"] = datos.monto.where(datos.k_symbol.isin(["SLUZBY", "SANKC. UROK"]), 0)
    observados = datos.groupby(["account_id", "mes"]).agg(
        entradas=("entrada", "sum"), salidas=("salida", "sum"),
        intereses=("intereses", "sum"), cargos=("cargos", "sum"),
        movimientos=("monto", "size"))
    partes = []
    for cuenta, grupo in observados.groupby(level="account_id"):
        grupo = grupo.droplevel("account_id")
        indice = pd.period_range(grupo.index.min(), grupo.index.max(), freq="M")
        tabla = grupo.reindex(indice)
        tabla["observado"] = tabla.movimientos.notna()
        tabla["borde"] = es_borde(indice, indice.min(), indice.max(), corte)
        tabla["flujo_neto"] = tabla.entradas - tabla.salidas
        tabla["account_id"] = cuenta
        tabla["mes"] = indice.astype(str)
        partes.append(tabla.reset_index(drop=True))
    return pd.concat(partes, ignore_index=True)


def autocorrelaciones(mensual, rezagos=(1, 2, 3, 12)):
    """Correlación por cuenta usando pares de meses calendarios consecutivos."""
    resultados = []
    for cuenta, grupo in mensual.groupby("account_id"):
        valores = grupo.sort_values("mes").flujo_neto.where(~grupo.sort_values("mes").borde)
        for rezago in rezagos:
            pares = pd.concat([valores, valores.shift(rezago)], axis=1).dropna()
            if len(pares) >= 12 and (pares.nunique() > 1).all():
                resultados.append({"account_id": cuenta, "rezago": rezago,
                                   "pares": len(pares), "correlacion": float(pares.iloc[:, 0].corr(pares.iloc[:, 1]))})
    return pd.DataFrame(resultados, columns=["account_id", "rezago", "pares", "correlacion"])


def ejecutar():
    salida = RAIZ / "reports/eda_berka"
    salida.mkdir(parents=True, exist_ok=True)
    procesado = RAIZ / "data/processed/berka"
    procesado.mkdir(parents=True, exist_ok=True)
    division, datos, _, elegibles = cargar_desarrollo(solo_elegibles=True)
    grupos = {i: grupo for grupo in ("entrenamiento", "validacion") for i in division["cuentas"][grupo]}
    mensual = serie_mensual(datos, division["corte_temporal_desarrollo"])
    mensual["grupo"] = mensual.account_id.map(grupos)
    assert set(mensual.account_id).isdisjoint(division["cuentas"]["prueba"])
    assert mensual.mes.max() <= division["corte_temporal_desarrollo"][:7]
    # Saldo de cierre solo cuando la última fecha tiene una sola transacción.
    ultima_fecha = datos.groupby(["account_id", "mes"]).fecha.transform("max")
    finales = datos[datos.fecha.eq(ultima_fecha)].copy()
    finales["cantidad_final"] = finales.groupby(["account_id", "mes"]).fecha.transform("size")
    finales["saldo_cierre"] = finales.saldo.where(finales.cantidad_final.eq(1))
    cierres = finales.groupby(["account_id", "mes"]).agg(
        saldo_cierre=("saldo_cierre", "first"), orden_cierre_ambiguo=("cantidad_final", lambda s: bool(s.iloc[0] > 1)))
    cierres = cierres.reset_index()
    cierres.mes = cierres.mes.astype(str)
    mensual = mensual.merge(cierres, on=["account_id", "mes"], how="left")
    for columna in ["entradas", "salidas", "intereses", "cargos", "movimientos", "flujo_neto", "saldo_cierre"]:
        mensual[columna] = mensual[columna].astype("Int64")
    mensual.to_parquet(procesado / "mensual_desarrollo.parquet", index=False)
    # El EDA principal usa meses interiores observados. Los huecos se conservan
    # en la serie y bloquean pares de autocorrelación que los atraviesan.
    interior = mensual[mensual.observado & ~mensual.borde].copy()
    medidas = interior.groupby("account_id").flujo_neto.agg(["count", "mean", "median", "std", "min", "max"])
    medidas["mad"] = interior.groupby("account_id").flujo_neto.agg(lambda s: float((s - s.median()).abs().median()))
    medidas["mediana_entradas"] = interior.groupby("account_id").entradas.median()
    medidas["mad_relativa_entrada"] = medidas.mad / medidas.mediana_entradas.replace(0, np.nan)
    medidas.to_csv(procesado / "variacion_por_cuenta.csv")
    acf = autocorrelaciones(mensual)
    acf_resumen = acf.groupby("rezago").correlacion.agg(["count", "median", "mean", "min", "max"])
    acf_resumen.to_csv(salida / "autocorrelacion_resumen.csv")
    cronologia = interior.groupby("mes").agg(cuentas=("account_id", "nunique"),
        mediana_flujo=("flujo_neto", "median"), media_flujo=("flujo_neto", "mean"),
        mediana_entradas=("entradas", "median"), mediana_salidas=("salidas", "median"))
    cronologia.to_csv(salida / "evolucion_mensual.csv")
    # Estacionalidad descriptiva centrada por cuenta, con ponderación igual por
    # cuenta y mes del año. No prueba estacionalidad ni causalidad.
    interior["mes_ano"] = interior.mes.str[-2:].astype(int)
    interior["desviacion"] = interior.flujo_neto - interior.account_id.map(medidas['median'])
    por_cuenta_mes = interior.groupby(["account_id", "mes_ano"]).desviacion.median()
    estacional = por_cuenta_mes.groupby("mes_ano").agg(["count", "median", "mean"])
    estacional.to_csv(salida / "calendario_descriptivo.csv")
    cuentas = leer_cuentas(ORIGEN)
    frecuencia = cuentas[cuentas.account_id.isin(elegibles.index)].frequency.value_counts()
    simbolos = datos.groupby("account_id").k_symbol.agg(set)
    perfiles = {"con_abonos_pension_DUCHOD": int(simbolos.map(lambda s: "DUCHOD" in s).sum()),
                "con_pagos_prestamo_UVER": int(simbolos.map(lambda s: "UVER" in s).sum())}
    validos_mad = medidas.mad_relativa_entrada.dropna()
    resumen = {
        "ejecutado_utc": datetime.now(timezone.utc).isoformat(),
        "alcance": "EDA descriptivo de desarrollo hasta 1997; cohorte seleccionada por cobertura histórica.",
        "unidad_monetaria": "Unidades originales; tablas y Parquet en centavos, gráficos divididos entre 100.",
        "fuentes_sha256": division["fuentes_sha256"],
        "division_sha256": hash_division(),
        "cuentas": len(elegibles), "cuentas_por_grupo": mensual.groupby("grupo").account_id.nunique().to_dict(),
        "filas_mensuales": len(mensual), "meses_observados": int(mensual.observado.sum()),
        "meses_ausentes": int((~mensual.observado).sum()), "meses_interiores_analizados": len(interior),
        "flujos": {"positivos": int(interior.flujo_neto.gt(0).sum()),
                   "negativos": int(interior.flujo_neto.lt(0).sum()), "ceros": int(interior.flujo_neto.eq(0).sum()),
                   "mediana_centavos": float(interior.flujo_neto.median())},
        "variacion": {"mediana_mad_centavos": float(medidas.mad.median()),
                      "cuentas_mad_relativa_entrada_menor_010": int(validos_mad.lt(.1).sum()),
                      "cuentas_con_denominador_positivo": len(validos_mad)},
        "autocorrelacion": json.loads(acf_resumen.to_json(orient="index")),
        "frecuencia_extractos_no_tipo_cliente": {str(k): int(v) for k, v in frecuencia.items()},
        "perfiles_descriptivos_solapables": perfiles,
        "conclusiones": [
            "El panel permite construir un experimento predictivo; el EDA no demuestra que ML mejore las líneas base.",
            "El objetivo propuesto es flujo neto bancario registrado, que mezcla consumo y otras operaciones.",
            "La estacionalidad mostrada es descriptiva y debe contrastarse mediante validación temporal.",
            "La frecuencia de extractos no identifica cuentas asalariadas; DUCHOD y UVER son señales descriptivas.",
            "La elegibilidad prospectiva debe calcularse en cada origen, sin exigir actividad futura.",
        ],
        "limitaciones": ["Contexto histórico checo; no acredita generalización a Colombia.",
            "Los ceros observados se distinguen de los meses ausentes; observar un mes no garantiza integridad.",
            "La selección por historia hasta 1997 se usa solo en EDA; evita trasladarla como filtro futuro al entrenamiento.",
            "VYBER como tipo de salida respaldado por conciliación; el diccionario original omite ese código adicional.",
            "No se entrenaron modelos ni se calcularon métricas predictivas."],
    }
    with (salida / "conclusiones.json").open("w", encoding="utf-8") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False, allow_nan=False)
    graficos = []
    flujo = interior[["flujo_neto"]].astype(float) / 100
    graficos.append(px.histogram(flujo, x="flujo_neto", nbins=100,
        title="Flujo neto mensual registrado · meses interiores", labels={"flujo_neto": "Unidades monetarias originales"}))
    graficos.append(px.histogram(medidas, x="mad_relativa_entrada", nbins=60,
        title="Variación del flujo por cuenta", labels={"mad_relativa_entrada": "MAD del flujo / mediana de entradas"}))
    graficos.append(px.line(cronologia.reset_index().assign(mediana_flujo=lambda x: x.mediana_flujo / 100),
        x="mes", y="mediana_flujo", markers=True, title="Evolución de la mediana mensual · composición de cuentas variable"))
    graficos.append(px.bar(estacional.reset_index().assign(median=lambda x: x['median'] / 100),
        x="mes_ano", y="median", title="Calendario descriptivo · desviación de la mediana de cada cuenta"))
    graficos.append(px.box(acf, x="rezago", y="correlacion", points=False,
        title="Autocorrelación por cuenta · al menos 12 pares válidos"))
    html = ['<!doctype html><html lang="es"><meta charset="utf-8"><title>EDA Berka</title>',
            '<body style="font-family:Arial;background:#FFFBF5;color:#292524;max-width:1200px;margin:32px auto;padding:16px">',
            '<h1>EDA de Berka · desarrollo</h1><p>Cuentas de prueba y 1998 reservados. Valores en unidad original. '
            'Meses ausentes preservados como desconocidos; gráficos principales excluyen bordes. '
            'Resultados descriptivos, pendientes de validación predictiva.</p>']
    for i, fig in enumerate(graficos):
        fig.update_traces(marker_color="#C2410C")
        for traza in fig.data:
            if traza.type == "scatter":
                traza.line.color = "#C2410C"
        etiquetas = {"count": "Cantidad", "mediana_flujo": "Flujo mediano · unidad original",
                     "median": "Desviación · unidad original", "mes_ano": "Mes del año",
                     "correlacion": "Correlación", "rezago": "Rezago en meses", "mes": "Mes"}
        fig.update_xaxes(title_text=etiquetas.get(fig.layout.xaxis.title.text, fig.layout.xaxis.title.text))
        fig.update_yaxes(title_text=etiquetas.get(fig.layout.yaxis.title.text, fig.layout.yaxis.title.text))
        if i in (2, 3, 4):
            fig.update_xaxes(type="category")
        fig.update_layout(template="plotly_white", colorway=["#C2410C", "#B45309", "#57534E"],
                          paper_bgcolor="#FFFBF5", font_color="#292524")
        html.append(pio.to_html(fig, full_html=False, include_plotlyjs=True if i == 0 else False))
    html.append('</body></html>')
    (salida / "informe.html").write_text('\n'.join(html), encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ejecutar()
