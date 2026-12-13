"""Ejemplos prospectivos para historias cortas; datos reservados excluidos."""
import numpy as np
import pandas as pd
from investigacion.ejemplos import SERIES, REZAGOS, VENTANAS

HISTORIAS = (3, 6, 12, 24)
HORIZONTES = (1, 3, 6)


def atributos_historia(n):
    return ([f"{s}_lag_{k}" for s in SERIES for k in REZAGOS if k <= n]
            + [f"{s}_{m}_{w}" for s in SERIES for w in VENTANAS if w <= n for m in ("media", "mediana")]
            + ["mes_objetivo_seno", "mes_objetivo_coseno", "antiguedad_meses"])


def construir_historia(panel, cuentas, inicio, fin, n):
    if n not in HISTORIAS:
        raise ValueError("Historia no definida en protocolo")
    if panel.duplicated(["account_id", "mes"]).any() or cuentas.account_id.duplicated().any():
        raise ValueError("Cuenta o mes duplicado")
    inicio, fin = pd.Period(inicio, "M"), pd.Period(fin, "M")
    grupos = dict(tuple(panel.groupby("account_id")))
    partes = []
    for c in cuentas.itertuples(index=False):
        apertura = pd.Period(c.fecha_apertura, "M")
        if apertura + 1 > fin:
            continue
        calendario = pd.period_range(apertura + 1, fin, freq="M")
        g = grupos.get(c.account_id, panel.iloc[:0]).copy()
        g.index = pd.PeriodIndex(g.mes, freq="M")
        g = g.reindex(calendario)
        conocidas = g.observado.astype("boolean").fillna(False).astype(bool) & g[list(SERIES)].notna().all(axis=1)
        datos = g[list(SERIES)].astype(float).where(conocidas, np.nan)
        columnas = {}
        for s in SERIES:
            for k in REZAGOS:
                if k <= n:
                    columnas[f"{s}_lag_{k}"] = datos[s].shift(k)
            pasado = datos[s].shift(1)
            for w in VENTANAS:
                if w <= n:
                    columnas[f"{s}_media_{w}"] = pasado.rolling(w).mean()
                    columnas[f"{s}_mediana_{w}"] = pasado.rolling(w).median()
        t = pd.DataFrame(columnas, index=calendario)
        t["mes_objetivo_seno"] = np.sin(2*np.pi*calendario.month/12)
        t["mes_objetivo_coseno"] = np.cos(2*np.pi*calendario.month/12)
        t["antiguedad_meses"] = [m.ordinal-1-apertura.ordinal for m in calendario]
        t["historia_observada"] = conocidas.astype(int).shift(1).rolling(n).sum().eq(n)
        t["escala_ingresos"] = datos.entradas.shift(1).rolling(min(n,12)).median()
        t["escala_mase"] = datos.flujo_neto.shift(1).diff().abs().rolling(n-1).mean()
        for h in HORIZONTES:
            futuro = pd.concat([datos.flujo_neto.shift(-k) for k in range(h)], axis=1)
            t[f"objetivo_{h}"] = futuro.sum(axis=1, min_count=h)
            if n >= 12:
                anterior = pd.concat([datos.flujo_neto.shift(12-k) for k in range(h)], axis=1)
                t[f"estacional_{h}"] = anterior.sum(axis=1, min_count=h)
        t["account_id"] = c.account_id
        t["mes_objetivo"] = calendario.astype(str)
        t["mes_origen"] = (calendario-1).astype(str)
        partes.append(t.loc[calendario >= inicio].reset_index(drop=True))
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()
