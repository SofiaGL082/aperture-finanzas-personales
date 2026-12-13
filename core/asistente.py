"""Herramientas financieras del asistente. El LLM nunca escribe en SQLite."""
from dataclasses import dataclass,field
from datetime import date
from decimal import Decimal,ROUND_HALF_UP
from threading import RLock
from uuid import uuid4
import calendar,json,re,unicodedata
from pathlib import Path
from core.dominio import Movimiento,TipoMovimiento,Naturaleza,Fuente
from core import categorias
from core.finanzas_asistente import importe,porcentaje,repartir_503020,credito_fijo

_BLOQUEO=RLock()


def normalizar(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn')


def sugerir_categoria(descripcion,tipo):
    s=normalizar(descripcion)
    reglas=(("entretenimiento",("netflix","cine","disney","hbo")),("suscripciones",("spotify","youtube premium")),
            ("restaurantes",("almuerzo","restaurante","domicilio","cafe","mcdonalds","mcdonald’s","mcdonald's","mc donalds","mconalds")),("alimentacion",("mercado","supermercado")),
            ("transporte",("uber","taxi","bus","metro")),("vivienda",("arriendo","alquiler","agua","energia")))
    if tipo=="ingreso":return ("salario" if any(w in s for w in ("salario","nomina","sueldo")) else "otros_ingresos")
    for cat,palabras in reglas:
        if any(re.search(r"\b"+re.escape(w)+r"\b",s) for w in palabras):return cat
    return None


@dataclass
class Borrador:
    usuario_id:int
    moneda:str
    filas:list
    token:str=field(default_factory=lambda:uuid4().hex)
    usado:bool=False


def preparar_movimientos(items,usuario,hoy):
    if not 1<=len(items)<=10:raise ValueError("Prepara entre uno y diez movimientos por mensaje.")
    filas=[]
    for item in items:
        tipo=item.get("tipo","gasto")
        if tipo not in ("gasto","ingreso"):raise ValueError("Registra transferencias y préstamos en el formulario manual.")
        moneda=(item.get("moneda") or usuario.moneda).upper()
        if moneda!=usuario.moneda:raise ValueError("Para otra moneda usa Registrar, que permite documentar la tasa de cambio.")
        descripcion=str(item.get("descripcion","")).strip()
        if not descripcion or len(descripcion)>200:raise ValueError("Falta una descripción breve.")
        monto=importe(item.get("monto",""),moneda)
        fecha=date.fromisoformat(item["fecha"]) if item.get("fecha") else hoy
        if fecha>hoy:raise ValueError("No se guardan movimientos con fecha futura.")
        regla=sugerir_categoria(descripcion,tipo)
        from core.clasificador_gastos import predecir
        prediccion=predecir(descripcion) if tipo=="gasto" and not regla else {}
        cat=regla or prediccion.get("categoria") or item.get("categoria") or ("otros_gastos" if tipo=="gasto" else "otros_ingresos")
        try:c=categorias.por_id(cat)
        except KeyError:raise ValueError("Categoría no reconocida; revisa la propuesta.")
        if c.tipo.value!=tipo:raise ValueError("Categoría incompatible con ingreso/gasto.")
        filas.append({"descripcion":descripcion,"monto":monto,"fecha":fecha.isoformat(),"categoria":cat,"tipo":tipo,
                      "naturaleza":"fijo" if regla and any(x in normalizar(descripcion) for x in ("netflix","spotify","nomina","salario","arriendo")) else c.naturaleza_sugerida.value,
                      "origen_categoria":"regla de comercio" if regla else ("clasificador TF-IDF + regresión logística experimental; revisar" if prediccion.get("categoria") else "sugerencia IA; revisar"),
                      "fecha_asumida":not bool(item.get("fecha"))})
    return Borrador(usuario.id,usuario.moneda,filas)


def confirmar(repo,usuario,borrador,filas,hoy):
    with _BLOQUEO:
        if borrador.usado:raise ValueError("Esta propuesta ya se guardó.")
        if borrador.usuario_id!=usuario.id or borrador.moneda!=usuario.moneda:raise ValueError("La propuesta pertenece a otro perfil.")
        if len(filas)!=len(borrador.filas) or not filas:raise ValueError("Propuesta incompleta")
        movimientos=[]
        for f in filas:
            if not isinstance(f["monto"],int) or isinstance(f["monto"],bool) or f["monto"]<=0:raise ValueError("Monto inválido")
            fecha=date.fromisoformat(f["fecha"])
            if fecha>hoy:raise ValueError("Fecha futura")
            movimientos.append(Movimiento(None,usuario.id,fecha,str(f["descripcion"])[:200],f["monto"],TipoMovimiento(f["tipo"]),
                f["categoria"],Naturaleza(f["naturaleza"]),fuente=Fuente.MANUAL,moneda_original=usuario.moneda))
        with repo.unidad_trabajo():n=repo.agregar_movimientos(movimientos)
        borrador.usado=True
        return n


def periodo_limites(periodo,hoy):
    p=periodo or hoy.strftime('%Y-%m')
    if not re.fullmatch(r'\d{4}-\d{2}',p):raise ValueError("Indica un periodo AAAA-MM.")
    y,m=map(int,p.split('-'));desde=date(y,m,1);hasta=date(y,m,calendar.monthrange(y,m)[1])
    if desde>hoy:raise ValueError("Ese periodo todavía no ha comenzado.")
    return p,desde,min(hasta,hoy),hasta>hoy


def resumen(repo,usuario,hoy,periodo=None,categoria=None):
    p,desde,hasta,parcial=periodo_limites(periodo,hoy)
    movimientos=repo.listar_movimientos(usuario.id,desde,hasta)
    if categoria and categoria not in {c.id for c in categorias.CATEGORIAS}:raise ValueError("Categoría desconocida")
    if categoria:movimientos=[m for m in movimientos if m.categoria_id==categoria]
    ingresos=sum(m.monto for m in movimientos if m.tipo==TipoMovimiento.INGRESO)
    gastos=sum(m.monto for m in movimientos if m.tipo==TipoMovimiento.GASTO)
    por_categoria={}
    for m in movimientos:
        if m.tipo==TipoMovimiento.GASTO:por_categoria[m.categoria_id]=por_categoria.get(m.categoria_id,0)+m.monto
    return {"tipo":"resumen","periodo":p,"moneda":usuario.moneda,"ingresos":ingresos,"gastos":gastos,"balance":ingresos-gastos,
            "por_categoria":por_categoria,"movimientos":len(movimientos),"parcial":parcial,
            "nota":"Totales de los registros; no verifican tu saldo bancario ni la integridad del mes."}


def recorte(repo,usuario,hoy,categoria,porc,periodo=None):
    c=categorias.por_id(categoria)
    if not c.recortable:raise ValueError("Esta categoría es esencial: el asistente no propone recortarla.")
    p=porcentaje(porc,"30")
    r=resumen(repo,usuario,hoy,periodo,categoria)
    ahorro=int((Decimal(r['gastos'])*p/100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    return {"tipo":"recorte","moneda":usuario.moneda,"periodo":r["periodo"],"categoria":c.nombre,"porcentaje":str(p),
            "gasto_registrado":r['gastos'],"liberado":ahorro,"nuevo_gasto":r['gastos']-ahorro,
            "parcial":r['parcial'],"nota":"Escenario aritmético sobre el periodo registrado; no es predicción ni garantía de ahorro futuro."}


def pregunta_definicion_ea(texto):
    q=normalizar(texto).strip(' ¿?¡!.,')
    alias=re.search(r'\be\s*\.\s*a\b|\bea\b|\befectiv[ao]\s+anual\b',q)
    return bool(alias and (re.match(r'^(?:que (?:es|significa)|explica(?:me)?|define|a que se refiere)\b',q) or re.fullmatch(r'e\s*\.?\s*a\.?',q)))


def buscar_guias(pregunta):
    fichas=json.loads((Path(__file__).resolve().parents[1]/'data/conocimiento/guias.json').read_text(encoding='utf-8'))
    q=normalizar(pregunta)
    es_ea=bool(re.search(r'\be\s*\.\s*a\b|\bea\b|\befectiv[ao]\s+anual\b',q))
    if es_ea:q+=' tasa efectiva anual'
    tokens=set(re.findall(r'[a-z]{3,}',q)) - {'que','como','para','con','una','del','las','los','por','mis','sus','este','mes'}
    puntuadas=[]
    for f in fichas:
        s=normalizar(' '.join(f['etiquetas'])+' '+f['titulo'])
        score=sum(1 for t in tokens if t in s)
        if f['id']=='tasas' and es_ea:score+=10
        if f['id']=='503020' and all(x in q for x in ('50','30','20')):score+=4
        if score:puntuadas.append((score,f))
    return [x[1] for x in sorted(puntuadas,key=lambda x:x[0],reverse=True)[:2]]


def mes_desplazado(hoy,delta):
    y,m=divmod(hoy.year*12+hoy.month-1+delta,12)
    return f"{y:04}-{m+1:02}"


def resolver_periodos(texto,hoy,sugerido=None):
    s=re.sub(r'plazo simulado \d{4}-\d{2}-\d{2}', '',normalizar(texto))
    nombres=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
    meses=[i+1 for i,n in enumerate(nombres) if re.search(r'\b'+n+r'\b',s)]
    anios=re.findall(r'\b(20\d{2})\b',s)
    if meses:
        if len(set(anios))>1:raise ValueError('Consulta un solo año por mensaje para comparar meses.')
        anio=int(anios[0]) if anios else hoy.year-(max(meses)>hoy.month)
        return f"{anio}-{min(meses):02}",f"{anio}-{max(meses):02}"
    if re.search(r'ultimos?\s+(?:\d+|dos|tres|cuatro|seis|doce)?\s*meses',s):
        match=re.search(r'ultimos?\s+(\d+|dos|tres|cuatro|seis|doce)',s)
        n=3 if not match else {'dos':2,'tres':3,'cuatro':4,'seis':6,'doce':12}.get(match.group(1),int(match.group(1)) if match.group(1).isdigit() else 3)
        if not 1<=n<=24:raise ValueError('Consulta entre uno y 24 meses.')
        fin=0 if 'incluyendo este' in s else -1
        return mes_desplazado(hoy,fin-n+1),mes_desplazado(hoy,fin)
    if any(x in s for x in ('mes pasado','ultimo mes','mes anterior')):
        p=mes_desplazado(hoy,-1);return p,p
    p=sugerido or hoy.strftime('%Y-%m');return p,p


def resumen_rango(repo,usuario,hoy,desde_mes,hasta_mes,categoria=None):
    inicio,desde,_,_=periodo_limites(desde_mes,hoy)
    final,_,hasta,parcial=periodo_limites(hasta_mes,hoy)
    i=date.fromisoformat(inicio+'-01');f=date.fromisoformat(final+'-01')
    n=(f.year-i.year)*12+f.month-i.month+1
    if not 1<=n<=24:raise ValueError('Rango no válido; máximo 24 meses.')
    actual=repo.listar_movimientos(usuario.id,desde,hasta)
    previo_inicio=mes_desplazado(i,-n);previo_fin=mes_desplazado(i,-1)
    _,d0,_,_=periodo_limites(previo_inicio,hoy);_,_,d1,_=periodo_limites(previo_fin,hoy)
    previo=repo.listar_movimientos(usuario.id,d0,d1)
    if categoria:
        categorias.por_id(categoria)
        actual=[m for m in actual if m.categoria_id==categoria];previo=[m for m in previo if m.categoria_id==categoria]
    def total(ms,tipo):return sum(m.monto for m in ms if m.tipo==tipo)
    ingresos=total(actual,TipoMovimiento.INGRESO);gastos=total(actual,TipoMovimiento.GASTO)
    gastos_previos=total(previo,TipoMovimiento.GASTO)
    tabla=[]
    for offset in range(n):
        mes=mes_desplazado(i,offset);ms=[m for m in actual if m.fecha.strftime('%Y-%m')==mes]
        tabla.append({'mes':mes,'ingresos':total(ms,TipoMovimiento.INGRESO),'gastos':total(ms,TipoMovimiento.GASTO),'con_registros':bool(ms)})
    por_categoria={}
    for m in actual:
        if m.tipo==TipoMovimiento.GASTO:por_categoria[m.categoria_id]=por_categoria.get(m.categoria_id,0)+m.monto
    comparable=bool(actual) and bool(previo) and not parcial
    return {'tipo':'resumen','periodo':inicio if inicio==final else inicio+' a '+final,'moneda':usuario.moneda,
            'ingresos':ingresos,'gastos':gastos,'balance':ingresos-gastos,'por_categoria':por_categoria,'movimientos':len(actual),
            'parcial':parcial,'meses':tabla,'comparacion':{'periodo':previo_inicio if previo_inicio==previo_fin else previo_inicio+' a '+previo_fin,
                'gastos':gastos_previos,'diferencia':gastos-gastos_previos,'comparable':comparable,
                'variacion_pct':str(Decimal(gastos-gastos_previos)*100/gastos_previos) if comparable and gastos_previos else None},
            'nota':'Comparación de registros de periodos de igual duración; tener movimientos no garantiza meses completos. Un mes sin registros no prueba gasto cero.'}


def pagos_pendientes(repo,usuario,hoy):
    from datetime import timedelta
    filas=[]
    for f in repo.listar_obligaciones(usuario.id):
        vence=date.fromisoformat(f['vencimiento'])
        filas.append({**f,'estado':'vencido' if vence<hoy else 'vence hoy' if vence==hoy else 'próximo' if vence<=hoy+timedelta(days=7) else 'programado'})
    return {'tipo':'pendientes','moneda':usuario.moneda,'filas':filas,
            'nota':'Pendientes según tu programación y pagos marcados. No verifica pagos bancarios. Marcar pagado no registra un gasto ni realiza un pago real.'}


def gasto_telecomunicaciones(texto):
    """Reconoce solo un gasto simple sin fecha; no adivina el producto comprado."""
    q=normalizar(texto).strip(' .!')
    m=re.fullmatch(r"(?:me\s+)?(?:gaste|pague)\s+\$?\s*(\d+(?:[.,]\d+)*)\s*(k|mil)?\s+(?:en|a)\s+(claro|tigo|somos|wom)",q)
    if not m:return None
    cantidad=m.group(1)
    if m.group(2):
        cantidad=str(Decimal(cantidad.replace(',','.'))*1000)
    return {'descripcion':m.group(3).capitalize(),'monto':cantidad,'tipo':'gasto'}


def resolver_telecomunicaciones(entrada,producto):
    opciones={'servicio':('Plan de celular o internet','vivienda'),'telefono':('Compra de teléfono','compras')}
    if producto not in opciones:raise ValueError('Elige si pagaste un servicio o compraste un teléfono.')
    descripcion,categoria=opciones[producto]
    return {**entrada,'descripcion':descripcion+' · '+entrada['descripcion'],'categoria':categoria}
