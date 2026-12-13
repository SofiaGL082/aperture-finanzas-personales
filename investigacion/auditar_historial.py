"""Audita predicciones y genera un resumen breve, sin reentrenar."""
import json
import numpy as np
import pandas as pd
from investigacion.comun import RAIZ, cargar_division, sha256
from investigacion.comparar_historial import DESTINO, guardar_json


def ejecutar():
    division=cargar_division()
    fuente=DESTINO/"conclusiones.json"
    r=json.loads(fuente.read_text(encoding="utf-8"))
    t=pd.read_csv(DESTINO/"resultados_validacion.csv")
    verificadas=0
    predicciones=0
    for e in r["experimentos"]:
        artefacto=e["predicciones"]
        archivo=RAIZ/artefacto["ruta"]
        if sha256(archivo)!=artefacto["sha256"]: raise ValueError("Predicciones modificadas")
        p=pd.read_parquet(archivo)
        if not set(p.account_id)<=set(division["cuentas"]["validacion"]): raise ValueError("Cuentas ajenas a validación")
        if ((pd.PeriodIndex(p.mes_objetivo,freq="M")+e["horizonte"]-1)>pd.Period("1997-12","M")).any(): raise ValueError("Objetivo reservado")
        filas=t[t.historia.eq(e["historia"]) & t.horizonte.eq(e["horizonte"]) & t.cohorte.eq(e["cohorte"])]
        for fila in filas.itertuples():
            errores=np.abs(p.objetivo_centavos.to_numpy()-p[fila.metodo+"_centavos"].to_numpy())
            por_cuenta=pd.DataFrame({"cuenta":p.account_id,"error":errores}).groupby("cuenta").error.mean().mean()/100
            if not np.isclose(por_cuenta,fila.mae_macro_cuenta,rtol=1e-12,atol=1e-9): raise ValueError("MAE no reproducible")
            verificadas+=1
        predicciones+=len(p)
    tabla=[]
    for e in r["experimentos"]:
        if e["cohorte"]!="propia" or e["historia"]==24: continue
        f=t[t.historia.eq(e["historia"]) & t.horizonte.eq(e["horizonte"]) & t.cohorte.eq("propia")].set_index("metodo")
        modelo=e["mejor_modelo"]; base=e["mejor_base"]
        error=float(f.loc[modelo,"mae_macro_cuenta"])
        referencia=float(f.loc[base,"mae_macro_cuenta"])
        tabla.append({"historia_meses":e["historia"],"horizonte_meses":e["horizonte"],"modelo":modelo,
                      "mejor_referencia":base,"mae_modelo":error,"mae_referencia":referencia,
                      "mejora_pct":100*(1-error/referencia),"cuentas":e["cuentas_validacion"],
                      "ejemplos":e["ejemplos_validacion"],"diferencia_bootstrap":e["comparaciones_exploratorias"][modelo]})
    favorables=[x for x in r["minimos_exploratorios"] if x["metodo"].startswith("hgb")]
    desde_tres=all(x["minima_historia_favorable_exploratoria"]==3 for x in favorables)
    identicos=True
    for h in (1,3,6):
        pares=[]
        for n in (12,24):
            e=next(x for x in r["experimentos"] if x["historia"]==n and x["horizonte"]==h and x["cohorte"]=="comun")
            pares.append(pd.read_parquet(RAIZ/e["predicciones"]["ruta"]).sort_values(["account_id","mes_objetivo"]).reset_index(drop=True))
        columnas=[c for c in pares[0] if c.endswith("_centavos")]
        identicos=identicos and pares[0][columnas].equals(pares[1][columnas])
    documento={"conclusiones_fuente_sha256":sha256(fuente),
               "auditoria":{"filas_de_metricas_verificadas":verificadas,"observaciones_de_predicciones_verificadas":predicciones,
                            "cuentas_solo_validacion":True,"objetivos_hasta_1997":True,"predicciones_12_24_comunes_identicas":identicos},
               "resultados_cohortes_propias":tabla,
               "minimos_exploratorios":r["minimos_exploratorios"],
               "conclusiones":[("Gradient boosting muestra mejora exploratoria desde 3 meses en los tres horizontes y ambas representaciones." if desde_tres else "La historia mínima favorable cambia según modelo, horizonte o cohorte: revisar minimos_exploratorios."),
                                ("Las predicciones de 12 y 24 meses coinciden en cohortes comunes y parámetros fijos." if identicos else "Las predicciones de 12 y 24 meses no coinciden: revisar diferencias."),
                                "Con más historial no hay mejora monótona garantizada; las cohortes propias cambian de población.",
                                "No trasladar estos resultados a Colombia ni interpretar flujo bancario como ahorro real completo."],
               "decision":"Conservar candidatos de 3,6,12 meses para evaluación posterior; todavía no integrar ni fijar un modelo de producción.",
               "pendiente":"Calibración separada, ficha de aplicación y protocolo final antes de abrir prueba o 1998.",
               "limitaciones":r["limitaciones"]}
    guardar_json(DESTINO/"resumen_ejecutivo.json",documento)
    print(json.dumps(documento["auditoria"],ensure_ascii=False,indent=2))

if __name__=="__main__": ejecutar()
