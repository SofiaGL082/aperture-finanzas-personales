"""CQR con cuentas y periodos separados; no abre prueba ni 1998.

python -B -m investigacion.calibracion --historia 3  # repetir 6 y 12
python -B -m investigacion.calibracion --resumir
"""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from investigacion.comun import RAIZ, cargar_division, hash_division, sha256
from investigacion.comparar_historial import cargar, guardar_json, transformar, REJILLA
from investigacion.historial import atributos_historia, HORIZONTES
from investigacion.modelos import crear_modelo, division_interna
from investigacion.normalizacion import mae_macro

RUTA_DIVISION=RAIZ/"investigacion/protocolo/calibracion_cuentas_v1.json"
DESTINO=RAIZ/"reports/calibracion_berka"
SEMILLA=20261212
ALFA=.2
FIN_AJUSTE=pd.Period("1995-12","M")
CODIGO=("investigacion/calibracion.py","investigacion/comparar_historial.py",
        "investigacion/historial.py","investigacion/modelos.py","docs/protocolo_calibracion.md")


def comprobar_division(original,nueva):
    ajuste=set(nueva["ajuste"]); calibracion=set(nueva["calibracion"])
    if len(ajuste)!=len(nueva["ajuste"]) or len(calibracion)!=len(nueva["calibracion"]):
        raise ValueError("IDs duplicados")
    if ajuste & calibracion or ajuste | calibracion != set(original["cuentas"]["entrenamiento"]):
        raise ValueError("División de ajuste/calibración inválida")
    if (ajuste | calibracion) & set(original["cuentas"]["prueba"]+original["cuentas"]["validacion"]):
        raise ValueError("Cuentas reservadas en ajuste o calibración")


def seleccionar_cuentas(t):
    if t.duplicated(["account_id","mes_objetivo"]).any():
        raise ValueError("Cuenta/mes duplicado")
    if not len(t): raise ValueError("Calibración vacía")
    x=t.copy()
    x["hash_origen"]=[hashlib.sha256(f"{SEMILLA}:{int(a)}:{m}".encode()).hexdigest() for a,m in zip(x.account_id,x.mes_objetivo)]
    return x.sort_values(["account_id","hash_origen"]).drop_duplicates("account_id").index


def correccion_conformal(scores, alfa=ALFA):
    valores=np.asarray(scores,float)
    if not 0<alfa<1 or not len(valores) or not np.isfinite(valores).all() or (valores<0).any():
        raise ValueError("Scores o nivel inválidos")
    k=math.ceil((len(valores)+1)*(1-alfa))
    if k>len(valores): raise ValueError("No hay suficientes cuentas para corrección finita")
    return float(np.sort(valores)[k-1]),k


def puntajes(y,inferior,superior):
    return np.maximum.reduce([np.asarray(inferior)-np.asarray(y),np.asarray(y)-np.asarray(superior),np.zeros(len(y))])


def filtrar(t,ids,inicio,fin,h):
    x=t[t.account_id.isin(ids) & t.mes_objetivo.ge(inicio) & t.mes_objetivo.le(fin)].copy()
    termina=pd.PeriodIndex(x.mes_objetivo,freq="M")+(h-1)
    corte=np.asarray(termina<=pd.Period(fin,"M"))
    etiqueta=x[f"objetivo_{h}"].notna().to_numpy()
    escala=(np.isfinite(x.escala_ingresos) & x.escala_ingresos.gt(0)).to_numpy()
    conteo={"con_historia_en_periodo":len(x),"cruzan_fin_periodo":int((~corte).sum()),
            "objetivo_ausente_dentro_periodo":int((corte & ~etiqueta).sum()),
            "escala_invalida_evaluable":int((corte & etiqueta & ~escala).sum())}
    x=x.loc[corte & etiqueta & escala].copy()
    x["y"]=x[f"objetivo_{h}"].to_numpy(float)
    conteo.update(ejemplos=len(x),cuentas=int(x.account_id.nunique()))
    if not len(x): raise ValueError("Partición vacía")
    return x,conteo


def ajustar(tipo,tr,va,atributos,prop,parametros,cuantil=None):
    escala=tr.escala_ingresos.to_numpy(float) if prop else np.ones(len(tr))
    factor=va.escala_ingresos.to_numpy(float) if prop else np.ones(len(va))
    modelo=crear_modelo(tipo,parametros,cuantil=cuantil)
    modelo.fit(transformar(tr,atributos,prop),tr.y.to_numpy(float)/escala)
    return modelo.predict(transformar(va,atributos,prop))*factor


def metricas_intervalo(t,inferior,superior):
    y=t.y.to_numpy(float); inferior=np.asarray(inferior); superior=np.asarray(superior)
    if not np.isfinite(inferior).all() or not np.isfinite(superior).all() or (superior<inferior).any():
        raise ValueError("Intervalo inválido")
    dentro=(y>=inferior)&(y<=superior)
    ancho=superior-inferior
    score=ancho+2/ALFA*np.maximum(inferior-y,0)+2/ALFA*np.maximum(y-superior,0)
    filas=pd.DataFrame({"cuenta":t.account_id.to_numpy(),"dentro":dentro.astype(float),"ancho":ancho,"score":score})
    cuentas=filas.groupby("cuenta").mean()
    c=cuentas.dentro.to_numpy()
    rng=np.random.default_rng(SEMILLA)
    replicas=c[rng.integers(0,len(c),size=(2000,len(c)))].mean(axis=1)
    cobertura=float(c.mean())
    return {"cobertura_global":float(dentro.mean()),"cobertura_macro_cuenta":cobertura,
            "ic95_cobertura_macro":np.quantile(replicas,[.025,.975]).tolist(),
            "ancho_medio":float(ancho.mean())/100,"ancho_mediano":float(np.median(ancho))/100,
            "ancho_macro_cuenta":float(cuentas.ancho.mean())/100,
            "interval_score_macro":float(cuentas.score.mean())/100,
            "alcanza80_macro":cobertura>=.8,"cerca80_macro":.77<=cobertura<=.83}


def ejecutar_historia(n):
    datos,manifest=cargar()
    original=cargar_division()
    division=json.loads(RUTA_DIVISION.read_text(encoding="utf-8"))
    comprobar_division(original,division)
    if division["division_original_sha256"]!=hash_division(): raise ValueError("División original cambiada")
    permutados=np.random.default_rng(SEMILLA).permutation(sorted(original["cuentas"]["entrenamiento"]))
    if sorted(permutados[:540].tolist())!=division["calibracion"] or len(division["ajuste"])!=2160:
        raise ValueError("Subdivisión no reproducible con la semilla fijada")
    atributos=atributos_historia(n)
    ahora=datetime.now(timezone.utc)
    carpeta=RAIZ/"data/processed/berka"/ahora.strftime(f"calibracion_historia{n}_%Y%m%dT%H%M%S%fZ")
    carpeta.mkdir(parents=True,exist_ok=False)
    salida=DESTINO/f"historia_{n}"
    salida.mkdir(parents=True,exist_ok=True)
    resumen={"fecha_utc":ahora.isoformat(),"historia":n,"division_sha256":sha256(RUTA_DIVISION),
             "manifest_ejemplos_sha256":sha256(RAIZ/"reports/historial_berka/manifest.json"),
             "codigo_sha256":{c:sha256(RAIZ/c) for c in CODIGO},"versiones":manifest["versiones"],"experimentos":[]}
    filas=[]; meses=[]
    for h in HORIZONTES:
        tr,ct=filtrar(datos[n]["entrenamiento"],division["ajuste"],"1993-01","1995-12",h)
        cal,cc=filtrar(datos[n]["entrenamiento"],division["calibracion"],"1996-01","1996-12",h)
        va,cv=filtrar(datos[n]["validacion"],original["cuentas"]["validacion"],"1997-01","1997-12",h)
        if set(tr.account_id)&set(cal.account_id) or set(va.account_id)&set(tr.account_id) or set(va.account_id)&set(cal.account_id):
            raise ValueError("Solapamiento entre cuentas")
        ajuste,interna=division_interna(tr,h,pd.Period("1995-06","M"),FIN_AJUSTE)
        if not len(ajuste) or not len(interna): raise ValueError("Selección interna vacía")
        for prop in (False,True):
            nombre="hgb_proporcion" if prop else "hgb_absoluto"
            print(f"Calibrando historia {n}, horizonte {h}: {nombre}",flush=True)
            intentos=[]
            for parametros in REJILLA:
                p=ajustar("hgb",ajuste,interna,atributos,prop,parametros)
                intentos.append({"parametros":parametros,"mae_macro_interno":mae_macro(interna.account_id,np.abs(interna.y.to_numpy(float)-p))/100})
            parametros=min(intentos,key=lambda x:x["mae_macro_interno"])["parametros"]
            juntas=pd.concat([cal,va],ignore_index=True)
            limites=[ajustar("hgb",tr,juntas,atributos,prop,parametros,cuantil=q) for q in (.1,.9)]
            inferior=np.minimum(*limites); superior=np.maximum(*limites)
            cruces=int((limites[0]>limites[1]).sum())
            lc,lv=inferior[:len(cal)],inferior[len(cal):]
            uc,uv=superior[:len(cal)],superior[len(cal):]
            cal=cal.reset_index(drop=True); va=va.reset_index(drop=True)
            factor_cal=cal.escala_ingresos.to_numpy(float) if prop else np.ones(len(cal))
            scores=puntajes(cal.y.to_numpy(float),lc,uc)/factor_cal
            elegidos=seleccionar_cuentas(cal)
            correccion,k=correccion_conformal(scores[elegidos])
            factor_va=va.escala_ingresos.to_numpy(float) if prop else np.ones(len(va))
            lfinal=lv-correccion*factor_va; ufinal=uv+correccion*factor_va
            antes=metricas_intervalo(va,lv,uv); despues=metricas_intervalo(va,lfinal,ufinal)
            for estado,resultado in (("sin_calibrar",antes),("calibrado",despues)):
                filas.append({"historia":n,"horizonte":h,"metodo":nombre,"estado":estado,**resultado})
            for mes,g in va.groupby("mes_objetivo"):
                idx=g.index.to_numpy()
                for estado,lo,hi in (("sin_calibrar",lv,uv),("calibrado",lfinal,ufinal)):
                    s=metricas_intervalo(g,lo[idx],hi[idx])
                    meses.append({"historia":n,"horizonte":h,"metodo":nombre,"estado":estado,"mes_objetivo":mes,"ejemplos":len(g),"cobertura_macro_cuenta":s["cobertura_macro_cuenta"]})
            archivos={}
            for grupo,t,lo,hi in (("calibracion",cal,lc,uc),("validacion",va,lv,uv)):
                auditoria=t[["account_id","mes_origen","mes_objetivo"]].copy()
                auditoria["objetivo_centavos"]=t.y.to_numpy(float)
                auditoria["escala_ingresos_centavos"]=t.escala_ingresos.to_numpy(float)
                auditoria["inferior_sin_calibrar"]=lo; auditoria["superior_sin_calibrar"]=hi
                factor=t.escala_ingresos.to_numpy(float) if prop else np.ones(len(t))
                auditoria["inferior_calibrado"]=lo-correccion*factor
                auditoria["superior_calibrado"]=hi+correccion*factor
                if grupo=="calibracion":
                    auditoria["score_unidad_modelo"]=scores
                    auditoria["seleccionado_por_cuenta"]=auditoria.index.isin(elegidos)
                archivo=carpeta/f"{grupo}_{h}_{nombre}.parquet"
                auditoria.to_parquet(archivo,index=False)
                archivos[grupo]={"ruta":str(archivo.relative_to(RAIZ)),"sha256":sha256(archivo)}
            resumen["experimentos"].append({"historia":n,"horizonte":h,"metodo":nombre,
                "conteos":{"ajuste":ct,"calibracion":cc,"validacion":cv},
                "seleccion_interna":{"ejemplos_ajuste":len(ajuste),"ejemplos_evaluacion":len(interna),"parametros":parametros,"intentos":intentos},
                "cuantiles_cruzados_ordenados":cruces,"correccion":correccion,"unidad_correccion":"proporcion_ingreso" if prop else "centavos_originales",
                "cuentas_scores":len(elegidos),"rango_cuantil":k,"antes":antes,"despues":despues,"artefactos":archivos})
            guardar_json(salida/"resumen.json",resumen)
            pd.DataFrame(filas).to_csv(salida/"cobertura.csv",index=False)
            pd.DataFrame(meses).to_csv(salida/"cobertura_por_mes.csv",index=False)


def resumir():
    experimentos=[]; tablas=[]; meses=[]; fuentes={}
    for n in (3,6,12):
        p=DESTINO/f"historia_{n}/resumen.json"
        r=json.loads(p.read_text(encoding="utf-8"))
        if r["division_sha256"]!=sha256(RUTA_DIVISION) or len(r["experimentos"])!=6:
            raise ValueError("Experimentos incompletos o división diferente")
        fuentes[str(n)]=sha256(p)
        experimentos.extend(r["experimentos"])
        tablas.append(pd.read_csv(DESTINO/f"historia_{n}/cobertura.csv"))
        meses.append(pd.read_csv(DESTINO/f"historia_{n}/cobertura_por_mes.csv"))
    t=pd.concat(tablas,ignore_index=True)
    t.to_csv(DESTINO/"cobertura_validacion.csv",index=False)
    pd.concat(meses,ignore_index=True).to_csv(DESTINO/"cobertura_por_mes.csv",index=False)
    despues=[e for e in experimentos if e["despues"]["alcanza80_macro"]]
    cerca=[e for e in experimentos if e["despues"]["cerca80_macro"]]
    guardar_json(DESTINO/"conclusiones.json",{"division_sha256":sha256(RUTA_DIVISION),"resumenes_sha256":fuentes,
        "nivel_nominal":.8,"experimentos":experimentos,
        "conclusiones":[f"{len(despues)} de {len(experimentos)} variantes alcanzan al menos 80% de cobertura macro en validación.",
                        f"{len(cerca)} de {len(experimentos)} variantes quedan entre 77% y 83%.",
                        "Se informa toda variante; no se retoca la corrección después de observar validación."],
        "limitaciones":["División establecida después de exploración previa; no es confirmación independiente.",
                        "Deriva temporal y dependencia: no se garantiza cobertura exacta ni por usuario.",
                        "Una observación por cuenta calibra cobertura marginal, no simultánea de todas las fechas.",
                        "No se ha integrado en la app ni evaluado tiempo hasta meta.","Prueba y 1998 siguen reservados."]})
    print(t[["historia","horizonte","metodo","estado","cobertura_macro_cuenta","ancho_mediano"]].to_string(index=False))


def main():
    p=argparse.ArgumentParser(); g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--historia",type=int,choices=(3,6,12)); g.add_argument("--resumir",action="store_true")
    a=p.parse_args()
    if a.historia: ejecutar_historia(a.historia)
    else: resumir()

if __name__=="__main__": main()
