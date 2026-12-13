"""Ejemplos mensuales con atributos disponibles antes del mes objetivo.

Ejecutar: python -B -m investigacion.ejemplos
El constructor considera todas las cuentas de desarrollo de la división congelada,
sin usar la cohorte retrospectiva seleccionada para el EDA.
"""

from datetime import datetime, timezone
import json
import platform

import numpy as np
import pandas as pd
import pyarrow

from investigacion.comun import (ORIGEN, RAIZ, RUTA_DIVISION, cargar_division, hash_division, hashes_fuentes,
                                 ids_desarrollo, leer_cuentas, leer_transacciones, preparar_transacciones, sha256)
from investigacion.eda_berka import serie_mensual


REZAGOS = (1, 2, 3, 6, 12)
HORIZONTES = (3, 6)
CODIGO = ["investigacion/comun.py", "investigacion/ejemplos.py", "investigacion/eda_berka.py",
          "investigacion/viabilidad_berka.py", "docs/metodologia.md"]
VENTANAS = (3, 6, 12)
SERIES = ("flujo_neto", "entradas", "salidas", "movimientos", "intereses", "cargos")
ATRIBUTOS = ([f"{serie}_lag_{lag}" for serie in SERIES for lag in REZAGOS]
             + [f"{serie}_{medida}_{ventana}" for serie in SERIES
                for ventana in VENTANAS for medida in ("media", "mediana")]
             + ["mes_objetivo_seno", "mes_objetivo_coseno", "antiguedad_meses"])


def construir(panel, cuentas, inicio, fin):
    """Devuelve candidatos, incluidos los no elegibles y objetivos desconocidos.

    El mes de apertura se excluye conservadoramente de las 24 observaciones
    requeridas. La elegibilidad no depende de la presencia del objetivo.
    """
    if panel.duplicated(["account_id", "mes"]).any():
        raise ValueError("El panel contiene meses duplicados por cuenta.")
    if cuentas.account_id.duplicated().any():
        raise ValueError("Hay cuentas duplicadas.")
    inicio, fin = pd.Period(inicio, freq="M"), pd.Period(fin, freq="M")
    if inicio > fin:
        raise ValueError("Rango temporal inválido.")
    grupos = {cuenta: grupo for cuenta, grupo in panel.groupby("account_id")}
    partes = []
    for cuenta in cuentas.itertuples(index=False):
        apertura = pd.Period(cuenta.fecha_apertura, freq="M")
        if apertura + 1 > fin:
            continue
        calendario = pd.period_range(apertura + 1, fin, freq="M")
        grupo = grupos.get(cuenta.account_id, panel.iloc[:0]).copy()
        grupo.index = pd.PeriodIndex(grupo.mes, freq="M")
        grupo = grupo.reindex(calendario)
        observado = grupo.observado.astype("boolean").fillna(False).astype(bool)
        conocidas = grupo[list(SERIES)].notna().all(axis=1) & observado
        datos = grupo[list(SERIES)].astype(float).where(conocidas, np.nan)
        columnas = {}
        for serie in SERIES:
            for lag in REZAGOS:
                columnas[f"{serie}_lag_{lag}"] = datos[serie].shift(lag)
            pasado = datos[serie].shift(1)
            for ventana in VENTANAS:
                columnas[f"{serie}_media_{ventana}"] = pasado.rolling(ventana).mean()
                columnas[f"{serie}_mediana_{ventana}"] = pasado.rolling(ventana).median()
        tabla = pd.DataFrame(columnas, index=calendario)
        tabla["mes_objetivo_seno"] = np.sin(2 * np.pi * calendario.month / 12)
        tabla["mes_objetivo_coseno"] = np.cos(2 * np.pi * calendario.month / 12)
        tabla["antiguedad_meses"] = [mes.ordinal - 1 - apertura.ordinal for mes in calendario]
        historia = conocidas.astype(int).shift(1).rolling(24, min_periods=24).sum()
        tabla["historia_24_observada"] = historia.eq(24)
        tabla["meses_observados_ventana_24"] = historia.astype("Int64")
        tabla["escala_mase_24"] = datos["flujo_neto"].shift(1).diff().abs().rolling(23, min_periods=23).mean()
        tabla["etiqueta_disponible"] = conocidas
        tabla["objetivo_flujo_centavos"] = grupo.flujo_neto.where(conocidas).astype("Int64")
        flujo = datos["flujo_neto"]
        for h in HORIZONTES:
            futuro = pd.concat([flujo.shift(-k) for k in range(h)], axis=1)
            tabla[f"objetivo_acumulado_{h}_centavos"] = futuro.sum(axis=1, min_count=h).astype("Int64")
            pasado_estacional = pd.concat([flujo.shift(12 - k) for k in range(h)], axis=1)
            tabla[f"base_estacional_{h}_centavos"] = pasado_estacional.sum(axis=1, min_count=h).astype("Int64")
        tabla["motivo"] = "historia_insuficiente"
        suficiente = tabla.antiguedad_meses.ge(24)
        tabla.loc[suficiente, "motivo"] = "hueco_o_valor_desconocido_en_pasado"
        tabla.loc[tabla.historia_24_observada, "motivo"] = "objetivo_no_observado"
        tabla.loc[tabla.historia_24_observada & tabla.etiqueta_disponible, "motivo"] = "utilizable"
        tabla["account_id"] = cuenta.account_id
        tabla["mes_objetivo"] = calendario.astype(str)
        tabla["mes_origen"] = (calendario - 1).astype(str)
        tabla["inicio_ventana_24"] = (calendario - 24).astype(str)
        partes.append(tabla.loc[calendario >= inicio].reset_index(drop=True))
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()


def ejecutar():
    faltantes = [n for n in CODIGO if not (RAIZ / n).exists()]
    if faltantes:
        raise FileNotFoundError(f"Faltan archivos del protocolo: {', '.join(faltantes)}")
    division = cargar_division()
    desarrollo = ids_desarrollo(division)
    cuentas = leer_cuentas(ORIGEN)
    cuentas = cuentas[cuentas.account_id.isin(desarrollo)].copy()
    datos = preparar_transacciones(leer_transacciones(ORIGEN), desarrollo, division["corte_temporal_desarrollo"])
    panel = serie_mensual(datos, division["corte_temporal_desarrollo"])
    ahora = datetime.now(timezone.utc)
    destino = RAIZ / "data/processed/berka" / ahora.strftime("ejemplos_%Y%m%dT%H%M%S%fZ")
    destino.mkdir(parents=True, exist_ok=False)
    resumen = {}
    conteos = []
    artefactos = {}
    especificaciones = {"entrenamiento": ("1993-01", "1996-12"),
                        "validacion": ("1997-01", "1997-12")}
    for grupo, (inicio, fin) in especificaciones.items():
        ids = set(division["cuentas"][grupo])
        candidatos = construir(panel[panel.account_id.isin(ids)],
                              cuentas[cuentas.account_id.isin(ids)], inicio, fin)
        utilizables = candidatos[candidatos.motivo.eq("utilizable")].copy()
        pendientes = candidatos[candidatos.historia_24_observada & ~candidatos.etiqueta_disponible].copy()
        assert set(candidatos.account_id).isdisjoint(division["cuentas"]["prueba"])
        assert utilizables[ATRIBUTOS].notna().all().all()
        assert (utilizables.mes_origen < utilizables.mes_objetivo).all()
        assert utilizables.mes_objetivo.le(fin).all()
        archivo = destino / f"{grupo}.parquet"
        utilizables.to_parquet(archivo, index=False)
        pendientes.to_parquet(destino / f"{grupo}_sin_etiqueta.parquet", index=False)
        artefactos[grupo] = {"ruta": str(archivo.relative_to(RAIZ)), "sha256": sha256(archivo)}
        tabla_conteos = candidatos.groupby(["mes_objetivo", "motivo"]).size().rename("ejemplos").reset_index()
        tabla_conteos["grupo"] = grupo
        conteos.append(tabla_conteos)
        resumen[grupo] = {
            "cuentas_asignadas": len(ids), "cuentas_con_candidatos": candidatos.account_id.nunique(),
            "cuentas_sin_candidatos_por_fecha_apertura": len(ids) - candidatos.account_id.nunique(),
            "cuentas_utilizables": utilizables.account_id.nunique(), "candidatos": len(candidatos),
            "ejemplos_utilizables": len(utilizables), "historia_suficiente_sin_etiqueta": len(pendientes),
            "motivos": {str(k): int(v) for k, v in candidatos.motivo.value_counts().items()},
            "primer_objetivo_utilizable": utilizables.mes_objetivo.min() if len(utilizables) else None,
            "ultimo_objetivo_utilizable": utilizables.mes_objetivo.max() if len(utilizables) else None,
            "ejemplos_por_cuenta": {"min": int(utilizables.groupby("account_id").size().min()),
                                      "mediana": float(utilizables.groupby("account_id").size().median()),
                                      "max": int(utilizables.groupby("account_id").size().max())} if len(utilizables) else None,
        }
    informe = RAIZ / "reports/ejemplos_berka"
    informe.mkdir(parents=True, exist_ok=True)
    pd.concat(conteos, ignore_index=True).to_csv(informe / "conteos_por_mes.csv", index=False)
    manifiesto = {
        "ejecutado_utc": ahora.isoformat(), "version_protocolo": "ejemplos_v1",
        "fuentes_sha256": division["fuentes_sha256"],
        "division_ruta": str(RUTA_DIVISION.relative_to(RAIZ)),
        "division_sha256": hash_division(),
        "codigo_sha256": {n: sha256(RAIZ / n) for n in CODIGO},
        "versiones": {"python": platform.python_version(), "pandas": pd.__version__, "pyarrow": pyarrow.__version__},
        "objetivo": "flujo neto bancario registrado del mes siguiente, en centavos de unidad original",
        "objetivos_acumulados": {str(h): f"suma del flujo neto de los {h} meses desde el mes objetivo, solo si todos son observados y no pasan del fin de la partición" for h in HORIZONTES},
        "atributos": ATRIBUTOS, "n_atributos": len(ATRIBUTOS), "artefactos": artefactos,
        "particiones": resumen,
        "reglas": ["24 meses consecutivos anteriores observados; mes de apertura excluido conservadoramente.",
                   "Elegibilidad solo por historia; ausencia de etiqueta se registra aparte.",
                   "No se exige actividad posterior ni se utiliza el filtro retrospectivo de 1764 cuentas.",
                   "Todos los rezagos se expresan respecto al mes objetivo: lag 1 es el mes de origen.",
                   "Se omiten saldos y grupos inferidos retrospectivamente.",
                   "ID, fechas, etiqueta, estado y cobertura son metadatos; el modelo recibirá solo atributos.",
                   "Modelo y transformaciones se ajustarán exclusivamente con entrenamiento."],
        "limitaciones": ["Un mes observado no garantiza integridad del extracto.",
                         "El requisito de 24 meses continuos excluye cuentas nuevas o con huecos.",
                         "Los meses de objetivo ausente no permiten medir error; se informa su número.",
                         "Los datos de Berka no prueban aplicabilidad a Colombia."],
        "conclusiones": [
            f"Hay {resumen['entrenamiento']['ejemplos_utilizables']} ejemplos en {resumen['entrenamiento']['cuentas_utilizables']} cuentas para ajuste "
            f"y {resumen['validacion']['ejemplos_utilizables']} ejemplos en {resumen['validacion']['cuentas_utilizables']} cuentas para validación.",
            "Los recuentos justifican iniciar líneas base y modelos tabulares sencillos; la mejora requiere evaluación.",
            "Las cuentas de prueba y los objetivos de 1998 permanecen reservados."]}
    assert hashes_fuentes(ORIGEN) == division["fuentes_sha256"]
    for ruta in (destino / "manifest.json", informe / "manifest.json"):
        with ruta.open("w", encoding="utf-8") as archivo:
            json.dump(manifiesto, archivo, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps({"atributos": len(ATRIBUTOS), "particiones": resumen,
                      "manifiesto": str(informe / "manifest.json")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ejecutar()
