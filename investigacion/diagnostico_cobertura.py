"""Diagnóstico descriptivo factorial; correcciones y parámetros CQR congelados.

No selecciona ni recalibra con los resultados nuevos. --construir, --historia N,
--resumir. Las comparaciones emparejadas son retrospectivas solo para diagnóstico.
"""
import argparse
import json
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from investigacion.comun import (RAIZ,ORIGEN,cargar_division,leer_cuentas,leer_transacciones,
    preparar_transacciones,sha256)
from investigacion.eda_berka import serie_mensual
from investigacion.historial import construir_historia,atributos_historia
from investigacion.comparar_historial import guardar_json,cargar,transformar
from investigacion.calibracion import RUTA_DIVISION,comprobar_division,filtrar
from investigacion.modelos import crear_modelo

DESTINO=RAIZ/"reports/diagnostico_cobertura"
FUENTE=RAIZ/"reports/calibracion_berka/conclusiones.json"


def construir():
    original=cargar_division(); d=json.loads(RUTA_DIVISION.read_text(encoding="utf-8"))
    comprobar_division(original,d)
    ids=set(d["calibracion"]+original["cuentas"]["validacion"])
    c=leer_cuentas(ORIGEN); c=c[c.account_id.isin(ids)]
    raw=preparar_transacciones(leer_transacciones(ORIGEN),ids,"1997-12-31")
    panel=serie_mensual(raw,"1997-12-31")
    ahora=datetime.now(timezone.utc)
    carpeta=RAIZ/"data/processed/berka"/ahora.strftime("diagnostico_%Y%m%dT%H%M%S%fZ")
    carpeta.mkdir(parents=True,exist_ok=False)
    m={"fecha_utc":ahora.isoformat(),"division_sha256":sha256(RUTA_DIVISION),
       "calibracion_fuente_sha256":sha256(FUENTE),"artefactos":{},
       "codigo_sha256":sha256(RAIZ/"investigacion/diagnostico_cobertura.py")}
    for n in (3,6,12):
        print(f"Construyendo diagnóstico {n}",flush=True)
        t=construir_historia(panel,c,"1996-01","1997-12",n)
        t=t[t.historia_observada].copy()
        p=carpeta/f"historia_{n}.parquet"; t.to_parquet(p,index=False)
        m["artefactos"][str(n)]={"ruta":str(p.relative_to(RAIZ)),"sha256":sha256(p)}
    guardar_json(DESTINO/"manifest.json",m)


def agregar(t):
    x=t.groupby("account_id")[["dentro","falla_inferior","falla_superior","ancho_ingreso","magnitud_ingreso"]].mean()
    return {"ejemplos":len(t),"cuentas":len(x),"cobertura_macro":float(x.dentro.mean()),
            "falla_inferior_macro":float(x.falla_inferior.mean()),"falla_superior_macro":float(x.falla_superior.mean()),
            "ancho_ingreso_macro":float(x.ancho_ingreso.mean()),"magnitud_ingreso_macro":float(x.magnitud_ingreso.mean()),
            "ingreso_mediano":float(t.escala_ingresos.median())/100}


def diferencia_pareada(pares):
    cuentas=pares.groupby("account_id").agg(antes=("dentro_1996","mean"),despues=("dentro_1997","mean"))
    diferencias=cuentas.despues.to_numpy()-cuentas.antes.to_numpy()
    rng=np.random.default_rng(20261212)
    replicas=diferencias[rng.integers(0,len(diferencias),size=(2000,len(diferencias)))].mean(axis=1)
    return {"cuentas":len(cuentas),"pares":len(pares),"cobertura_1996":float(cuentas.antes.mean()),
            "cobertura_1997":float(cuentas.despues.mean()),"diferencia_1997_menos_1996":float(diferencias.mean()),
            "ic95_diferencia":np.quantile(replicas,[.025,.975]).tolist()}


def ejecutar_historia(n):
    original=cargar_division(); division=json.loads(RUTA_DIVISION.read_text(encoding="utf-8"))
    comprobar_division(original,division)
    fuente=json.loads(FUENTE.read_text(encoding="utf-8"))
    m=json.loads((DESTINO/"manifest.json").read_text(encoding="utf-8"))
    if m["calibracion_fuente_sha256"]!=sha256(FUENTE): raise ValueError("Fuente de calibración cambiada")
    a=m["artefactos"][str(n)]; p=RAIZ/a["ruta"]
    if sha256(p)!=a["sha256"]: raise ValueError("Panel alterado")
    t=pd.read_parquet(p)
    datos,_=cargar()
    atributos=atributos_historia(n)
    grupos={"calibracion":division["calibracion"],"validacion":original["cuentas"]["validacion"]}
    filas=[]; pareadas=[]; seleccion=[]; por_mes=[]; resultados=[]
    for e in fuente["experimentos"]:
        if e["historia"]!=n: continue
        h=e["horizonte"]; prop=e["metodo"]=="hgb_proporcion"
        tr,_=filtrar(datos[n]["entrenamiento"],division["ajuste"],"1993-01","1995-12",h)
        escala_tr=tr.escala_ingresos.to_numpy() if prop else np.ones(len(tr))
        modelos=[]
        for q in (.1,.9):
            modelo=crear_modelo("hgb",e["seleccion_interna"]["parametros"],cuantil=q)
            modelo.fit(transformar(tr,atributos,prop),tr.y.to_numpy()/escala_tr)
            modelos.append(modelo)
        print(f"Diagnóstico historia {n}, horizonte {h}, {e['metodo']}",flush=True)
        for grupo,ids in grupos.items():
            anuales=[]
            for anio in (1996,1997):
                v,_=filtrar(t,ids,f"{anio}-01",f"{anio}-12",h)
                v=v.reset_index(drop=True)
                factor=v.escala_ingresos.to_numpy() if prop else np.ones(len(v))
                limites=[modelo.predict(transformar(v,atributos,prop))*factor for modelo in modelos]
                lo=np.minimum(*limites); hi=np.maximum(*limites)
                # Reproducción de las predicciones originales antes de interpretar.
                if (grupo=="calibracion" and anio==1996) or (grupo=="validacion" and anio==1997):
                    a=e["artefactos"][grupo]
                    if sha256(RAIZ/a["ruta"])!=a["sha256"]: raise ValueError("Predicciones originales cambiadas")
                    antes=pd.read_parquet(RAIZ/a["ruta"])
                    pred=v[["account_id","mes_objetivo"]].copy(); pred["lo"]=lo;pred["hi"]=hi
                    union=pred.merge(antes,on=["account_id","mes_objetivo"],validate="one_to_one")
                    if len(union)!=len(antes) or len(union)!=len(v): raise ValueError("Filas originales no reproducidas")
                    np.testing.assert_allclose(union.lo,union.inferior_sin_calibrar,rtol=1e-10,atol=1e-5)
                    np.testing.assert_allclose(union.hi,union.superior_sin_calibrar,rtol=1e-10,atol=1e-5)
                    if grupo=="calibracion":
                        dentro=antes.objetivo_centavos.between(antes.inferior_calibrado,antes.superior_calibrado)
                        seleccion.append({"historia":n,"horizonte":h,"metodo":e["metodo"],
                            "cobertura_scores_elegidos":float(dentro[antes.seleccionado_por_cuenta].mean()),
                            "cobertura_todos_meses_macro":float(pd.DataFrame({"cuenta":antes.account_id,"dentro":dentro}).groupby("cuenta").dentro.mean().mean())})
                lo=lo-e["correccion"]*factor; hi=hi+e["correccion"]*factor
                y=v.y.to_numpy(); escala=v.escala_ingresos.to_numpy()
                v["dentro"]=((y>=lo)&(y<=hi)).astype(float)
                v["falla_inferior"]=(y<lo).astype(float);v["falla_superior"]=(y>hi).astype(float)
                v["ancho_ingreso"]=(hi-lo)/escala;v["magnitud_ingreso"]=np.abs(y)/escala
                v["mes_ano"]=pd.PeriodIndex(v.mes_objetivo,freq="M").month
                fila={"historia":n,"horizonte":h,"metodo":e["metodo"],"grupo":grupo,"anio":anio,**agregar(v)}
                filas.append(fila)
                for mes,g in v.groupby("mes_ano"):
                    por_mes.append({"historia":n,"horizonte":h,"metodo":e["metodo"],"grupo":grupo,"anio":anio,"mes_ano":int(mes),**agregar(g)})
                anuales.append(v)
            pares=anuales[0].merge(anuales[1],on=["account_id","mes_ano"],validate="one_to_one",suffixes=("_1996","_1997"))
            pareadas.append({"historia":n,"horizonte":h,"metodo":e["metodo"],"grupo":grupo,**diferencia_pareada(pares)})
    guardar_json(DESTINO/f"historia_{n}.json",{"manifest_sha256":sha256(DESTINO/"manifest.json"),
        "celdas":filas,"mismos_account_mes":pareadas,"seleccion_origen":seleccion,"por_mes":por_mes,
        "reproduccion_predicciones_originales":True})


def resumir():
    claves=("celdas","mismos_account_mes","seleccion_origen","por_mes")
    datos={k:[] for k in claves}
    for n in (3,6,12):
        r=json.loads((DESTINO/f"historia_{n}.json").read_text(encoding="utf-8"))
        if r["manifest_sha256"]!=sha256(DESTINO/"manifest.json"): raise ValueError("Distinto diagnóstico")
        for k in claves: datos[k].extend(r[k])
    for k in claves: pd.DataFrame(datos[k]).to_csv(DESTINO/f"{k}.csv",index=False)
    guardar_json(DESTINO/"diagnostico.json",{"manifest_sha256":sha256(DESTINO/"manifest.json"),**datos,
        "limites":["Descriptivo: no establece causas ni intercambiabilidad.",
                   "Pareado retrospectivo sobre cuenta/mes común; no usarlo para decidir elegibilidad predictiva.",
                   "La comparación original confunde cohorte y periodo; el diagnóstico reduce ese problema, no elimina todas las diferencias.",
                   "No se recalibró ni seleccionó un método con estas celdas; validación 1997 ya ha sido explorada.",
                   "Prueba y 1998 permanecen excluidos."]})
    print(pd.DataFrame(datos["mismos_account_mes"])[["historia","horizonte","metodo","grupo","diferencia_1997_menos_1996"]].to_string(index=False))


def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--construir",action="store_true");g.add_argument("--historia",type=int,choices=(3,6,12));g.add_argument("--resumir",action="store_true")
    a=p.parse_args()
    if a.construir: construir()
    elif a.historia: ejecutar_historia(a.historia)
    else: resumir()

if __name__=="__main__": main()
