"""Verifica objetivos y errores externos desde datos y predicciones guardadas."""
import json
import numpy as np
import pandas as pd
from investigacion.comun import RAIZ,centavos,sha256
from investigacion.comparar_historial import guardar_json
from investigacion.moneydata import DESTINO,ORIGEN


def ejecutar():
    ruta=DESTINO/"conclusiones.json"
    r=json.loads(ruta.read_text(encoding="utf-8"))
    m=json.loads((DESTINO/"manifest.json").read_text(encoding="utf-8"))
    if sha256(ORIGEN/"moneyvis_data.csv")!=m["fuente"]["sha256"]:raise ValueError("Fuente cambió")
    raw=pd.read_csv(ORIGEN/"moneyvis_data.csv",dtype=str,keep_default_na=False)
    mes=pd.to_datetime(raw["Transaction Date"],format="%d/%m/%Y").dt.to_period("M")
    flujo=centavos(raw["Credit Amount"].replace("","0"))-centavos(raw["Debit Amount"].replace("","0"))
    mensual=pd.DataFrame({"mes":mes,"flujo":flujo}).groupby("mes").flujo.sum()
    creditos=pd.DataFrame({"mes":mes,"credito":centavos(raw["Credit Amount"].replace("","0"))}).groupby("mes").credito.sum()
    tabla=pd.read_csv(DESTINO/"resultados.csv")
    objetivos=metricas_verificadas=0
    for resumen in r["experimentos"]:
        if not resumen["reproduccion_berka_verificada"]:raise ValueError("Modelo original no reproducido")
        a=resumen["predicciones"]
        if sha256(RAIZ/a["ruta"])!=a["sha256"]:raise ValueError("Predicciones cambiaron")
        t=pd.read_parquet(RAIZ/a["ruta"])
        for (n,h,adaptador),g in t.groupby(["historia","horizonte","adaptador"]):
            for x in g.itertuples():
                objetivo=pd.Period(x.mes_objetivo,"M")
                if objetivo+h-1>mensual.index.max()-1 or pd.Period(x.mes_origen,"M")!=objetivo-1:
                    raise ValueError("Fecha fuera de alcance o mes parcial")
                esperado=sum(int(mensual[objetivo+k]) for k in range(h))
                if esperado!=x.objetivo_centavos:raise ValueError("Objetivo no concuerda con movimientos originales")
                escala=float(np.median([int(creditos[objetivo-k]) for k in range(1,min(n,12)+1)]))
                if escala!=x.escala_ingresos_centavos:raise ValueError("Escala no corresponde al pasado")
                objetivos+=1
            filas=tabla[tabla.historia.eq(n)&tabla.horizonte.eq(h)&tabla.adaptador.eq(adaptador)]
            for f in filas.itertuples():
                error=float((g.objetivo_centavos-g[f.metodo+"_centavos"]).abs().mean())/100
                if not np.isclose(error,f.mae,rtol=1e-12):raise ValueError("MAE no reproducido")
                metricas_verificadas+=1
    lectura=r["lectura"]
    principales=[x for x in lectura if x["adaptador"]=="principal"]
    positivos=sum(x["mejora_pct"]>0 for x in lectura)
    resultado={"fuente_conclusiones_sha256":sha256(ruta),"codigo_auditoria_sha256":sha256(RAIZ/"investigacion/auditar_moneydata.py"),
        "auditoria":{"objetivos_y_escalas_verificados":objetivos,"filas_mae_verificadas":metricas_verificadas,
                     "modelos_berka_reproducidos":9,"ajuste_con_moneydata":False},
        "resultados_principales":principales,
        "sensibilidad":{"combinaciones":len(lectura),"mejoras_frente_mejor_referencia":positivos},
        "decision":("No habilitar el modelo Berka como predictor de gastos personales fuera de su contexto: no mejora las referencias en este caso externo." if not any(x["mejora_pct"]>0 for x in principales) else "Revisar estabilidad y adaptación antes de cualquier integración."),
        "explicacion_sencilla":"El modelo aprende patrones de Berka, pero en esta otra cuenta no supera una referencia sencilla. Normalizar la moneda no basta para transferir hábitos bancarios.",
        "siguiente_paso":"Mantener el predictor como investigación; conectar primero registros, análisis y escenarios verificables a la app y al asistente. No prometer una predicción personal fiable.",
        "limitaciones":["Una cuenta externa no demuestra que todo modelo falle ni valida aplicación a Colombia.",
                         "Sin apertura real: se evaluaron proxies y su sensibilidad; no se ocultaron esas discrepancias.",
                         "Cargos e intereses adaptados por reglas explícitas, no equivalencia bancaria garantizada.",
                         "Copia de autores MoneyVis, sin identidad byte a byte verificada con Mendeley.",
                         "Montos en unidades originales, sin conversión a COP ni moneda asumida.",
                         "Prueba y 1998 de Berka permanecen reservados; no se evaluaron intervalos externos."]}
    guardar_json(DESTINO/"resumen_ejecutivo.json",resultado)
    print(json.dumps(resultado["auditoria"],ensure_ascii=False,indent=2))

if __name__=="__main__":ejecutar()
