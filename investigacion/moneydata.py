"""Transferencia externa congelada: no entrena con MoneyData ni consulta prueba."""
import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from investigacion.comun import RAIZ,centavos,sha256
from investigacion.eda_berka import serie_mensual
from investigacion.historial import construir_historia,atributos_historia
from investigacion.comparar_historial import cargar,elegibles,transformar,bases,guardar_json
from investigacion.modelos import crear_modelo,metricas

ORIGEN=RAIZ/"data/externos/moneydata"
DESTINO=RAIZ/"reports/moneydata_externo"
CARGOS_EXTRA={"NON-GBP PURCH FEE","NON-GBP TRANS FEE","NON-GBP CASH FEE",
              "NON-STG PURCH FEE","NON-STG TRANS FEE","NON-STG CASH FEE","FOREIGN CASH FEE"}


def adaptar(raw):
    fechas=pd.to_datetime(raw["Transaction Date"],format="%d/%m/%Y",errors="raise")
    debito=centavos(raw["Debit Amount"].replace("","0"))
    credito=centavos(raw["Credit Amount"].replace("","0"))
    saldo=centavos(raw["Balance"])
    if debito.isna().any() or credito.isna().any() or saldo.isna().any() or debito.lt(0).any() or credito.lt(0).any():
        raise ValueError("Importes inválidos o negativos")
    if raw["Account Number"].nunique()!=1 or ((debito>0)&(credito>0)).any() or ((debito==0)&(credito==0)).any():
        raise ValueError("Se requiere una cuenta y un sentido inequívoco por fila")
    if not fechas.is_monotonic_decreasing: raise ValueError("Revisar orden del saldo antes de evaluar")
    error=(saldo.shift(-1)+credito-debito-saldo).abs().dropna()
    if error.gt(0).any(): raise ValueError("Saldo no concilia exactamente")
    descripcion=raw["Transaction Description"].str.strip().str.upper().str.replace(r"\s+"," ",regex=True)
    intereses=credito.gt(0)&descripcion.isin(["INTEREST (GROSS)","INTEREST (NET)"])
    fijo=debito.gt(0)&(raw["Transaction Type"].eq("FEE")|descripcion.eq("CLUB LLOYDS FEE"))
    extra=debito.gt(0)&descripcion.isin(CARGOS_EXTRA)
    datos=pd.DataFrame({"account_id":1,"fecha":fechas,"monto":debito+credito,
                        "type":np.where(credito.gt(0),"PRIJEM","VYDAJ"),"k_symbol":""})
    datos.loc[intereses,"k_symbol"]="UROK"
    datos.loc[fijo,"k_symbol"]="SLUZBY"
    amplia=datos.copy();amplia.loc[extra,"k_symbol"]="SLUZBY"
    paneles={}
    primero=fechas.min().to_period("M");ultimo=fechas.max().to_period("M")
    for nombre,trans in (("principal",datos),("cargos_ampliados",amplia)):
        panel=serie_mensual(trans,str(fechas.max().date()))
        panel=panel[panel.mes.gt(str(primero))&panel.mes.lt(str(ultimo))].copy()
        paneles[nombre]=panel
    return paneles,pd.DataFrame({"account_id":[1],"fecha_apertura":[primero.to_timestamp()]}),{
        "filas":len(raw),"cuentas":1,"fecha_min":str(fechas.min().date()),"fecha_max":str(fechas.max().date()),
        "meses_borde_excluidos":[str(primero),str(ultimo)],"meses_interiores":len(paneles["principal"]),
        "meses_desconocidos_interiores":int((~paneles["principal"].observado).sum()),
        "conciliaciones_exactas":len(error),"tipo_vacio":int(raw["Transaction Type"].eq("").sum()),
        "filas_interes_proxy":int(intereses.sum()),"filas_cargos_fijos_proxy":int(fijo.sum()),
        "filas_cargos_extra_proxy":int(extra.sum()),"duplicados_exactos_no_eliminados":int(raw.duplicated().sum()),
        "apertura_real_conocida":False,"unidad":"original de MoneyVis, sin conversión ni moneda asumida"}


def preparar():
    manifiesto=json.loads((ORIGEN/"descarga_manifest.json").read_text(encoding="utf-8"))
    p=ORIGEN/"moneyvis_data.csv"
    if sha256(p)!=manifiesto["sha256"]: raise ValueError("Fuente externa alterada")
    raw=pd.read_csv(p,dtype=str,keep_default_na=False)
    paneles,cuentas,calidad=adaptar(raw)
    ahora=datetime.now(timezone.utc)
    carpeta=RAIZ/"data/processed/moneydata"/ahora.strftime("externo_%Y%m%dT%H%M%S%fZ")
    carpeta.mkdir(parents=True,exist_ok=False)
    m={"fecha_utc":ahora.isoformat(),"fuente":manifiesto,"calidad":calidad,"artefactos":{},
       "protocolo_sha256":sha256(RAIZ/"docs/protocolo_moneydata.md"),
       "codigo_sha256":sha256(RAIZ/"investigacion/moneydata.py")}
    for n in (3,6,12):
        m["artefactos"][str(n)]={}
        for variante,panel in paneles.items():
            t=construir_historia(panel,cuentas,panel.mes.min(),panel.mes.max(),n)
            t=t[t.historia_observada].copy()
            archivo=carpeta/f"historia_{n}_{variante}.parquet";t.to_parquet(archivo,index=False)
            m["artefactos"][str(n)][variante]={"ruta":str(archivo.relative_to(RAIZ)),"sha256":sha256(archivo)}
    guardar_json(DESTINO/"manifest.json",m)
    print(json.dumps(calidad,ensure_ascii=False,indent=2))


def evaluar_historia(n):
    m=json.loads((DESTINO/"manifest.json").read_text(encoding="utf-8"))
    if sha256(ORIGEN/"moneyvis_data.csv")!=m["fuente"]["sha256"]: raise ValueError("Fuente cambió")
    datos,bmanifest=cargar()
    informe=RAIZ/f"reports/historial_berka/historia_{n}/resumen.json"
    anterior=json.loads(informe.read_text(encoding="utf-8"))
    if anterior["manifest_sha256"]!=sha256(RAIZ/"reports/historial_berka/manifest.json"): raise ValueError("Modelo de otra versión")
    tablas=[];predicciones=[];resumen=[];anuales=[]
    atributos=atributos_historia(n)
    for h in (1,3,6):
        especificacion=next(e for e in anterior["resultados"] if e["horizonte"]==h and e["cohorte"]=="propia")
        parametros=especificacion["seleccion"]["hgb_proporcion"]["parametros"]
        tr=elegibles(datos[n]["entrenamiento"],h)
        if ((pd.PeriodIndex(tr.mes_objetivo,freq="M")+h-1)>pd.Period("1996-12","M")).any(): raise ValueError("Objetivo Berka futuro")
        modelo=crear_modelo("hgb",parametros)
        print(f"Recreando modelo Berka: historia {n}, horizonte {h}",flush=True)
        modelo.fit(transformar(tr,atributos,True),tr.y.to_numpy(float)/tr.escala_ingresos.to_numpy(float))
        # Verificación contra predicciones ya evaluadas; no selección adicional.
        va=elegibles(datos[n]["validacion"],h)
        prueba_repro=modelo.predict(transformar(va,atributos,True))*va.escala_ingresos.to_numpy(float)
        archivo=RAIZ/especificacion["predicciones"]["ruta"]
        if sha256(archivo)!=especificacion["predicciones"]["sha256"]: raise ValueError("Predicciones Berka cambiadas")
        guardadas=pd.read_parquet(archivo)
        nuevo=va[["account_id","mes_objetivo"]].copy();nuevo["p"]=prueba_repro
        union=nuevo.merge(guardadas,on=["account_id","mes_objetivo"],validate="one_to_one")
        if len(union)!=len(va) or len(union)!=len(guardadas): raise ValueError("Filas Berka diferentes")
        np.testing.assert_allclose(union.p,union.hgb_proporcion_centavos,rtol=1e-10,atol=1e-5)
        edad_mediana=float(tr.antiguedad_meses.median())
        for variante,base_panel in (("principal","principal"),("edad_mediana_berka","principal"),("cargos_ampliados","cargos_ampliados")):
            a=m["artefactos"][str(n)][base_panel];p=RAIZ/a["ruta"]
            if sha256(p)!=a["sha256"]: raise ValueError("Ejemplos externos cambiados")
            t=pd.read_parquet(p)
            total=len(t);objetivo=int(t[f"objetivo_{h}"].notna().sum())
            t=elegibles(t,h)
            fuera=((t.antiguedad_meses<tr.antiguedad_meses.min())|(t.antiguedad_meses>tr.antiguedad_meses.max()))
            if variante=="edad_mediana_berka": t["antiguedad_meses"]=edad_mediana
            y=t.y.to_numpy(float)
            pred=bases(t,n,h)
            pred["hgb_proporcion"]=modelo.predict(transformar(t,atributos,True))*t.escala_ingresos.to_numpy(float)
            for nombre,prediccion in pred.items():
                fila={"historia":n,"horizonte":h,"adaptador":variante,"metodo":nombre,"ejemplos":len(t),
                      **metricas(y,prediccion,t.escala_ingresos.to_numpy(float),float(np.abs(y).mean()),t.account_id.to_numpy(),t.escala_mase.to_numpy(float))}
                tablas.append(fila)
                for anio,idx in t.groupby(t.mes_objetivo.str[:4]).groups.items():
                    posiciones=t.index.get_indexer(idx)
                    anuales.append({"historia":n,"horizonte":h,"adaptador":variante,"metodo":nombre,"anio_objetivo":anio,
                        "ejemplos":len(idx),"mae":float(np.abs(y[posiciones]-prediccion[posiciones]).mean())/100})
            auditoria=t[["account_id","mes_origen","mes_objetivo"]].copy()
            auditoria["historia"]=n;auditoria["horizonte"]=h;auditoria["adaptador"]=variante
            auditoria["objetivo_centavos"]=y
            auditoria["escala_ingresos_centavos"]=t.escala_ingresos.to_numpy(float)
            auditoria["antiguedad_proxy_usada"]=t.antiguedad_meses.to_numpy(float)
            for nombre,prediccion in pred.items(): auditoria[nombre+"_centavos"]=prediccion
            predicciones.append(auditoria)
            resumen.append({"historia":n,"horizonte":h,"adaptador":variante,"parametros_congelados":parametros,
                "ejemplos_con_historia":total,"sin_objetivo_completo":total-objetivo,"sin_escala_evaluable":objetivo-len(t),
                "utilizables":len(t),"primer_objetivo":t.mes_objetivo.min(),"ultimo_objetivo":t.mes_objetivo.max(),
                "edad_berka_mediana":edad_mediana,"origenes_proxy_fuera_rango_edad_berka":int(fuera.sum())})
    carpeta=(RAIZ/m["artefactos"][str(n)]["principal"]["ruta"]).parent
    p=carpeta/f"predicciones_historia_{n}.parquet";pd.concat(predicciones,ignore_index=True).to_parquet(p,index=False)
    salida=DESTINO/f"historia_{n}";salida.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(tablas).to_csv(salida/"resultados.csv",index=False)
    pd.DataFrame(anuales).to_csv(salida/"resultados_por_anio.csv",index=False)
    guardar_json(salida/"resumen.json",{"manifest_externo_sha256":sha256(DESTINO/"manifest.json"),
        "modelo_fuente_sha256":sha256(informe),"division_berka_sha256":bmanifest["division_sha256"],
        "reproduccion_berka_verificada":True,"resumen":resumen,"predicciones":{"ruta":str(p.relative_to(RAIZ)),"sha256":sha256(p)}})


def resumir():
    tablas=[];resumenes=[];anios=[];comunes=[]
    for n in (3,6,12):
        carpeta=DESTINO/f"historia_{n}"
        r=json.loads((carpeta/"resumen.json").read_text(encoding="utf-8"))
        if r["manifest_externo_sha256"]!=sha256(DESTINO/"manifest.json"): raise ValueError("Versiones externas distintas")
        tablas.append(pd.read_csv(carpeta/"resultados.csv"));resumenes.append(r)
        anios.append(pd.read_csv(carpeta/"resultados_por_anio.csv"))
    t=pd.concat(tablas,ignore_index=True);t.to_csv(DESTINO/"resultados.csv",index=False)
    pd.concat(anios,ignore_index=True).to_csv(DESTINO/"resultados_por_anio.csv",index=False)
    lectura=[]
    for (n,h,adaptador),g in t.groupby(["historia","horizonte","adaptador"]):
        g=g.set_index("metodo");referencias=g.drop(index="hgb_proporcion")
        mejor=referencias.mae.idxmin();error=float(g.loc["hgb_proporcion","mae"]);base=float(g.loc[mejor,"mae"])
        lectura.append({"historia":int(n),"horizonte":int(h),"adaptador":adaptador,"ejemplos":int(g.loc["hgb_proporcion","ejemplos"]),
            "mae_modelo":error,"mejor_base":mejor,"mae_base":base,"mejora_pct":100*(1-error/base) if base else None,
            "mase_modelo":float(g.loc["hgb_proporcion","mase_macro_cuenta"])})
    predicciones=[]
    for r in resumenes:
        a=r["predicciones"]
        if sha256(RAIZ/a["ruta"])!=a["sha256"]: raise ValueError("Predicciones externas alteradas")
        predicciones.append(pd.read_parquet(RAIZ/a["ruta"]))
    p=pd.concat(predicciones,ignore_index=True)
    for h in (1,3,6):
        for adaptador in p.adaptador.unique():
            grupos=[p[p.historia.eq(n)&p.horizonte.eq(h)&p.adaptador.eq(adaptador)] for n in (3,6,12)]
            meses=set.intersection(*(set(g.mes_objetivo) for g in grupos))
            for n,g in zip((3,6,12),grupos):
                g=g[g.mes_objetivo.isin(meses)]
                for col in [c for c in g if c.endswith("_centavos") and c not in ("objetivo_centavos","escala_ingresos_centavos")]:
                    comunes.append({"historia":n,"horizonte":h,"adaptador":adaptador,"metodo":col.removesuffix("_centavos"),
                        "ejemplos":len(g),"mae":float((g.objetivo_centavos-g[col]).abs().mean())/100})
    pd.DataFrame(comunes).to_csv(DESTINO/"origenes_comunes.csv",index=False)
    principal=[f for f in lectura if f["adaptador"]=="principal"]
    ganan=sum(f["mejora_pct"]>0 for f in principal)
    guardar_json(DESTINO/"conclusiones.json",{"manifest_sha256":sha256(DESTINO/"manifest.json"),"experimentos":resumenes,
        "lectura":lectura,"conclusiones":[f"El adaptador principal mejora la mejor referencia en {ganan} de {len(principal)} combinaciones.",
             "Caso temporal de una cuenta, no evidencia poblacional ni prueba de transferencia a Colombia.",
             "Edad de cuenta e identificación de cargos/intereses requieren proxies explícitos.",
             "No se entrenó ni ajustó el modelo con MoneyData; no se evaluaron intervalos ni tiempos de metas.",
             "Prueba y 1998 de Berka permanecen reservados."]})
    print(pd.DataFrame(principal).to_string(index=False))


def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--preparar",action="store_true");g.add_argument("--historia",type=int,choices=(3,6,12));g.add_argument("--resumir",action="store_true")
    a=p.parse_args()
    if a.preparar: preparar()
    elif a.historia: evaluar_historia(a.historia)
    else: resumir()

if __name__=="__main__":main()
