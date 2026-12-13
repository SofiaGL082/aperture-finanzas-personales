"""Auditoría independiente de artefactos CQR, sin entrenar ni usar prueba."""
import json
import math
import hashlib
import numpy as np
import pandas as pd
from investigacion.comun import RAIZ,cargar_division,sha256
from investigacion.comparar_historial import guardar_json
from investigacion.calibracion import DESTINO,RUTA_DIVISION,comprobar_division,ALFA,SEMILLA


def ejecutar():
    original=cargar_division()
    division=json.loads(RUTA_DIVISION.read_text(encoding="utf-8"))
    comprobar_division(original,division)
    ruta=DESTINO/"conclusiones.json"
    r=json.loads(ruta.read_text(encoding="utf-8"))
    verificadas=0; registros=0; lectura=[]
    for e in r["experimentos"]:
        grupos={}
        for grupo,a in e["artefactos"].items():
            archivo=RAIZ/a["ruta"]
            if sha256(archivo)!=a["sha256"]: raise ValueError("Artefacto alterado")
            t=pd.read_parquet(archivo)
            ids=division["calibracion"] if grupo=="calibracion" else original["cuentas"]["validacion"]
            anio="1996" if grupo=="calibracion" else "1997"
            if not set(t.account_id)<=set(ids): raise ValueError("Cuenta fuera de grupo")
            if not t.mes_objetivo.str.startswith(anio).all(): raise ValueError("Periodo incorrecto")
            fin=pd.PeriodIndex(t.mes_objetivo,freq="M")+e["horizonte"]-1
            if (fin>pd.Period(anio+"-12","M")).any(): raise ValueError("Objetivo fuera del periodo")
            if (t.inferior_calibrado>t.inferior_sin_calibrar+1e-8).any() or (t.superior_calibrado<t.superior_sin_calibrar-1e-8).any():
                raise ValueError("El intervalo se estrechó")
            grupos[grupo]=t; registros+=len(t)
        cal=grupos["calibracion"]
        factor=cal.escala_ingresos_centavos.to_numpy() if e["metodo"]=="hgb_proporcion" else np.ones(len(cal))
        s=np.maximum.reduce([cal.inferior_sin_calibrar.to_numpy()-cal.objetivo_centavos.to_numpy(),
                             cal.objetivo_centavos.to_numpy()-cal.superior_sin_calibrar.to_numpy(),np.zeros(len(cal))])/factor
        np.testing.assert_allclose(s,cal.score_unidad_modelo,rtol=1e-12,atol=1e-8)
        seleccion=cal[cal.seleccionado_por_cuenta]
        if seleccion.account_id.duplicated().any() or len(seleccion)!=cal.account_id.nunique(): raise ValueError("Selección no es por cuenta")
        tmp=cal[["account_id","mes_objetivo"]].copy()
        tmp["hash"]=[hashlib.sha256(f"{SEMILLA}:{int(a)}:{m}".encode()).hexdigest() for a,m in zip(tmp.account_id,tmp.mes_objetivo)]
        esperados=tmp.sort_values(["account_id","hash"]).drop_duplicates("account_id")
        if set(zip(esperados.account_id,esperados.mes_objetivo))!=set(zip(seleccion.account_id,seleccion.mes_objetivo)):
            raise ValueError("Orígenes elegidos no coinciden con hash")
        k=math.ceil((len(seleccion)+1)*(1-ALFA))
        q=np.sort(s[cal.seleccionado_por_cuenta])[k-1]
        if not np.isclose(q,e["correccion"],rtol=1e-12,atol=1e-8): raise ValueError("Corrección no reproducida")
        va=grupos["validacion"]
        factor=va.escala_ingresos_centavos.to_numpy() if e["metodo"]=="hgb_proporcion" else np.ones(len(va))
        np.testing.assert_allclose(va.inferior_calibrado,va.inferior_sin_calibrar-q*factor,rtol=1e-12,atol=1e-8)
        np.testing.assert_allclose(va.superior_calibrado,va.superior_sin_calibrar+q*factor,rtol=1e-12,atol=1e-8)
        dentro=va.objetivo_centavos.between(va.inferior_calibrado,va.superior_calibrado)
        cobertura=pd.DataFrame({"cuenta":va.account_id,"dentro":dentro}).groupby("cuenta").dentro.mean().mean()
        if not np.isclose(cobertura,e["despues"]["cobertura_macro_cuenta"],rtol=1e-12): raise ValueError("Cobertura no reproducida")
        verificadas+=1
        lectura.append({"historia":e["historia"],"horizonte":e["horizonte"],"metodo":e["metodo"],
            "cuentas_calibracion":e["cuentas_scores"],"cuentas_validacion":e["conteos"]["validacion"]["cuentas"],
            "cobertura_antes":e["antes"]["cobertura_macro_cuenta"],"cobertura_despues":float(cobertura),
            "ic95_despues":e["despues"]["ic95_cobertura_macro"],
            "ancho_mediano_antes":e["antes"]["ancho_mediano"],"ancho_mediano_despues":e["despues"]["ancho_mediano"],
            "interval_score_antes":e["antes"]["interval_score_macro"],"interval_score_despues":e["despues"]["interval_score_macro"],
            "alcanza80":bool(cobertura>=.8),"cerca80":bool(.77<=cobertura<=.83)})
    guardar_json(DESTINO/"resumen_ejecutivo.json",{"fuente_sha256":sha256(ruta),"division_sha256":sha256(RUTA_DIVISION),
        "codigo_auditoria_sha256":sha256(RAIZ/"investigacion/auditar_calibracion.py"),
        "decision":("No habilitar todavía intervalos del 80% en la app; definir un siguiente experimento sin reajustar con validación." if not all(x["alcanza80"] for x in lectura) else "Revisar amplitud, estabilidad y límites antes de cualquier integración."),
        "auditoria":{"variantes_verificadas":verificadas,"registros_verificados":registros,"division_disjunta":True,
                     "correcciones_reproducidas":True,"validacion_solo_1997":True},
        "resultados":lectura,"conclusiones":r["conclusiones"],"limitaciones":r["limitaciones"]})
    print(json.dumps({"variantes_verificadas":verificadas,"registros_verificados":registros},indent=2))
    import plotly.express as px
    t=pd.read_csv(DESTINO/"cobertura_validacion.csv")
    t["cobertura_pct"]=t.cobertura_macro_cuenta*100
    fig=px.bar(t,x="historia",y="cobertura_pct",color="estado",barmode="group",facet_col="horizonte",facet_row="metodo",
        labels={"historia":"Meses de historial","cobertura_pct":"Cobertura macro (%)"},
        color_discrete_map={"sin_calibrar":"#78716C","calibrado":"#C2410C"})
    fig.add_hline(y=80,line_dash="dash",line_color="#292524")
    fig.update_layout(template="plotly_white",title="Intervalos nominales del 80%: validación 1997")
    fig.write_html(DESTINO/"cobertura.html",include_plotlyjs=True)

if __name__=="__main__": ejecutar()
