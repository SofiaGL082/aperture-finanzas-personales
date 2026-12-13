"""Comparación controlada de representaciones, sin abrir prueba ni 1998.

Ejecutar: python -B -m investigacion.normalizacion
"""

import json
import platform
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import sklearn

from investigacion.comun import RAIZ, cargar_division, hash_division, sha256
from investigacion.modelos import (
    FIN_ENTRENAMIENTO, FIN_VALIDACION, HORIZONTES, REJILLA_HGB, REJILLA_RIDGE,
    bootstrap_por_cuenta, crear_modelo, division_interna, ejemplos_horizonte,
    metricas, predicciones_base, ultimo_mes_objetivo,
)

SERIES_MONETARIAS = ("flujo_neto", "entradas", "salidas", "intereses", "cargos")


def escala_ingresos(df):
    escala = df.entradas_mediana_12.to_numpy(float)
    return np.where(np.isfinite(escala) & (escala > 0), escala, np.nan)


def representar(df, atributos, proporcion):
    """La escala depende solo de las entradas de los 12 meses previos."""
    x = df[atributos].astype(float).copy()
    if proporcion:
        escala = escala_ingresos(df)
        if not np.isfinite(escala).all():
            raise ValueError("Escala de ingresos ausente, no finita o no positiva.")
        monetarias = [c for c in atributos if c.startswith(tuple(s + "_" for s in SERIES_MONETARIAS))]
        x.loc[:, monetarias] = x[monetarias].div(escala, axis=0)
    return x


def ajustar_predecir(tipo, parametros, tr, va, atributos, proporcion):
    escala_tr = escala_ingresos(tr) if proporcion else np.ones(len(tr))
    escala_va = escala_ingresos(va) if proporcion else np.ones(len(va))
    modelo = crear_modelo(tipo, parametros)
    modelo.fit(representar(tr, atributos, proporcion), tr.y.to_numpy(float) / escala_tr)
    return modelo.predict(representar(va, atributos, proporcion)) * escala_va


def mae_macro(cuentas, errores):
    return float(pd.DataFrame({"cuenta": np.asarray(cuentas), "ae": errores}).groupby("cuenta").ae.mean().mean())


def cargar_ejemplos():
    division = cargar_division()
    manifiesto = json.loads((RAIZ / "reports/ejemplos_berka/manifest.json").read_text(encoding="utf-8"))
    if manifiesto["division_sha256"] != hash_division():
        raise ValueError("La división de los ejemplos no coincide.")
    datos = {}
    for grupo, fin in (("entrenamiento", FIN_ENTRENAMIENTO), ("validacion", FIN_VALIDACION)):
        artefacto = manifiesto["artefactos"][grupo]
        ruta = RAIZ / artefacto["ruta"]
        if sha256(ruta) != artefacto["sha256"]:
            raise ValueError("Los ejemplos cambiaron después de construirse.")
        df = pd.read_parquet(ruta)
        if not set(df.account_id) <= set(division["cuentas"][grupo]):
            raise ValueError("Una cuenta pertenece a otra partición.")
        if (pd.PeriodIndex(df.mes_objetivo, freq="M") > fin).any():
            raise ValueError("Un ejemplo excede el corte permitido.")
        datos[grupo] = df
    return datos, manifiesto


def evaluar(tr, va, atributos, h):
    tr, va = ejemplos_horizonte(tr, h), ejemplos_horizonte(va, h)
    if ultimo_mes_objetivo(tr, h).max() > FIN_ENTRENAMIENTO or ultimo_mes_objetivo(va, h).max() > FIN_VALIDACION:
        raise ValueError("El objetivo acumulado cruza el corte.")
    cobertura = {}
    comunes = []
    for nombre, df in (("entrenamiento", tr), ("validacion", va)):
        valido = np.isfinite(escala_ingresos(df))
        cobertura[nombre] = {"total": len(df), "escala_valida": int(valido.sum()),
                             "sin_escala": int((~valido).sum()),
                             "cuentas_con_escala": int(df.loc[valido, "account_id"].nunique())}
        comunes.append(df.loc[valido].copy())
    tr, va = comunes
    ajuste, interna = division_interna(tr, h)
    if not len(ajuste) or not len(interna) or not len(va):
        raise ValueError("Partición vacía: revisar protocolo.")
    y = va.y.to_numpy(float)
    predicciones = predicciones_base(va, h)
    seleccion = {}
    for tipo, rejilla in (("ridge", REJILLA_RIDGE), ("hgb", REJILLA_HGB)):
        for proporcion in (False, True):
            nombre = tipo + ("_proporcion" if proporcion else "_absoluto")
            print(f"Horizonte {h}: {nombre}", flush=True)
            intentos = []
            for parametros in rejilla:
                p = ajustar_predecir(tipo, parametros, ajuste, interna, atributos, proporcion)
                error = mae_macro(interna.account_id, np.abs(interna.y.to_numpy(float) - p)) / 100
                intentos.append({"parametros": parametros, "mae_macro_interno": error})
            mejor = min(intentos, key=lambda r: r["mae_macro_interno"])
            seleccion[nombre] = {"parametros": mejor["parametros"], "intentos": intentos}
            predicciones[nombre] = ajustar_predecir(tipo, mejor["parametros"], tr, va, atributos, proporcion)
    filas = [{"horizonte": h, "metodo": nombre, "ejemplos": len(va),
              **metricas(y, p, escala_ingresos(va), float(np.abs(y).mean()),
                         va.account_id.to_numpy(), va.escala_mase_24.to_numpy(float))}
             for nombre, p in predicciones.items()]
    tabla = pd.DataFrame(filas)
    comparaciones = {}
    for tipo in ("ridge", "hgb"):
        comparaciones[tipo + "_proporcion_menos_absoluto"] = bootstrap_por_cuenta(
            va.account_id.to_numpy(), np.abs(y - predicciones[tipo + "_proporcion"]),
            np.abs(y - predicciones[tipo + "_absoluto"]))
    bases = tabla[~tabla.metodo.isin(seleccion)]
    mejor_base = bases.loc[bases.mae_macro_cuenta.idxmin(), "metodo"]
    mejor_modelo = tabla[tabla.metodo.isin(seleccion)].sort_values("mae_macro_cuenta").iloc[0].metodo
    comparaciones["mejor_modelo_menos_mejor_base"] = bootstrap_por_cuenta(
        va.account_id.to_numpy(), np.abs(y - predicciones[mejor_modelo]), np.abs(y - predicciones[mejor_base]))
    auditoria = va[["account_id", "mes_origen", "mes_objetivo"]].copy()
    auditoria["objetivo_centavos"] = y
    auditoria["escala_ingresos_centavos"] = escala_ingresos(va)
    for nombre, p in predicciones.items():
        auditoria[nombre + "_centavos"] = p
    return tabla, {"horizonte": h, "cobertura": cobertura, "seleccion": seleccion,
                   "ajuste_interno": len(ajuste), "evaluacion_interna": len(interna),
                   "mejor_base": mejor_base, "mejor_modelo": mejor_modelo,
                   "comparaciones_exploratorias": comparaciones}, auditoria


def ejecutar():
    datos, manifiesto = cargar_ejemplos()
    destino = RAIZ / "reports/normalizacion_berka"
    destino.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now(timezone.utc)
    artefactos = RAIZ / "data/processed/berka" / ahora.strftime("normalizacion_%Y%m%dT%H%M%S%fZ")
    artefactos.mkdir(parents=True, exist_ok=False)
    tablas, horizontes, predicciones = [], [], {}
    for h in HORIZONTES:
        tabla, resumen, auditoria = evaluar(datos["entrenamiento"], datos["validacion"], manifiesto["atributos"], h)
        ruta = artefactos / f"predicciones_h{h}.parquet"
        auditoria.to_parquet(ruta, index=False)
        predicciones[str(h)] = {"ruta": str(ruta.relative_to(RAIZ)), "sha256": sha256(ruta)}
        tablas.append(tabla)
        horizontes.append(resumen)
    resultados = pd.concat(tablas, ignore_index=True)
    resultados.to_csv(destino / "resultados_validacion.csv", index=False)
    documento = {"ejecutado_utc": ahora.isoformat(), "division_sha256": hash_division(),
                 "ejemplos": manifiesto["artefactos"], "fuentes_sha256": manifiesto["fuentes_sha256"],
                 "n_atributos": len(manifiesto["atributos"]), "predicciones": predicciones,
                 "codigo_sha256": {n: sha256(RAIZ / n) for n in (
                     "investigacion/normalizacion.py", "investigacion/modelos.py",
                     "docs/protocolo_normalizacion.md")},
                 "versiones": {"python": platform.python_version(), "numpy": np.__version__,
                               "pandas": pd.__version__, "sklearn": sklearn.__version__},
                 "horizontes": horizontes,
                 "conclusiones": [f"Horizonte {r['horizonte']}: menor MAE macro entre modelos, {r['mejor_modelo']}; "
                                   f"mejor referencia, {r['mejor_base']}." for r in horizontes],
                 "limitaciones": ["Validación ya utilizada: comparación exploratoria, no confirmatoria.",
                                  "Solo historias de 24 meses; no demuestra utilidad con historia corta.",
                                  "Normalizar moneda no prueba transferencia a Colombia.",
                                  "No se calibran intervalos ni se estima tiempo hasta una meta.",
                                  "Prueba y 1998 permanecen excluidos."]}
    texto = json.dumps(documento, ensure_ascii=False, indent=2, allow_nan=False)
    (destino / "resumen.json").write_text(texto, encoding="utf-8")
    (artefactos / "resumen.json").write_text(texto, encoding="utf-8")
    print(resultados[["horizonte", "metodo", "mae_macro_cuenta", "mase_macro_cuenta"]].to_string(index=False))


if __name__ == "__main__":
    ejecutar()
