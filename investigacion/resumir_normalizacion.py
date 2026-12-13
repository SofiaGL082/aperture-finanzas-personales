"""Interpreta los artefactos guardados sin reentrenar ni leer datos reservados."""

import json

import numpy as np
import pandas as pd

from investigacion.comun import RAIZ, sha256
from investigacion.modelos import bootstrap_por_cuenta


def ejecutar():
    carpeta = RAIZ / "reports/normalizacion_berka"
    ruta = carpeta / "resumen.json"
    resumen = json.loads(ruta.read_text(encoding="utf-8"))
    tabla = pd.read_csv(carpeta / "resultados_validacion.csv")
    hallazgos = []
    for h in resumen["horizontes"]:
        horizonte = h["horizonte"]
        artefacto = resumen["predicciones"][str(horizonte)]
        archivo = RAIZ / artefacto["ruta"]
        if sha256(archivo) != artefacto["sha256"]:
            raise ValueError("Las predicciones guardadas cambiaron.")
        p = pd.read_parquet(archivo)
        base = h["mejor_base"]
        comparacion = bootstrap_por_cuenta(
            p.account_id, np.abs(p.objetivo_centavos - p.hgb_proporcion_centavos),
            np.abs(p.objetivo_centavos - p[base + "_centavos"]))
        filas = tabla[tabla.horizonte.eq(horizonte)].set_index("metodo")
        absoluto = float(filas.loc["hgb_absoluto", "mae_macro_cuenta"])
        proporcion = float(filas.loc["hgb_proporcion", "mae_macro_cuenta"])
        referencia = float(filas.loc[base, "mae_macro_cuenta"])
        directa = h["comparaciones_exploratorias"]["hgb_proporcion_menos_absoluto"]
        bajo, alto = directa["ic95"]
        lectura = ("Favorece montos absolutos en esta comparación exploratoria." if bajo > 0 else
                   "Favorece proporciones en esta comparación exploratoria." if alto < 0 else
                   "El intervalo exploratorio incluye cero: no resuelve la diferencia.")
        hallazgos.append({"horizonte": horizonte, "mae_hgb_absoluto": absoluto,
                          "mae_hgb_proporcion": proporcion, "mae_mejor_base": referencia,
                          "mejora_proporcion_frente_base_pct": 100 * (1 - proporcion / referencia),
                          "proporcion_menos_absoluto": directa, "interpretacion": lectura,
                          "proporcion_menos_base_exploratorio": comparacion})
    documento = {"resumen_sha256": sha256(ruta),
                 "resultados_sha256": sha256(carpeta / "resultados_validacion.csv"),
                 "codigo_sha256": sha256(RAIZ / "investigacion/resumir_normalizacion.py"),
                 "hallazgos": hallazgos,
                 "decision": "Conservar ambos como candidatos de investigación. No integrar todavía en la app.",
                 "siguiente_paso": "Definir y comparar historias de 3, 6 y 12 meses, con cohortes propias y comunes.",
                 "advertencias": ["Validación reutilizada y múltiples comparaciones: evidencia exploratoria.",
                                  "Las filas comunes difieren de la comparación anterior sin filtro de escala.",
                                  "Menor error monetario no implica menor MASE ni mejor RMSE en todos los casos.",
                                  "No se ha demostrado transferencia a Colombia ni precisión de tiempos de metas.",
                                  "No se abrieron prueba ni 1998 para esta evaluación."]}
    (carpeta / "interpretacion.json").write_text(
        json.dumps(documento, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(documento, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ejecutar()
