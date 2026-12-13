"""Memoria breve de aclaraciones, solo en sesión; nunca persiste movimientos o metas."""
import re
from datetime import date
from decimal import Decimal
from core import asistente as fin
from core.escenarios import es_consulta_escenario


def entrada_simple(texto):
    q=fin.normalizar(texto).strip(' .!')
    m=re.fullmatch(r"(?:me\s+)?(?:gaste|pague)\s+\$?\s*(\d+(?:[.,]\d+)*)\s*(k|mil)?\s+en\s+([^0-9;]+)",q)
    if not m:return None
    if re.search(r'\b(ayer|hoy|manana|pasado|lunes|martes|miercoles|jueves|viernes|sabado|domingo|enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|y)\b',m.group(3)):return None
    descripcion=m.group(3).strip()
    if not fin.sugerir_categoria(descripcion,'gasto'):return None
    monto=m.group(1)
    if m.group(2):monto=str(Decimal(monto.replace(',','.'))*1000)
    return {'descripcion':descripcion,'monto':monto,'tipo':'gasto'}


def respuesta_telecom(texto):
    q=fin.normalizar(texto).strip(' .!')
    if re.search(r'\b(no|tal vez|quizas)\b',q):return None
    if re.fullmatch(r"(?:es |era |fue |pague |un |una |el |la |por |de )*(?:plan(?: de celular)?|servicio(?: de internet)?|internet|recarga|plan de celular o internet)",q):return 'servicio'
    if re.fullmatch(r"(?:es |era |fue |un |una |el |la |por )*(?:telefono|celular|compra de (?:telefono|celular))",q):return 'telefono'
    return None


def completar_consulta(texto,memoria):
    """Actualiza contexto explícito; no convierte monedas ni deduce ahorro del balance."""
    q=fin.normalizar(texto)
    if re.search(r'(?:puedo ahorrar|ahorro mensual(?: de)?)\s*-',q):raise ValueError('El ahorro no puede ser negativo.')
    nueva=es_consulta_escenario(texto)
    ahorro=re.search(r'(?:puedo ahorrar|ahorro mensual(?: ficticio)?(?: de)?|ahorro)\s+(\d[\d.,]*)(?:\s*(INR|COP|USD|EUR))?(?:\s+al mes|\s+mensuales)?',texto,re.I)
    plazo=re.search(r'(?:para(?: el)?|plazo(?: simulado)?)\s+(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})',texto,re.I)
    if nueva:
        memoria['escenario']=texto
        memoria.pop('ahorro',None);memoria.pop('plazo',None)
    if memoria.get('escenario') and (nueva or ahorro or plazo):
        if ahorro:
            # Validar cantidad antes de retenerla; cero es una declaración válida.
            numero=ahorro.group(1).rstrip('.,')
            memoria['ahorro']=numero+(' '+ahorro.group(2).upper() if ahorro.group(2) else '')
        if plazo:
            raw=plazo.group(1)
            if '/' in raw:
                d,m,y=raw.split('/');raw=f'{int(y):04}-{int(m):02}-{int(d):02}'
            memoria['plazo']=date.fromisoformat(raw).isoformat()
        # La base solo aporta intención y periodo; los importes se declaran aparte.
        base=re.sub(r'ahorro mensual(?:\s+(?:ficticio|disponible|neto))*(?:\s+de|\s*:)?\s+[0-9][0-9.,]*(?:\s+(?:INR|COP|USD|EUR))?', '',memoria['escenario'],flags=re.I)
        base=re.sub(r'(?:para(?: el)?|plazo(?: simulado)?)\s+(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})','',base,flags=re.I)
        if memoria.get('ahorro'):base+='; ahorro mensual de '+memoria['ahorro']
        if memoria.get('plazo'):base+='; plazo simulado '+memoria['plazo']
        return base
    # Respuestas cortas de periodo conservan exclusivamente la intención de gastos.
    if memoria.get('gastos') and re.fullmatch(r'(?:y )?(?:en |el )?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|mes pasado|este mes)(?: de 20\d{2})?[? .]*',q):
        return 'Consulta mis gastos '+texto
    if re.search(r'\b(gastos|gaste|ingresos|movimientos)\b',q) and not entrada_simple(texto):memoria['gastos']=True
    return texto
