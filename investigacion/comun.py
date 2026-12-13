import hashlib
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
ORIGEN = RAIZ / "data/externos/berka"
PROTOCOLO = Path(__file__).resolve().parent / "protocolo"
RUTA_DIVISION = PROTOCOLO / "division_cuentas_v1.json"
RUTA_DIVISION_ANTERIOR = ORIGEN / "division_cuentas_v1.json"
FUENTES = ("account.asc", "trans.asc")
SEMILLA = 2026
CORTE = "1997-12-31"
SENTIDOS = {"PRIJEM": 1, "VYDAJ": -1, "VYBER": -1}


def sha256(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def centavos(serie):
    def convertir(valor):
        try:
            numero = Decimal(str(valor)) * 100
            if not numero.is_finite() or numero != numero.to_integral_value():
                return None
            return int(numero)
        except (ArithmeticError, ValueError):
            return None

    return serie.map(convertir).astype("Int64")


def proporcion(numerador, denominador):
    return float(numerador / denominador) if denominador else None


def mes_corte(corte=CORTE):
    return pd.Period(corte, freq="M")


def cobertura(datos):
    pares = datos[["account_id", "mes"]].drop_duplicates()
    resumen = pares.groupby("account_id").mes.agg(["min", "max", "count"])
    resumen["meses_calendario"] = [b.ordinal - a.ordinal + 1 for a, b in zip(resumen["min"], resumen["max"])]
    resumen["huecos"] = resumen.meses_calendario - resumen["count"]
    resumen["meses_sin_bordes"] = (resumen["count"] - 2).clip(lower=0)
    return resumen


def es_borde(meses, primero, ultimo, corte=CORTE):
    meses = pd.PeriodIndex(meses, freq="M")
    final_incompleto = ultimo < mes_corte(corte)
    return (meses == primero) | ((meses == ultimo) & final_incompleto)


def migrar_division():
    if not RUTA_DIVISION.exists() and RUTA_DIVISION_ANTERIOR.exists():
        PROTOCOLO.mkdir(parents=True, exist_ok=True)
        shutil.copy2(RUTA_DIVISION_ANTERIOR, RUTA_DIVISION)


def hashes_fuentes(origen=ORIGEN):
    faltan = [n for n in FUENTES if not (origen / n).exists()]
    if faltan:
        raise FileNotFoundError(
            f"Faltan {', '.join(faltan)} en {origen}. Usen los .asc originales de Berka, no una exportación a CSV."
        )
    return {n: sha256(origen / n) for n in FUENTES}


def cargar_division(origen=ORIGEN):
    migrar_division()
    if not RUTA_DIVISION.exists():
        raise FileNotFoundError("No existe la división congelada. Ejecuten primero investigacion.viabilidad_berka.")
    division = json.loads(RUTA_DIVISION.read_text(encoding="utf-8"))
    if hashes_fuentes(origen) != division["fuentes_sha256"]:
        raise ValueError("Los archivos de Berka difieren de los usados al congelar la división.")
    return division


def hash_division():
    return sha256(RUTA_DIVISION)


def ids_desarrollo(division):
    return set(division["cuentas"]["entrenamiento"] + division["cuentas"]["validacion"])


def leer_transacciones(origen=ORIGEN):
    crudo = pd.read_csv(origen / "trans.asc", sep=";", dtype=str, keep_default_na=False)
    crudo["account_id"] = crudo.account_id.astype(int)
    return crudo


def leer_cuentas(origen=ORIGEN):
    cuentas = pd.read_csv(origen / "account.asc", sep=";", dtype=str)
    cuentas["account_id"] = cuentas.account_id.astype(int)
    cuentas["fecha_apertura"] = pd.to_datetime(cuentas.date, format="%y%m%d", errors="raise")
    return cuentas


def preparar_transacciones(crudo, ids, corte=CORTE, validar=True):
    datos = crudo[crudo.account_id.isin(ids)].copy()
    datos["fecha"] = pd.to_datetime(datos.date, format="%y%m%d", errors="raise")
    datos = datos[datos.fecha.le(pd.Timestamp(corte))].copy()
    datos["mes"] = datos.fecha.dt.to_period("M")
    datos["monto"] = centavos(datos.amount)
    datos["saldo"] = centavos(datos.balance)
    datos["k_symbol"] = datos.k_symbol.str.strip()
    if validar:
        if datos.monto.isna().any() or datos.monto.lt(0).any():
            raise ValueError("Hay importes inválidos o negativos.")
        desconocidos = sorted(set(datos.type) - set(SENTIDOS))
        if desconocidos:
            raise ValueError(f"Códigos de sentido desconocidos: {desconocidos}")
    return datos


def cargar_desarrollo(origen=ORIGEN, solo_elegibles=False, minimo_meses=24):
    division = cargar_division(origen)
    datos = preparar_transacciones(leer_transacciones(origen), ids_desarrollo(division),
                                   division["corte_temporal_desarrollo"])
    historia = cobertura(datos)
    elegibles = historia[historia.meses_sin_bordes.ge(minimo_meses)]
    if solo_elegibles:
        datos = datos[datos.account_id.isin(elegibles.index)].copy()
    return division, datos, historia, elegibles
