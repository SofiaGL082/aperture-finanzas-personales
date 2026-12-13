"""Seguimiento acotado de meses unilaterales, sin acceder al conjunto de prueba.

Ejecutar: python -B -m investigacion.revisar_meses_unilaterales
Conserva el diagnóstico inicial y escribe seguimiento_meses.json por separado.
"""

import json
from datetime import datetime, timezone


from investigacion.comun import RAIZ, cargar_desarrollo, es_borde, hash_division, proporcion


def resumir_meses(datos):
    """Clasifica por movimientos positivos; los ceros se contabilizan aparte."""
    tabla = datos.copy()
    tabla["entrada"] = tabla.type.eq("PRIJEM") & tabla.monto.gt(0)
    tabla["salida"] = tabla.type.isin(["VYDAJ", "VYBER"]) & tabla.monto.gt(0)
    tabla["entrada_no_interes"] = tabla.entrada & tabla.k_symbol.ne("UROK")
    tabla["salida_no_cargo"] = tabla.salida & ~tabla.k_symbol.isin(["SLUZBY", "SANKC. UROK"])
    mensual = tabla.groupby(["account_id", "mes"])[
        ["entrada", "salida", "entrada_no_interes", "salida_no_cargo"]].any()
    mensual["clase"] = "sin_monto_positivo"
    mensual.loc[mensual.entrada & mensual.salida, "clase"] = "ambos"
    mensual.loc[mensual.entrada & ~mensual.salida, "clase"] = "solo_entrada"
    mensual.loc[~mensual.entrada & mensual.salida, "clase"] = "solo_salida"
    return mensual


def verificar_cadena(filas, entrada):
    """En un mes de un solo sentido los saldos son monótonos salvo redondeo.

    Reconstruye orden por saldo, no por ID. Solo contrasta transiciones internas,
    sin deducir que un mes sin movimientos tenga saldo o flujo conocidos.
    """
    orden = filas.sort_values("saldo", ascending=entrada)
    signo = 1 if entrada else -1
    errores = (orden.saldo.shift() + signo * orden.monto - orden.saldo).abs().dropna()
    return {"pares": len(errores), "exactos": int(errores.eq(0).sum()),
            "tolerancia_010": int(errores.le(10).sum())}


def ejecutar():
    division, datos, _, elegibles = cargar_desarrollo(solo_elegibles=True)
    corte = division["corte_temporal_desarrollo"]
    mensual = resumir_meses(datos)
    mensual = mensual.join(elegibles[["min", "max"]], on="account_id")
    periodos = mensual.index.get_level_values("mes")
    mensual["borde"] = [bool(es_borde([p], a, b, corte)[0]) for p, a, b in zip(periodos, mensual["min"], mensual["max"])]
    datos = datos.merge(mensual[["clase", "borde"]], left_on=["account_id", "mes"], right_index=True)
    positivos = datos[datos.monto.gt(0) & datos.saldo.notna()].copy()

    # El cierre anterior solo se conoce sin ambigüedad cuando la última fecha
    # de ese mes tiene exactamente un movimiento.
    fecha_final = positivos.groupby(["account_id", "mes"]).fecha.transform("max")
    finales = positivos[positivos.fecha.eq(fecha_final)]
    tamano_final = finales.groupby(["account_id", "mes"]).fecha.transform("size")
    cierres = finales[tamano_final.eq(1)].set_index(["account_id", "mes"]).saldo.to_dict()

    resultados = {}
    for clase in ("solo_entrada", "solo_salida"):
        meses = mensual[mensual.clase.eq(clase)]
        filas = positivos[positivos.clase.eq(clase)]
        entradas = clase == "solo_entrada"
        cadena = {"pares": 0, "exactos": 0, "tolerancia_010": 0}
        frontera = {"meses_con_cierre_previo_conocido": 0, "exactos": 0,
                    "tolerancia_010": 0, "errores_mayores_010": 0}
        for (cuenta, mes), grupo in filas.groupby(["account_id", "mes"]):
            control = verificar_cadena(grupo, entradas)
            for clave, valor in control.items():
                cadena[clave] += valor
            previo = cierres.get((cuenta, mes - 1))
            if previo is not None:
                primer = grupo.sort_values("saldo", ascending=entradas).iloc[0]
                apertura = int(primer.saldo) - (1 if entradas else -1) * int(primer.monto)
                error = abs(apertura - int(previo))
                frontera["meses_con_cierre_previo_conocido"] += 1
                frontera["exactos"] += int(error == 0)
                frontera["tolerancia_010"] += int(error <= 10)
                frontera["errores_mayores_010"] += int(error > 10)
        cadena["fraccion_tolerancia_010"] = proporcion(cadena["tolerancia_010"], cadena["pares"])
        frontera["fraccion_tolerancia_010"] = proporcion(
            frontera["tolerancia_010"], frontera["meses_con_cierre_previo_conocido"])
        resultados[clase] = {
            "meses": len(meses), "cuentas": meses.index.get_level_values("account_id").nunique(),
            "meses_borde": int(meses.borde.sum()), "meses_interiores": int((~meses.borde).sum()),
            "meses_solo_intereses": int((~meses.entrada_no_interes).sum()) if entradas else 0,
            "meses_solo_cargos_multas": int((~meses.salida_no_cargo).sum()) if not entradas else 0,
            "operaciones_filas": {str(k): int(v) for k, v in filas.operation.value_counts().items()},
            "simbolos_filas": {str(k): int(v) for k, v in filas.k_symbol.value_counts().items()},
            "consistencia_interna": cadena, "continuidad_saldo_mes_previo": frontera,
        }
    # Una cohorte alternativa exige continuidad y >95% de meses interiores con
    # ambos sentidos. Es sensibilidad descriptiva, nunca filtro por el futuro
    # para seleccionar ejemplos de entrenamiento.
    interiores = mensual[~mensual.borde].copy()
    tasas = interiores.clase.eq("ambos").groupby(level="account_id").mean()
    continuas = elegibles.index[elegibles.huecos.eq(0)]
    alternativas = tasas[tasas.ge(.95)].index.intersection(continuas)
    orden = positivos.sort_values(["account_id", "fecha", "trans_id"])
    cantidad_dia = orden.groupby(["account_id", "fecha"]).fecha.transform("size")
    evaluables = (orden.type.eq("VYBER") & cantidad_dia.eq(1)
                  & cantidad_dia.shift().eq(1)
                  & orden.account_id.eq(orden.account_id.shift()))
    saldo_anterior = orden.saldo.shift()
    error_salida = (saldo_anterior - orden.monto - orden.saldo).abs()[evaluables]
    error_entrada = (saldo_anterior + orden.monto - orden.saldo).abs()[evaluables]
    evidencia_vyber = {"filas": int(datos.type.eq("VYBER").sum()),
                       "pares_orden_conocido": len(error_salida),
                       "concuerdan_salida_tolerancia_010": int(error_salida.le(10).sum()),
                       "concuerdan_entrada_tolerancia_010": int(error_entrada.le(10).sum())}
    documento = {
        "ejecutado_utc": datetime.now(timezone.utc).isoformat(),
        "division_sha256": hash_division(),
        "fuentes_sha256": division["fuentes_sha256"],
        "alcance": "Cuentas de desarrollo elegibles, hasta 1997-12-31. Prueba y 1998 reservados.",
        "cuentas_elegibles": len(elegibles), "meses_observados": len(mensual),
        "detalle": resultados,
        "cohorte_sensibilidad_continua_95pct_ambos_interiores": len(alternativas),
        "evidencia_codigo_adicional_vyber": evidencia_vyber,
        "reglas_propuestas": [
            "Mantener meses con actividad unilateral; cero registrado en un sentido no implica dato faltante.",
            "Distinguir meses con solo intereses o cargos de actividad con depósitos, transferencias o retiros.",
            "Conservar huecos completos como desconocidos y ventanas que los atraviesan como no utilizables hasta revisión.",
            "Revisar discrepancias de saldo y códigos antes de establecer exclusiones.",
            "Medir cobertura y elegibilidad con información disponible en cada origen predictivo.",
            "La variable candidata es flujo neto bancario registrado; depósitos no prueban salario ni retiros consumo.",
        ],
        "diccionario": {
            "fuente": "https://github.com/jlacko/berka-dataset/blob/master/Financial%20Data%20description.pdf",
            "PRIJEM": "abono", "VYDAJ": "cargo",
            "VYBER_tipo": "Código adicional observado, no definido como type en el diccionario; provisionalmente salida.",
            "VYBER_operacion": "retiro de efectivo", "VKLAD": "depósito de efectivo",
            "UROK": "interés abonado", "DUCHOD": "pensión", "SLUZBY": "cargo por extracto",
        },
        "decision": "seguir_eda_con_condiciones",
        "conclusiones": [
            "Hay suficientes cuentas y meses para seguir con el EDA completo en desarrollo.",
            "Los meses unilaterales presentan depósitos, transferencias y retiros, además de intereses y cargos.",
            "Los contrastes de saldo evaluables son compatibles con actividad unilateral registrada.",
            "El umbral de ambos sentidos es una heurística de actividad, no prueba de integridad del dato.",
            "Conservar la cohorte amplia y mostrar la cohorte estricta solo como sensibilidad.",
        ],
        "limitaciones": [
            "La consistencia de saldo no demuestra ausencia de transacciones omitidas que se compensen.",
            "La reconstrucción monótona solo aplica a meses de un único sentido positivo.",
            "La tolerancia de 0.10 es diagnóstica; también se informa igualdad exacta.",
            "Criterio original de 95% agregado conservado en resultado.json; una sensibilidad no lo reemplaza.",
        ],
    }
    ruta = RAIZ / "reports/viabilidad_berka/seguimiento_meses.json"
    with ruta.open("w", encoding="utf-8") as archivo:
        json.dump(documento, archivo, ensure_ascii=False, indent=2)
    print(json.dumps(documento, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ejecutar()
