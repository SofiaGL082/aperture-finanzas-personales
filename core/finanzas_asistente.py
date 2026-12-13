"""Cálculos educativos exactos del asistente; independientes del LLM y la UI."""
from decimal import Decimal, localcontext, ROUND_HALF_UP
import re
from core.monedas import a_menores,exponente


def importe(texto,moneda):
    s=str(texto).strip().replace("$","").replace(" ","")
    if not re.fullmatch(r"[0-9.,]+",s): raise ValueError("Escribe un importe numérico, sin abreviaturas.")
    if "," in s and "." in s:
        if s.rfind(",")>s.rfind("."):s=s.replace(".","").replace(",",".")
        else:s=s.replace(",","")
    elif re.fullmatch(r"[1-9][0-9]{0,2}([.,][0-9]{3})+",s):s=s.replace(".","").replace(",","")
    else:s=s.replace(",",".")
    valor=Decimal(s)
    if not valor.is_finite() or valor<=0 or valor>Decimal("1000000000000"):raise ValueError("El importe debe ser positivo y estar dentro del límite permitido.")
    if valor.as_tuple().exponent < -exponente(moneda):raise ValueError("El importe tiene demasiados decimales.")
    return a_menores(valor,moneda)


def porcentaje(texto,maximo="100"):
    s=str(texto).strip().replace("%","").replace(",",".")
    try:d=Decimal(s)
    except Exception as exc:raise ValueError("Porcentaje inválido") from exc
    if not d.is_finite() or d<0 or d>Decimal(maximo):raise ValueError("Porcentaje fuera del intervalo permitido")
    return d


def repartir_503020(ingreso):
    necesidades=int((Decimal(ingreso)*Decimal('.50')).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    deseos=int((Decimal(ingreso)*Decimal('.30')).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    return {"necesidades":necesidades,"deseos":deseos,"ahorro_metas":ingreso-necesidades-deseos}


def credito_fijo(valor,inicial,tasa_ea,anios):
    if not isinstance(anios,int) or isinstance(anios,bool) or not 1<=anios<=40:raise ValueError("El plazo debe ser un entero entre 1 y 40 años.")
    if not 0<=inicial<valor:raise ValueError("La cuota inicial debe ser menor al valor de la vivienda.")
    ea=porcentaje(tasa_ea,"100")/100
    principal=valor-inicial;n=anios*12
    with localcontext() as ctx:
        ctx.prec=40
        r=(1+ea)**(Decimal(1)/12)-1
        cuota=Decimal(principal)/n if not r else Decimal(principal)*r/(1-(1+r)**(-n))
        cuota=int(cuota.quantize(Decimal(1),rounding=ROUND_HALF_UP))
        saldo=principal;filas=[]
        for mes in range(1,n+1):
            interes=int((Decimal(saldo)*r).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            pago=saldo+interes if mes==n else min(cuota,saldo+interes)
            capital=pago-interes
            if capital<0:raise ValueError("Cuota insuficiente para amortizar")
            saldo-=capital
            filas.append({"mes":mes,"cuota":pago,"intereses":interes,"capital":capital,"saldo":saldo})
        return {"principal":principal,"cuota":cuota,"total_intereses":sum(f["intereses"] for f in filas),
                "total_cuotas":sum(f["cuota"] for f in filas),"tasa_mensual_pct":str(r*100),"meses":n,"tabla":filas}


def tasa_literal(texto):
    patrones=[('ea',r'(\d+(?:[.,]\d+)?)\s*(?:%|por\s+ciento)\s*(?:EA\b|efectiva\s+anual)'),
              ('mensual',r'(\d+(?:[.,]\d+)?)\s*(?:%|por\s+ciento)\s*(?:EM\b|efectiva\s+mensual)'),
              ('ea',r'(?:tasa\s+efectiva\s+anual|\bEA\b)\s*(?:de|del)?\s*(\d+(?:[.,]\d+)?)\s*%'),
              ('mensual',r'(?:tasa\s+efectiva\s+mensual|\bEM\b)\s*(?:de|del)?\s*(\d+(?:[.,]\d+)?)\s*%')]
    valores={(tipo,str(porcentaje(n))) for tipo,p in patrones for n in re.findall(p,texto,re.I)}
    if len(valores)!=1:raise ValueError('Indica una sola tasa explícita, por ejemplo 12% EA o 1% efectiva mensual.')
    return next(iter(valores))
