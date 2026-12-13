"""Revisión estructural TTRS/MoneyData; no ajusta modelos ni cambia Berka.

Requiere los archivos descargados y sus manifiestos en data/externos/.
Ejecutar: python -B -m investigacion.comparar_fuentes
"""

import hashlib
import json
from datetime import datetime, timezone
from collections import Counter

import pandas as pd

from investigacion.viabilidad_berka import RAIZ, centavos


def ejecutar():
    externos = RAIZ / "data/externos"
    partes = []
    tipos = Counter()
    filas = negativos = ceros = faltantes = 0
    minimo_fecha = maximo_fecha = None
    ttrs = externos / "ttrs/ttrs.csv.gz"
    manifiestos = {}
    for nombre, archivo in [("ttrs", ttrs), ("moneydata", externos / "moneydata/moneyvis_data.csv")]:
        manifiestos[nombre] = json.loads((archivo.parent / "descarga_manifest.json").read_text())
        assert hashlib.sha256(archivo.read_bytes()).hexdigest() == manifiestos[nombre]["sha256"]
    columnas_ttrs = pd.read_csv(ttrs, nrows=0).columns.tolist()
    for bloque in pd.read_csv(ttrs, chunksize=500000,
                             usecols=["party_rk", "transaction_dttm", "transaction_type_desc", "transaction_amt"]):
        fechas = pd.to_datetime(bloque.transaction_dttm, errors="raise")
        minimo_fecha = fechas.min() if minimo_fecha is None else min(minimo_fecha, fechas.min())
        maximo_fecha = fechas.max() if maximo_fecha is None else max(maximo_fecha, fechas.max())
        bloque["mes"] = fechas.dt.to_period("M")
        partes.append(bloque.groupby(["party_rk", "mes"]).size().rename("n"))
        tipos.update({str(k): int(v) for k, v in bloque.transaction_type_desc.value_counts().items()})
        monto = pd.to_numeric(bloque.transaction_amt, errors="coerce")
        filas += len(bloque)
        negativos += int(monto.lt(0).sum())
        ceros += int(monto.eq(0).sum())
        faltantes += int(monto.isna().sum())
    mensual = pd.concat(partes).groupby(level=[0, 1]).sum().reset_index()
    cobertura = mensual.groupby("party_rk").mes.agg(["min", "max", "count"])
    cobertura["huecos"] = [b.ordinal - a.ordinal + 1 - n for a, b, n in
                           zip(cobertura['min'], cobertura['max'], cobertura['count'])]
    # Ventanas estructurales de seis meses pasados + mes objetivo observado.
    # Son un máximo descriptivo, no una selección de entrenamiento/prueba.
    ventanas6 = 0
    for _, grupo in mensual.groupby("party_rk"):
        indices = grupo.mes.sort_values()
        calendario = pd.period_range(indices.min(), indices.max(), freq="M")
        conocidos = pd.Series(calendario.isin(indices), index=calendario)
        ventanas6 += int(conocidos.astype(int).rolling(7, min_periods=7).sum().eq(7).sum())

    money_path = externos / "moneydata/moneyvis_data.csv"
    money = pd.read_csv(money_path, dtype=str)
    fechas = pd.to_datetime(money["Transaction Date"], dayfirst=True, errors="raise")
    money["mes"] = fechas.dt.to_period("M")
    debito = centavos(money["Debit Amount"].fillna("0"))
    credito = centavos(money["Credit Amount"].fillna("0"))
    balance = centavos(money.Balance)
    meses_money = money.groupby("mes").size()
    sentidos = pd.DataFrame({"mes": money.mes, "debito": debito.gt(0), "credito": credito.gt(0)})
    ambos = sentidos.groupby("mes")[["debito", "credito"]].any().all(axis=1)
    descripciones = money["Transaction Description"].fillna("").str.strip()
    # CSV en orden inverso. El saldo posterior de una fila debe derivarse del
    # saldo de la siguiente fila del archivo, aplicando el movimiento actual.
    descendente = fechas.is_monotonic_decreasing
    error = (balance.shift(-1) + credito - debito - balance).abs() if descendente else pd.Series(dtype=float)
    evaluables = error.dropna()
    resultado = {
        "ejecutado_utc": datetime.now(timezone.utc).isoformat(), "alcance": "Revisión estructural sin entrenamiento",
        "fuentes": manifiestos,
        "ttrs": {"filas": filas, "usuarios": len(cobertura), "columnas": columnas_ttrs,
                 "fecha_min": str(minimo_fecha.date()), "fecha_max": str(maximo_fecha.date()),
                 "meses_globales": mensual.mes.nunique(), "meses_usuario_observados": len(mensual),
                 "usuarios_24_meses": int(cobertura['count'].ge(24).sum()),
                 "usuarios_12_meses": int(cobertura['count'].ge(12).sum()),
                 "usuarios_7_meses": int(cobertura['count'].ge(7).sum()),
                 "usuarios_sin_huecos_interiores": int(cobertura.huecos.eq(0).sum()),
                 "ventanas_6_meses_mas_objetivo": ventanas6,
                 "meses_por_usuario": {"min": int(cobertura['count'].min()),
                                        "mediana": float(cobertura['count'].median()), "max": int(cobertura['count'].max())},
                 "tipos_codificados": dict(tipos), "montos_negativos": negativos,
                 "montos_cero": ceros, "montos_invalidos": faltantes,
                 "moneda_y_sentido_verificados": False,
                 "licencia_declarada": "CC BY-NC-SA 4.0",
                 "limitaciones": ["Sin descripción libre, saldo ni campo de moneda.",
                                  "Tipo y categoría codificados; no se ha recuperado un diccionario semántico.",
                                  "Los importes positivos no prueban que todas las filas sean gastos.",
                                  "No permite el protocolo actual de 24 meses previos."]},
        "moneydata": {"fuente_archivo": "Repositorio MoneyVis de los autores; identidad con Mendeley no comprobada",
                      "filas": len(money), "cuentas_distintas": money['Account Number'].nunique(),
                      "columnas": money.columns.drop('mes').tolist(),
                      "fecha_min": str(fechas.min().date()), "fecha_max": str(fechas.max().date()),
                      "meses_observados": len(meses_money),
                      "meses_ausentes_interiores": meses_money.index.max().ordinal - meses_money.index.min().ordinal + 1 - len(meses_money),
                      "meses_con_debitos_y_creditos": int(ambos.sum()),
                      "descripciones_distintas": descripciones.nunique(),
                      "descripciones_vacias": int(descripciones.eq('').sum()),
                      "tipo_faltante": int(money['Transaction Type'].isna().sum()),
                      "filas_sin_importe_en_ambos_lados": int((debito.eq(0) & credito.eq(0)).sum()),
                      "filas_con_importe_en_ambos_lados": int((debito.gt(0) & credito.gt(0)).sum()),
                      "importes_invalidos": int((debito.isna() | credito.isna() | balance.isna()).sum()),
                      "orden_fechas_descendente": descendente,
                      "conciliacion_orden_archivo": {"pares": len(evaluables), "exactos": int(evaluables.eq(0).sum()),
                                                     "tolerancia_001": int(evaluables.le(1).sum())},
                      "licencia_deposito_mendeley": "CC BY 4.0",
                      "limitaciones": ["Una cuenta no permite evaluar generalización a usuarios nuevos.",
                                       "El paper advierte contabilización de fines de semana en lunes.",
                                       "Las etiquetas de categoría derivadas de reglas necesitan revisión humana.",
                                       "No trasladar importes entre datasets o monedas sin verificación."]},
        "decision": {"prediccion_multiusuario": "TTRS es el candidato de mayor escala, condicionado al diccionario de tipos y escala monetaria.",
                     "flujo_neto_y_metas": "MoneyData es más interpretable, pero solo permite un estudio temporal individual.",
                     "protocolo_actual_berka": "Ninguno sustituye directamente la validación multiusuario con 24 meses de pasado.",
                     "recomendacion": "Usar MoneyData como caso real complementario y verificar semántica TTRS antes de cambiar el objetivo principal."}}
    salida = RAIZ / "reports/comparacion_fuentes"
    salida.mkdir(parents=True, exist_ok=True)
    with (salida / "ttrs_moneydata.json").open("w", encoding="utf-8") as f:
        json.dump(resultado, f, indent=2, ensure_ascii=False, allow_nan=False)
    print(json.dumps({"ttrs": resultado['ttrs'], "moneydata": resultado['moneydata'], "decision": resultado['decision']},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ejecutar()
