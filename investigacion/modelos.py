import json
import platform
from datetime import datetime, timezone
from itertools import product

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from investigacion.comun import RAIZ, SEMILLA, cargar_division, hash_division, sha256

HORIZONTES = (1, 3, 6)
FIN_AJUSTE_INTERNO = pd.Period("1996-06", freq="M")
FIN_ENTRENAMIENTO = pd.Period("1996-12", freq="M")
FIN_VALIDACION = pd.Period("1997-12", freq="M")
REPETICIONES_BOOTSTRAP = 2000
CUANTILES = (0.1, 0.9)
REJILLA_RIDGE = [{"alpha": a} for a in (1.0, 10.0, 100.0, 1000.0)]
REJILLA_HGB = [
    {"learning_rate": lr, "max_leaf_nodes": hojas, "l2_regularization": l2}
    for lr, hojas, l2 in product((0.03, 0.1), (15, 31), (0.0, 1.0))
]


def columna_objetivo(h):
    return "objetivo_flujo_centavos" if h == 1 else f"objetivo_acumulado_{h}_centavos"


def ultimo_mes_objetivo(df, h):
    return pd.PeriodIndex(df.mes_objetivo, freq="M") + (h - 1)


def ejemplos_horizonte(df, h):
    datos = df[df[columna_objetivo(h)].notna()].copy()
    datos["y"] = datos[columna_objetivo(h)].astype(float)
    return datos


def division_interna(entrenamiento, h, fin_ajuste=FIN_AJUSTE_INTERNO, fin_total=FIN_ENTRENAMIENTO):
    meses = pd.PeriodIndex(entrenamiento.mes_objetivo, freq="M")
    finales = ultimo_mes_objetivo(entrenamiento, h)
    ajuste = entrenamiento[np.asarray(finales <= fin_ajuste)]
    evaluacion = entrenamiento[np.asarray((meses > fin_ajuste) & (finales <= fin_total))]
    return ajuste, evaluacion


def predicciones_base(df, h):
    base = {
        "cero": np.zeros(len(df)),
        "ultimo_mes": df.flujo_neto_lag_1.to_numpy(float) * h,
        "media_12": df.flujo_neto_media_12.to_numpy(float) * h,
        "mediana_12": df.flujo_neto_mediana_12.to_numpy(float) * h,
    }
    base["estacional"] = (df.flujo_neto_lag_12.to_numpy(float) if h == 1
                          else df[f"base_estacional_{h}_centavos"].to_numpy(float))
    return base


def escala_cuenta(df):
    escala = df.entradas_mediana_12.to_numpy(float)
    return np.where(escala > 0, escala, np.nan)


def metricas(y, prediccion, escala, mae_cero, cuentas, escala_mase):
    error = np.asarray(y, float) - np.asarray(prediccion, float)
    absoluto = np.abs(error)
    tabla = pd.DataFrame({"cuenta": cuentas, "ae": absoluto, "se": error ** 2})
    por_cuenta = tabla.groupby("cuenta").mean()
    denominador = np.asarray(escala_mase, float)
    valido = np.isfinite(denominador) & (denominador > 0)
    normalizados = pd.DataFrame({"cuenta": np.asarray(cuentas)[valido],
                                "mase": absoluto[valido] / denominador[valido]})
    return {
        "mae": float(absoluto.mean()) / 100,
        "mae_macro_cuenta": float(por_cuenta.ae.mean()) / 100,
        "rmse_global": float(np.sqrt(np.mean(error ** 2))) / 100,
        "rmse_macro_cuenta": float(np.sqrt(por_cuenta.se).mean()) / 100,
        "mae_relativo_a_cero": float(absoluto.mean()) / mae_cero if mae_cero else None,
        "error_normalizado_mediano": float(np.nanmedian(absoluto / escala)),
        "mase_macro_cuenta": float(normalizados.groupby("cuenta").mase.mean().mean()) if valido.any() else None,
        "mase_ejemplos_validos": int(valido.sum()),
        "mase_cuentas_validas": int(normalizados.cuenta.nunique()),
        "mase_cobertura": float(valido.mean()),
    }


def bootstrap_por_cuenta(cuentas, error_a, error_b, repeticiones=REPETICIONES_BOOTSTRAP, semilla=SEMILLA):
    tabla = pd.DataFrame({"cuenta": cuentas, "diferencia": np.asarray(error_a) - np.asarray(error_b)})
    diferencias_cuenta = tabla.groupby("cuenta").diferencia.mean().to_numpy(float)
    rng = np.random.default_rng(semilla)
    indices = rng.integers(0, len(diferencias_cuenta), size=(repeticiones, len(diferencias_cuenta)))
    diferencias = diferencias_cuenta[indices].mean(axis=1)
    bajo, alto = np.percentile(diferencias, [2.5, 97.5])
    return {"diferencia_mae": float(diferencias_cuenta.mean()) / 100,
            "ic95": [float(bajo) / 100, float(alto) / 100],
            "proporcion_repeticiones_a_mejor": float((diferencias < 0).mean()),
            "cuentas": int(len(diferencias_cuenta)), "metrica": "MAE macro por cuenta"}


def crear_modelo(tipo, parametros, perdida="absolute_error", cuantil=None):
    if tipo == "ridge":
        return make_pipeline(StandardScaler(), Ridge(**parametros))
    opciones = {"loss": perdida, "max_iter": 400, "early_stopping": False, "random_state": SEMILLA, **parametros}
    if cuantil is not None:
        opciones.update(loss="quantile", quantile=cuantil)
    return HistGradientBoostingRegressor(**opciones)


def elegir_parametros(tipo, rejilla, ajuste, evaluacion, atributos):
    resultados = []
    for parametros in rejilla:
        modelo = crear_modelo(tipo, parametros).fit(ajuste[atributos], ajuste.y)
        errores = pd.DataFrame({"cuenta": evaluacion.account_id.to_numpy(), "ae": np.abs(evaluacion.y.to_numpy() - modelo.predict(evaluacion[atributos]))})
        mae = float(errores.groupby("cuenta").ae.mean().mean())
        resultados.append({"parametros": parametros, "mae_interno": mae / 100})
    mejor = min(resultados, key=lambda r: r["mae_interno"])
    return mejor["parametros"], resultados


def evaluar_horizonte(entrenamiento, validacion, atributos, h):
    tr, va = ejemplos_horizonte(entrenamiento, h), ejemplos_horizonte(validacion, h)
    if ultimo_mes_objetivo(tr, h).max() > FIN_ENTRENAMIENTO or ultimo_mes_objetivo(va, h).max() > FIN_VALIDACION:
        raise ValueError("Un objetivo acumulado cruza el corte temporal.")
    ajuste, interna = division_interna(tr, h)
    escala = escala_cuenta(va)
    y = va.y.to_numpy()
    predicciones = predicciones_base(va, h)
    seleccion = {}
    for tipo, rejilla in (("ridge", REJILLA_RIDGE), ("hgb", REJILLA_HGB)):
        parametros, intentos = elegir_parametros(tipo, rejilla, ajuste, interna, atributos)
        modelo = crear_modelo(tipo, parametros).fit(tr[atributos], tr.y)
        predicciones[tipo] = modelo.predict(va[atributos])
        seleccion[tipo] = {"parametros": parametros, "intentos": intentos}
    mae_cero = float(np.abs(y).mean())
    filas = [{"horizonte": h, "metodo": nombre, "tipo": "modelo" if nombre in seleccion else "linea_base",
              "ejemplos": len(va), **metricas(y, p, escala, mae_cero, va.account_id.to_numpy(), va.escala_mase_24.to_numpy(float))} for nombre, p in predicciones.items()]
    tabla = pd.DataFrame(filas)
    lineas = tabla[tabla.tipo.eq("linea_base")]
    mejor_base = lineas.loc[lineas.mae_macro_cuenta.idxmin(), "metodo"]
    modelos = tabla[tabla.tipo.eq("modelo")]
    mejor_modelo = modelos.loc[modelos.mae_macro_cuenta.idxmin(), "metodo"]
    comparacion = bootstrap_por_cuenta(va.account_id.to_numpy(), np.abs(y - predicciones[mejor_modelo]),
                                       np.abs(y - predicciones[mejor_base]))
    parametros_hgb = seleccion["hgb"]["parametros"]
    limites = [crear_modelo("hgb", parametros_hgb, cuantil=q).fit(tr[atributos], tr.y).predict(va[atributos])
               for q in CUANTILES]
    inferior, superior = np.minimum(*limites), np.maximum(*limites)
    intervalo = {"nivel_nominal": CUANTILES[1] - CUANTILES[0],
                 "cobertura_observada": float(((y >= inferior) & (y <= superior)).mean()),
                 "ancho_mediano": float(np.median(superior - inferior)) / 100}
    return tabla, {"horizonte": h, "ejemplos_entrenamiento": len(tr), "ejemplos_ajuste_interno": len(ajuste),
                   "ejemplos_evaluacion_interna": len(interna), "ejemplos_validacion": len(va),
                   "cuentas_validacion": int(va.account_id.nunique()), "mejor_linea_base": mejor_base,
                   "mejor_modelo": mejor_modelo, "comparacion_bootstrap": comparacion,
                   "intervalo_cuantiles_hgb": intervalo, "seleccion": seleccion}


def redactar_conclusiones(horizontes):
    textos = []
    for r in horizontes:
        c = r["comparacion_bootstrap"]
        bajo, alto = c["ic95"]
        if alto < 0:
            veredicto = "supera"
        elif bajo > 0:
            veredicto = "es peor que"
        else:
            veredicto = "no se distingue de"
        textos.append(
            f"Horizonte {r['horizonte']}: {r['mejor_modelo']} {veredicto} la mejor línea base ({r['mejor_linea_base']}); "
            f"diferencia de MAE {c['diferencia_mae']:.0f} con IC95 [{bajo:.0f}, {alto:.0f}] en {c['cuentas']} cuentas.")
        i = r["intervalo_cuantiles_hgb"]
        textos.append(f"Horizonte {r['horizonte']}: el intervalo nominal del {i['nivel_nominal']:.0%} cubre el "
                      f"{i['cobertura_observada']:.1%} de los casos de validación.")
    textos.append("Resultados de validación para elegir el modelo; el conjunto de prueba y 1998 siguen sin usarse.")
    return textos


def ejecutar():
    division = cargar_division()
    manifiesto_ruta = RAIZ / "reports/ejemplos_berka/manifest.json"
    if not manifiesto_ruta.exists():
        raise FileNotFoundError("Ejecuten primero investigacion.ejemplos.")
    manifiesto = json.loads(manifiesto_ruta.read_text(encoding="utf-8"))
    if manifiesto["division_sha256"] != hash_division():
        raise ValueError("Los ejemplos se construyeron con otra división.")
    datos = {}
    for grupo in ("entrenamiento", "validacion"):
        artefacto = manifiesto["artefactos"][grupo]
        ruta = RAIZ / artefacto["ruta"]
        if sha256(ruta) != artefacto["sha256"]:
            raise ValueError(f"El archivo de {grupo} cambió después de construirse.")
        datos[grupo] = pd.read_parquet(ruta)
    prueba = set(division["cuentas"]["prueba"])
    assert set(datos["entrenamiento"].account_id) <= set(division["cuentas"]["entrenamiento"])
    assert set(datos["validacion"].account_id) <= set(division["cuentas"]["validacion"])
    assert not prueba & set(datos["entrenamiento"].account_id) and not prueba & set(datos["validacion"].account_id)
    assert ultimo_mes_objetivo(datos["entrenamiento"], 1).max() <= FIN_ENTRENAMIENTO
    assert ultimo_mes_objetivo(datos["validacion"], 1).max() <= FIN_VALIDACION
    atributos = manifiesto["atributos"]
    tablas, horizontes = [], []
    for h in HORIZONTES:
        print(f"Evaluando horizonte {h} meses...", flush=True)
        tabla, resumen = evaluar_horizonte(datos["entrenamiento"], datos["validacion"], atributos, h)
        tablas.append(tabla)
        horizontes.append(resumen)
    destino = RAIZ / "reports/modelos_berka"
    destino.mkdir(parents=True, exist_ok=True)
    resultados = pd.concat(tablas, ignore_index=True)
    resultados.to_csv(destino / "resultados_validacion.csv", index=False)
    documento = {
        "ejecutado_utc": datetime.now(timezone.utc).isoformat(),
        "alcance": "Selección de modelos con entrenamiento y validación; prueba y 1998 reservados.",
        "division_sha256": hash_division(),
        "ejemplos": manifiesto["artefactos"],
        "n_atributos": len(atributos),
        "fuentes_sha256": manifiesto["fuentes_sha256"],
        "metodologia_sha256": sha256(RAIZ / "docs/metodologia.md"),
        "codigo_sha256": {n: sha256(RAIZ / n) for n in ["investigacion/modelos.py", "investigacion/ejemplos.py"]},
        "versiones": {"python": platform.python_version(), "pandas": pd.__version__, "sklearn": sklearn.__version__},
        "protocolo": {
            "horizontes": HORIZONTES,
            "ajuste_interno": f"objetivos completos hasta {FIN_AJUSTE_INTERNO}; evaluación interna hasta {FIN_ENTRENAMIENTO}",
            "seleccion": "hiperparámetros elegidos con la evaluación interna temporal, nunca con validación",
            "metricas": ["MAE macro por cuenta (principal)", "RMSE global y macro por cuenta", "MASE macro: error dividido por diferencia absoluta media entre meses consecutivos de los 24 meses anteriores; escala mensual tambien para acumulados; ceros excluidos e informados", "MAE en unidades originales", "MAE relativo a predecir cero",
                         "mediana del error dividido por la mediana de entradas de 12 meses"],
            "comparacion": f"bootstrap pareado por cuenta, {REPETICIONES_BOOTSTRAP} repeticiones, IC95 percentil",
            "intervalos": f"HGB por cuantiles {CUANTILES}; sin calibrar, solo diagnostico",
        },
        "horizontes": horizontes,
        "conclusiones": redactar_conclusiones(horizontes),
        "limitaciones": [
            "Intervalos bootstrap exploratorios tras seleccionar modelo y referencia en validacion; no son confirmatorios.",
            "Validación con cuentas y periodo distintos al entrenamiento; no sustituye la evaluación final en prueba.",
            "El objetivo es flujo bancario registrado, no ahorro personal completo.",
            "Berka es un banco checo de los años noventa; no prueba aplicabilidad a Colombia.",
        ],
    }
    (destino / "resumen.json").write_text(json.dumps(documento, ensure_ascii=False, indent=2, default=float),
                                          encoding="utf-8")
    print(resultados.to_string(index=False))
    print("\n".join(documento["conclusiones"]))


if __name__ == "__main__":
    ejecutar()
