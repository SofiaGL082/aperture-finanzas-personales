"""Resumen legible del diagnóstico; no selecciona ni recalibra modelos."""
import json
import pandas as pd
from investigacion.comun import RAIZ,sha256
from investigacion.comparar_historial import guardar_json
from investigacion.diagnostico_cobertura import DESTINO


def ejecutar():
    fuente=DESTINO/"diagnostico.json"
    r=json.loads(fuente.read_text(encoding="utf-8"))
    pares=pd.DataFrame(r["mismos_account_mes"])
    negativos=int(pares.diferencia_1997_menos_1996.lt(0).sum())
    ci_negativos=sum(x[1]<0 for x in pares.ic95_diferencia)
    ejemplo=next(x for x in r["mismos_account_mes"] if x["historia"]==3 and x["horizonte"]==3 and x["metodo"]=="hgb_absoluto" and x["grupo"]=="validacion")
    ejemplo_cal=next(x for x in r["seleccion_origen"] if x["historia"]==3 and x["horizonte"]==6 and x["metodo"]=="hgb_absoluto")
    tails=[x for x in r["celdas"] if x["historia"]==3 and x["horizonte"]==6 and x["metodo"]=="hgb_absoluto"]
    cobertura=pd.DataFrame(r["por_mes"])
    m=cobertura[cobertura.historia.eq(3)&cobertura.horizonte.eq(6)&cobertura.metodo.eq("hgb_absoluto")&cobertura.grupo.eq("validacion")&cobertura.anio.eq(1997)]
    salida={"diagnostico_sha256":sha256(fuente),"codigo_resumen_sha256":sha256(RAIZ/"investigacion/resumir_diagnostico.py"),
        "interpretacion_de_cobertura":"70% significa que el rango contiene el flujo observado en aproximadamente 70 de 100 casos; no es una exactitud de clasificación ni el porcentaje de cifras puntuales correctas.",
        "hallazgos":{"comparaciones_pareadas_con_descenso":negativos,"comparaciones_pareadas_totales":len(pares),
                     "ic95_exploratorios_completamente_negativos":ci_negativos,
                     "ejemplo_pareado_mismas_cuentas_y_meses":ejemplo,
                     "ejemplo_scores_seleccionados_vs_todos_meses_1996":ejemplo_cal,
                     "colas_historia3_horizonte6":tails,
                     "rango_cobertura_mensual_1997_historia3_horizonte6":{"min":float(m.cobertura_macro.min()),"max":float(m.cobertura_macro.max())}},
        "conclusiones":[f"Las {negativos} de {len(pares)} diferencias pareadas observadas son negativas; {ci_negativos} IC95 exploratorios excluyen cero. No son pruebas independientes ni ajustadas por multiplicidad.",
                        "El cambio de cohorte no explica por sí solo la caída: persiste dentro de las mismas cuentas y meses.",
                        "La calibración por una observación por cuenta no implica 80% en todos los meses observados, ni garantiza cobertura futura.",
                        "En el ejemplo de seis meses aumentan los fallos superiores; hay heterogeneidad de colas y de calendario.",
                        "Normalizar por ingresos no elimina por completo el descenso temporal. No se identificó una causa única ni se demostró causalidad."],
        "siguiente_experimento":{"estado":"solo propuesto, no ejecutado","documento":"docs/propuesta_calibracion_adaptativa.md",
            "sha256":sha256(RAIZ/"docs/propuesta_calibracion_adaptativa.md"),
            "comparar":["CQR fijo actual","corrección temporal con último error completado de cada cuenta","corrección temporal separada por cola"],
            "regla_critica":"Actualizar solo con etiquetas ya completadas de cuentas de calibración; nunca con errores de validación.",
            "seleccion":"Solo subgrupos de las 2160 cuentas de ajuste; congelar política antes de evaluar nuevamente 1997."},
        "limites":r["limites"]}
    guardar_json(DESTINO/"interpretacion.json",salida)
    print(json.dumps({"descensos_pareados":negativos,"comparaciones":len(pares),"ic95_excluyen_cero":ci_negativos,"ejemplo":ejemplo},ensure_ascii=False,indent=2))

if __name__=="__main__": ejecutar()
