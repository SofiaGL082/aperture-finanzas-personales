"""Comparación de historias cortas con cohortes propias y comunes.

python -B -m investigacion.comparar_historial --construir
python -B -m investigacion.comparar_historial --historia 3  # repetir 6,12,24
python -B -m investigacion.comparar_historial --resumir
"""
import argparse
import json
import platform
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import sklearn

from investigacion.comun import (RAIZ, ORIGEN, cargar_division, ids_desarrollo,
    leer_cuentas, leer_transacciones, preparar_transacciones, hash_division, sha256)
from investigacion.eda_berka import serie_mensual
from investigacion.historial import HISTORIAS, HORIZONTES, atributos_historia, construir_historia
from investigacion.modelos import (crear_modelo, division_interna, metricas,
    bootstrap_por_cuenta, REJILLA_RIDGE, FIN_ENTRENAMIENTO, FIN_VALIDACION)
from investigacion.normalizacion import mae_macro, SERIES_MONETARIAS

DESTINO = RAIZ / "reports/historial_berka"
REJILLA = [{"learning_rate": lr, "max_leaf_nodes": hojas, "l2_regularization": 1.}
           for lr in (.03,.1) for hojas in (15,31)]
CLAVES = ["account_id", "mes_objetivo"]


def guardar_json(ruta, valor):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(valor, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def construir():
    division = cargar_division()
    ids = ids_desarrollo(division)
    cuentas = leer_cuentas(ORIGEN)
    cuentas = cuentas[cuentas.account_id.isin(ids)].copy()
    datos = preparar_transacciones(leer_transacciones(ORIGEN), ids, division["corte_temporal_desarrollo"])
    panel = serie_mensual(datos, division["corte_temporal_desarrollo"])
    ahora = datetime.now(timezone.utc)
    carpeta = RAIZ / "data/processed/berka" / ahora.strftime("historial_%Y%m%dT%H%M%S%fZ")
    carpeta.mkdir(parents=True, exist_ok=False)
    manifiesto = {"fecha_utc": ahora.isoformat(), "division_sha256": hash_division(),
                  "fuentes_sha256": division["fuentes_sha256"], "artefactos": {}, "conteos": [],
                  "versiones": {"python": platform.python_version(), "pandas": pd.__version__, "sklearn": sklearn.__version__},
                  "codigo_sha256": {n: sha256(RAIZ/n) for n in ("investigacion/historial.py", "investigacion/comparar_historial.py", "docs/protocolo_historial.md")}}
    for n in HISTORIAS:
        print(f"Construyendo historia {n}", flush=True)
        manifiesto["artefactos"][str(n)] = {}
        for grupo, inicio, fin in (("entrenamiento","1993-01","1996-12"),("validacion","1997-01","1997-12")):
            permitidas = set(division["cuentas"][grupo])
            t = construir_historia(panel[panel.account_id.isin(permitidas)], cuentas[cuentas.account_id.isin(permitidas)], inicio, fin, n)
            escala = np.isfinite(t.escala_ingresos) & t.escala_ingresos.gt(0)
            for h in HORIZONTES:
                suficientes = t.historia_observada
                evaluables = suficientes & t[f"objetivo_{h}"].notna()
                manifesto_fila = {"historia":n,"grupo":grupo,"horizonte":h,"candidatos":len(t),
                    "historia_insuficiente_o_hueco":int((~suficientes).sum()),
                    "historia_suficiente_objetivo_ausente":int((suficientes & ~evaluables).sum()),
                    "evaluables_sin_escala":int((evaluables & ~escala).sum()),
                    "utilizables":int((evaluables & escala).sum()),
                    "cuentas_utilizables":int(t.loc[evaluables & escala,"account_id"].nunique())}
                manifiesto["conteos"].append(manifesto_fila)
            t = t[t.historia_observada].copy()
            if not set(t.account_id) <= permitidas:
                raise ValueError("Cuenta fuera de partición")
            if t.mes_objetivo.max() > fin or (t.mes_origen >= t.mes_objetivo).any():
                raise ValueError("Origen o corte inválido")
            archivo = carpeta / f"historia_{n}_{grupo}.parquet"
            t.to_parquet(archivo,index=False)
            manifiesto["artefactos"][str(n)][grupo] = {"ruta":str(archivo.relative_to(RAIZ)),"sha256":sha256(archivo)}
    manifiesto["parametros_comunes_preexistentes"] = json.loads((RAIZ/"reports/normalizacion_berka/resumen.json").read_text(encoding="utf-8"))["horizontes"]
    manifiesto["parametros_comunes_fuente_sha256"] = sha256(RAIZ/"reports/normalizacion_berka/resumen.json")
    guardar_json(DESTINO/"manifest.json", manifiesto)
    guardar_json(carpeta/"manifest.json", manifiesto)
    pd.DataFrame(manifiesto["conteos"]).to_csv(DESTINO/"conteos.csv",index=False)


def cargar():
    division = cargar_division()
    m = json.loads((DESTINO/"manifest.json").read_text(encoding="utf-8"))
    if m["division_sha256"] != hash_division():
        raise ValueError("División modificada")
    datos = {}
    for n in HISTORIAS:
        datos[n] = {}
        for grupo, fin in (("entrenamiento",FIN_ENTRENAMIENTO),("validacion",FIN_VALIDACION)):
            a = m["artefactos"][str(n)][grupo]
            p = RAIZ/a["ruta"]
            if sha256(p) != a["sha256"]:
                raise ValueError("Artefacto modificado")
            t = pd.read_parquet(p)
            if not set(t.account_id) <= set(division["cuentas"][grupo]) or (pd.PeriodIndex(t.mes_objetivo,freq="M") > fin).any():
                raise ValueError("Datos reservados o fuera de partición")
            datos[n][grupo] = t
    return datos,m


def elegibles(t,h):
    mascara = t[f"objetivo_{h}"].notna() & np.isfinite(t.escala_ingresos) & t.escala_ingresos.gt(0)
    return t.loc[mascara].assign(y=t.loc[mascara,f"objetivo_{h}"]).copy()


def cohorte_comun(datos, grupo, h):
    llaves = None
    for n in HISTORIAS:
        indice = pd.MultiIndex.from_frame(elegibles(datos[n][grupo],h)[CLAVES])
        llaves = indice if llaves is None else llaves.intersection(indice)
    return llaves


def transformar(t,atributos,proporcion):
    x = t[atributos].astype(float).copy()
    if proporcion:
        monetarias = [c for c in atributos if c.startswith(tuple(s+"_" for s in SERIES_MONETARIAS))]
        x[monetarias] = x[monetarias].div(t.escala_ingresos,axis=0)
    return x


def predecir(tipo,parametros,tr,va,atributos,proporcion):
    divisor = tr.escala_ingresos.to_numpy(float) if proporcion else np.ones(len(tr))
    multiplicador = va.escala_ingresos.to_numpy(float) if proporcion else np.ones(len(va))
    modelo = crear_modelo(tipo,parametros)
    modelo.fit(transformar(tr,atributos,proporcion),tr.y.to_numpy(float)/divisor)
    return modelo.predict(transformar(va,atributos,proporcion))*multiplicador


def bases(t,n,h):
    pred = {"cero": np.zeros(len(t)),"ultimo_mes":t.flujo_neto_lag_1.to_numpy(float)*h}
    for w in (3,6,12):
        if w <= n:
            for medida in ("media","mediana"):
                pred[f"{medida}_{w}"] = t[f"flujo_neto_{medida}_{w}"].to_numpy(float)*h
    if n >=12:
        pred["estacional"] = t[f"estacional_{h}"].to_numpy(float)
    return pred


def ejecutar_historia(n):
    datos,m = cargar()
    atributos = atributos_historia(n)
    salida = DESTINO/f"historia_{n}"
    salida.mkdir(parents=True,exist_ok=True)
    carpeta = (RAIZ/m["artefactos"][str(n)]["entrenamiento"]["ruta"]).parent
    resumenes, tablas = [],[]
    for h in HORIZONTES:
        for cohorte in ("propia","comun"):
            tr,va = [elegibles(datos[n][g],h) for g in ("entrenamiento","validacion")]
            if cohorte == "comun":
                for grupo in ("entrenamiento","validacion"):
                    indice = cohorte_comun(datos,grupo,h)
                    t = tr if grupo == "entrenamiento" else va
                    t = t[pd.MultiIndex.from_frame(t[CLAVES]).isin(indice)].copy()
                    if grupo == "entrenamiento": tr=t
                    else: va=t
                escala24 = datos[24]["validacion"].set_index(CLAVES).escala_mase
                va["escala_mase"] = escala24.reindex(pd.MultiIndex.from_frame(va[CLAVES])).to_numpy()
            fintr = pd.PeriodIndex(tr.mes_objetivo,freq="M")+(h-1)
            finva = pd.PeriodIndex(va.mes_objetivo,freq="M")+(h-1)
            if (fintr>FIN_ENTRENAMIENTO).any() or (finva>FIN_VALIDACION).any():
                raise ValueError("Etiqueta acumulada fuera de corte")
            ajuste,interna = division_interna(tr,h)
            if not len(ajuste) or not len(interna) or not len(va):
                raise ValueError("Partición vacía")
            predicciones = bases(va,n,h)
            seleccion = {}
            for tipo,rejilla in (("ridge",REJILLA_RIDGE),("hgb",REJILLA)):
                for proporcion in (False,True):
                    nombre = tipo+("_proporcion" if proporcion else "_absoluto")
                    print(f"Historia {n}, horizonte {h}, {cohorte}: {nombre}",flush=True)
                    if cohorte == "propia":
                        intentos = []
                        for parametros in rejilla:
                            p = predecir(tipo,parametros,ajuste,interna,atributos,proporcion)
                            error = mae_macro(interna.account_id,np.abs(interna.y.to_numpy(float)-p))/100
                            intentos.append({"parametros":parametros,"mae_macro_interno":error})
                        parametros = min(intentos,key=lambda r:r["mae_macro_interno"])["parametros"]
                    else:
                        previo = next(r for r in m["parametros_comunes_preexistentes"] if r["horizonte"]==h)
                        parametros = previo["seleccion"][nombre]["parametros"]
                        intentos = []
                    seleccion[nombre] = {"parametros":parametros,"intentos":intentos}
                    predicciones[nombre] = predecir(tipo,parametros,tr,va,atributos,proporcion)
            y = va.y.to_numpy(float)
            tabla = pd.DataFrame([{"historia":n,"horizonte":h,"cohorte":cohorte,"metodo":nombre,
                "ejemplos":len(va),"cuentas":int(va.account_id.nunique()),
                **metricas(y,p,va.escala_ingresos.to_numpy(float),float(np.abs(y).mean()),va.account_id.to_numpy(),va.escala_mase.to_numpy(float))}
                for nombre,p in predicciones.items()])
            lineas = tabla[~tabla.metodo.isin(seleccion)]
            referencia = lineas.loc[lineas.mae_macro_cuenta.idxmin(),"metodo"]
            mejor = tabla[tabla.metodo.isin(seleccion)].sort_values("mae_macro_cuenta").iloc[0].metodo
            comparaciones = {nombre:bootstrap_por_cuenta(va.account_id.to_numpy(),np.abs(y-predicciones[nombre]),np.abs(y-predicciones[referencia])) for nombre in seleccion}
            auditoria = va[CLAVES+["mes_origen"]].copy()
            auditoria["objetivo_centavos"] = y
            for nombre,p in predicciones.items(): auditoria[nombre+"_centavos"] = p
            archivo = carpeta/f"predicciones_{n}_{h}_{cohorte}.parquet"
            auditoria.to_parquet(archivo,index=False)
            resumenes.append({"historia":n,"horizonte":h,"cohorte":cohorte,"n_atributos":len(atributos),
                "ejemplos_entrenamiento":len(tr),"cuentas_entrenamiento":int(tr.account_id.nunique()),
                "ejemplos_validacion":len(va),"cuentas_validacion":int(va.account_id.nunique()),
                "mejor_base":referencia,"mejor_modelo":mejor,"seleccion":seleccion,"comparaciones_exploratorias":comparaciones,
                "predicciones":{"ruta":str(archivo.relative_to(RAIZ)),"sha256":sha256(archivo)}})
            tablas.append(tabla)
            pd.concat(tablas,ignore_index=True).to_csv(salida/"resultados.csv",index=False)
            guardar_json(salida/"resumen.json",{"manifest_sha256":sha256(DESTINO/"manifest.json"),"resultados":resumenes})


def resumir():
    tablas,resumenes = [],[]
    for n in HISTORIAS:
        r = json.loads((DESTINO/f"historia_{n}/resumen.json").read_text(encoding="utf-8"))
        if r["manifest_sha256"] != sha256(DESTINO/"manifest.json") or len(r["resultados"])!=6:
            raise ValueError("Experimentos incompletos o de otra construcción")
        resumenes.extend(r["resultados"])
        tablas.append(pd.read_csv(DESTINO/f"historia_{n}/resultados.csv"))
    tabla = pd.concat(tablas,ignore_index=True)
    tabla.to_csv(DESTINO/"resultados_validacion.csv",index=False)
    minimos = []
    for cohorte in ("propia","comun"):
        for h in HORIZONTES:
            for nombre in ("ridge_absoluto","ridge_proporcion","hgb_absoluto","hgb_proporcion"):
                favorables = [r["historia"] for r in resumenes if r["cohorte"]==cohorte and r["horizonte"]==h and r["comparaciones_exploratorias"][nombre]["ic95"][1]<0]
                minimos.append({"cohorte":cohorte,"horizonte":h,"metodo":nombre,"minima_historia_favorable_exploratoria":min(favorables) if favorables else None})
    diferencias = []
    for h in HORIZONTES:
        referencia = next(r for r in resumenes if r["historia"]==24 and r["horizonte"]==h and r["cohorte"]=="comun")
        a = referencia["predicciones"]
        if sha256(RAIZ/a["ruta"])!=a["sha256"]: raise ValueError("Predicciones alteradas")
        p24 = pd.read_parquet(RAIZ/a["ruta"])
        for n in (3,6,12):
            r = next(r for r in resumenes if r["historia"]==n and r["horizonte"]==h and r["cohorte"]=="comun")
            a=r["predicciones"]
            if sha256(RAIZ/a["ruta"])!=a["sha256"]: raise ValueError("Predicciones alteradas")
            p = pd.read_parquet(RAIZ/a["ruta"])
            pares = p.merge(p24,on=CLAVES,validate="one_to_one",suffixes=("","_24"))
            if len(pares)!=len(p24) or len(pares)!=len(p) or not np.array_equal(pares.objetivo_centavos,pares.objetivo_centavos_24):
                raise ValueError("Cohortes comunes u objetivos no coinciden")
            for nombre in ("ridge_absoluto","ridge_proporcion","hgb_absoluto","hgb_proporcion"):
                c=nombre+"_centavos"
                diferencia=bootstrap_por_cuenta(pares.account_id,np.abs(pares.objetivo_centavos-pares[c]),np.abs(pares.objetivo_centavos-pares[c+"_24"]))
                diferencias.append({"historia":n,"horizonte":h,"metodo":nombre,"menos_historia_24":diferencia})
    guardar_json(DESTINO/"conclusiones.json",{"manifest_sha256":sha256(DESTINO/"manifest.json"),"minimos_exploratorios":minimos,
        "comparaciones_historia_comun":diferencias,"experimentos":resumenes,
        "limitaciones":["Validación reutilizada; selección y múltiples comparaciones, sin confirmación independiente.",
                        "Historia disponible no equivale a antigüedad de usuario; cohorte común contiene cuentas maduras.",
                        "Cohortes propias cambian población y entrenamiento; usar análisis común para comparación controlada.",
                        "No se demuestra transferencia a Colombia, cobertura calibrada ni tiempo hasta meta.",
                        "Prueba y 1998 siguen excluidos."]})
    import plotly.express as px
    curva = tabla[tabla.metodo.isin(["cero","hgb_absoluto","hgb_proporcion","ridge_absoluto","ridge_proporcion"])]
    fig=px.line(curva,x="historia",y="mae_macro_cuenta",color="metodo",facet_col="horizonte",facet_row="cohorte",markers=True,
                labels={"historia":"Meses de historial","mae_macro_cuenta":"MAE por cuenta (unidad original)"})
    fig.update_layout(template="plotly_white",title="Historias de Berka: validación exploratoria, prueba reservada")
    fig.write_html(DESTINO/"curva_historial.html",include_plotlyjs=True)
    print(tabla[tabla.metodo.str.startswith("hgb")|tabla.metodo.eq("cero")][["historia","horizonte","cohorte","metodo","mae_macro_cuenta"]].to_string(index=False))


def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--construir",action="store_true")
    g.add_argument("--historia",type=int,choices=HISTORIAS)
    g.add_argument("--resumir",action="store_true")
    a=p.parse_args()
    if a.construir: construir()
    elif a.historia: ejecutar_historia(a.historia)
    else: resumir()

if __name__=="__main__": main()
