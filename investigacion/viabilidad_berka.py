"""Revisión estructural de viabilidad. No entrena ni explora resultados de prueba.

Ejecutar: python -m investigacion.viabilidad_berka
Las cuentas se separan antes del diagnóstico. El contenido financiero se revisa
solo en desarrollo y hasta 1997-12-31; 1998 queda reservado temporalmente.
"""

from datetime import datetime, timezone
import json

import numpy as np
import pandas as pd

from investigacion.comun import (CORTE, ORIGEN, RAIZ, RUTA_DIVISION, SEMILLA, centavos, cobertura,
                                 hashes_fuentes, migrar_division, proporcion)


def conclusiones_viabilidad(criterios, desconocidos, fechas_invalidas):
    cumplen = [n for n, r in criterios.items() if r["cumple"]]
    fallan = [n for n, r in criterios.items() if not r["cumple"]]
    textos = [f"{len(cumplen)} de {len(criterios)} criterios operativos se cumplen."]
    if fallan:
        detalle = ", ".join(f"{n} ({criterios[n]['observado']:.3f} frente a {criterios[n]['umbral']})" for n in fallan)
        textos.append(f"No se cumplen: {detalle}. Revisarlos antes del EDA completo.")
    if desconocidos:
        textos.append(f"Hay {desconocidos} filas con código de sentido desconocido.")
    if fechas_invalidas:
        textos.append(f"Hay {fechas_invalidas} fechas inválidas en desarrollo.")
    textos += ["Los extremos detectados son candidatos a revisión, no errores demostrados.",
               "La muestra de saldos solo permite conclusiones sobre pares de orden conocido."]
    return textos


def ejecutar():
    origen = ORIGEN
    destino = RAIZ / "reports/viabilidad_berka"
    destino.mkdir(parents=True, exist_ok=True)
    rutas = {nombre: origen / nombre for nombre in ("account.asc", "trans.asc")}
    hashes = hashes_fuentes(origen)
    cuentas = pd.read_csv(rutas["account.asc"], sep=";", dtype=str)
    trans = pd.read_csv(rutas["trans.asc"], sep=";", dtype=str, keep_default_na=False)
    ids = np.array(sorted(cuentas.account_id.astype(int).unique()))
    permutados = np.random.default_rng(SEMILLA).permutation(ids)
    grupos = {"entrenamiento": permutados[:int(len(ids) * .6)].tolist(),
              "validacion": permutados[int(len(ids) * .6):int(len(ids) * .8)].tolist(),
              "prueba": permutados[int(len(ids) * .8):].tolist()}
    division = {"semilla": SEMILLA, "corte_temporal_desarrollo": CORTE,
                "periodo_futuro_reservado": "1998", "cuentas": grupos,
                "fuentes_sha256": hashes}
    migrar_division()
    ruta_division = RUTA_DIVISION
    ruta_division.parent.mkdir(parents=True, exist_ok=True)
    if ruta_division.exists():
        if json.loads(ruta_division.read_text(encoding="utf-8")) != division:
            raise ValueError("La división congelada difiere: revisar fuentes o protocolo.")
    else:
        with ruta_division.open("x", encoding="utf-8") as archivo:
            json.dump(division, archivo, indent=2)

    trans["account_id"] = pd.to_numeric(trans.account_id, errors="raise")
    desarrollo_ids = set(grupos["entrenamiento"] + grupos["validacion"])
    dev = trans[trans.account_id.isin(desarrollo_ids)].copy()
    fechas = pd.to_datetime(dev.date, format="%y%m%d", errors="coerce")
    fechas_invalidas = int(fechas.isna().sum())
    dev["fecha"] = fechas
    dev = dev[dev.fecha.le(pd.Timestamp(CORTE))].copy()
    dev["mes"] = dev.fecha.dt.to_period("M")
    historial = cobertura(dev)
    largas = historial[historial.meses_sin_bordes.ge(24)]
    # Toda la cobertura de prueba se deja sin inspeccionar. El criterio 1000
    # se exige directamente en las 3600 cuentas de desarrollo, más estricto.
    elegibles = set(largas.index)
    datos = dev[dev.account_id.isin(elegibles)].copy()
    datos["monto_centavos"] = centavos(datos.amount)
    datos["saldo_centavos"] = centavos(datos.balance)
    salidas = datos.type.isin(["VYDAJ", "VYBER"])
    entradas = datos.type.eq("PRIJEM")
    desconocidos = ~(entradas | salidas)
    monto_valido = datos.monto_centavos.notna() & datos.monto_centavos.gt(0)
    datos["entrada"] = entradas & monto_valido
    datos["salida"] = salidas & monto_valido
    mensual = datos.groupby(["account_id", "mes"])[["entrada", "salida"]].any()
    ambas = mensual.entrada & mensual.salida
    internos = datos.merge(largas[["min", "max"]], left_on="account_id", right_index=True)
    internos = internos[internos.mes.gt(internos['min']) & internos.mes.lt(internos['max'])]
    mensual_interior = internos.groupby(["account_id", "mes"])[["entrada", "salida"]].any()
    montos = datos.loc[monto_valido, "monto_centavos"]
    q1, q3 = montos.quantile([.25, .75])
    umbral_extremo = q3 + 3 * (q3 - q1)
    extremos = montos.gt(umbral_extremo)
    simbolos = {}
    total_absoluto = int(montos.sum())
    for simbolo in ("UROK", "SANKC. UROK", "SLUZBY"):
        seleccion = datos.k_symbol.eq(simbolo) & monto_valido
        bruto = int(datos.loc[seleccion, "monto_centavos"].sum())
        simbolos[simbolo] = {"filas": int(seleccion.sum()),
                            "fraccion_flujo_bruto": proporcion(bruto, total_absoluto)}

    # Muestra determinista de 20 cuentas, estratificada por meses observados.
    muestra = largas.sort_values(["count", "meses_calendario"]).iloc[
        np.linspace(0, len(largas) - 1, min(20, len(largas)), dtype=int)].index
    conciliacion = []
    for cuenta in muestra:
        filas = datos[datos.account_id.eq(cuenta)].copy()
        filas["trans_id_num"] = pd.to_numeric(filas.trans_id)
        filas = filas.sort_values(["fecha", "trans_id_num"])
        signo = filas.type.map({"PRIJEM": 1, "VYDAJ": -1, "VYBER": -1})
        error = (filas.saldo_centavos.shift() + filas.monto_centavos * signo
                 - filas.saldo_centavos).abs()
        tamanos_dia = filas.groupby("fecha").fecha.transform("size")
        # Ambas fechas deben tener un único movimiento para conocer el orden.
        inequívoco = tamanos_dia.eq(1) & tamanos_dia.shift().eq(1) & error.notna()
        revisados = error[inequívoco]
        conciliacion.append({"pares_orden_no_ambiguo": len(revisados),
                             "exactos": int(revisados.eq(0).sum()),
                             "tolerancia_010": int(revisados.le(10).sum()),
                             "pares_orden_por_id": int(error.notna().sum()),
                             "exactos_orden_por_id": int(error.eq(0).sum())})
    saldo = {k: sum(r[k] for r in conciliacion) for k in conciliacion[0]}
    saldo["cuentas_muestra"] = len(muestra)
    saldo["fraccion_exacta_no_ambigua"] = proporcion(saldo["exactos"], saldo["pares_orden_no_ambiguo"])
    saldo["fraccion_tolerancia_010_no_ambigua"] = proporcion(saldo["tolerancia_010"], saldo["pares_orden_no_ambiguo"])

    criterios = {
        "cuentas_largas": {"umbral": 1000, "observado": len(largas)},
        "continuidad": {"umbral": .95, "observado": proporcion(int(largas.huecos.eq(0).sum()), len(largas))},
        "meses_con_ambos_sentidos": {"umbral": .95, "observado": float(ambas.mean())},
        "montos_validos": {"umbral": .999, "observado": float(monto_valido.mean())},
        "saldo_exacto": {"umbral": .99, "observado": saldo["fraccion_exacta_no_ambigua"]},
        "flujo_ajeno_intereses_multas": {"umbral": .95, "observado": 1 - sum(simbolos[k]["fraccion_flujo_bruto"] for k in ("UROK", "SANKC. UROK"))},
    }
    for regla in criterios.values():
        regla["cumple"] = regla["observado"] is not None and regla["observado"] >= regla["umbral"]
    resultado = {
        "ejecutado_utc": datetime.now(timezone.utc).isoformat(),
        "alcance": "Viabilidad únicamente; contenido de prueba y de 1998 reservado.",
        "fuentes_sha256": hashes, "semilla": SEMILLA,
        "cuentas_por_grupo": {k: len(v) for k, v in grupos.items()},
        "corte_desarrollo": CORTE, "cuentas_desarrollo_con_movimientos": len(historial),
        "cuentas_24_meses_observados": int(historial['count'].ge(24).sum()),
        "cuentas_24_meses_excluyendo_bordes": len(largas),
        "fechas_invalidas_desarrollo_antes_filtro": fechas_invalidas,
        "meses_cuenta_elegibles": len(mensual),
        "meses_ambos_sentidos": int(ambas.sum()),
        "meses_solo_entrada": int((mensual.entrada & ~mensual.salida).sum()),
        "meses_solo_salida": int((~mensual.entrada & mensual.salida).sum()),
        "ambos_sentidos_sensibilidad_sin_bordes": {
            "meses": len(mensual_interior),
            "fraccion": float((mensual_interior.entrada & mensual_interior.salida).mean())},
        "meses_sin_huecos_cuentas_elegibles": int(largas.huecos.eq(0).sum()),
        "tipos": {str(k): int(v) for k, v in datos.type.value_counts().items()},
        "tipos_desconocidos": int(desconocidos.sum()),
        "montos": {"filas": len(datos), "invalidos_o_no_positivos": int((~monto_valido).sum()),
                   "invalidos": int(datos.monto_centavos.isna().sum()),
                   "ceros": int(datos.monto_centavos.eq(0).sum()),
                   "negativos": int(datos.monto_centavos.lt(0).sum()),
                   "extremos_regla_q3_mas_3iqr": int(extremos.sum()),
                   "fraccion_extremos": float(extremos.mean()),
                   "interpretacion": "Los extremos se conservan y requieren explicación en EDA."},
        "simbolos": simbolos, "conciliacion_saldo": saldo,
        "criterios": criterios,
        "decision": "seguir_eda" if all(r["cumple"] for r in criterios.values()) and not desconocidos.any() and not fechas_invalidas else "revisar_condiciones",
        "conclusiones": conclusiones_viabilidad(criterios, int(desconocidos.sum()), fechas_invalidas),
        "limitaciones": [
            "Umbrales operativos propuestos para este diagnóstico, no estándares estadísticos.",
            "PRIJEM es entrada; VYDAJ y VYBER se tratan como salida, pendientes de contrastar con diccionario original.",
            "Entradas y salidas no identifican por sí solas ingreso, consumo o ahorro personal.",
            "Saldo solo examina pares sin ambigüedad de orden en 20 cuentas; no es auditoría completa.",
            "Excluir bordes es sensibilidad conservadora; observar un mes no prueba cobertura completa.",
            "La separación de cuentas se congeló; los orígenes temporales de entrenamiento se definirán antes del modelado.",
        ],
    }
    assert hashes_fuentes(origen) == hashes
    with (destino / "resultado.json").open("w", encoding="utf-8") as archivo:
        json.dump(resultado, archivo, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps(resultado, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    ejecutar()
