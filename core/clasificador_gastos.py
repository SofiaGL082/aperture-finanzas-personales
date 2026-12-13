"""Inferencia local de artefacto propio confiable; nunca guarda movimientos."""
from pathlib import Path
from functools import lru_cache
import re,unicodedata
RUTA=Path(__file__).resolve().parents[1]/'data/processed/clasificador_gastos.joblib'
@lru_cache(maxsize=2)
def _cargar(ruta,modificado):
 import joblib
 return joblib.load(ruta)
def predecir(texto):
 if not texto or not texto.strip():return {'categoria':None,'motivo':'Escribe una descripción.'}
 if not RUTA.exists():return {'categoria':None,'motivo':'Modelo no instalado. Ejecuta investigacion/clasificacion_gastos.py.'}
 try:
  a=_cargar(str(RUTA),RUTA.stat().st_mtime_ns)
 except (ImportError,OSError,ValueError,EOFError):return {'categoria':None,'motivo':'Modelo no disponible; usa la categoría manual.'}
 texto=''.join(c for c in unicodedata.normalize('NFKD',texto.lower()) if not unicodedata.combining(c))
 texto=re.sub(r'[^a-z]+',' ',texto).strip()
 modelo=a['pipeline'];vector=modelo.named_steps['tfidf'].transform([texto])
 if vector.nnz==0:return {'categoria':None,'motivo':'Descripción fuera del vocabulario del modelo.'}
 p=modelo.predict_proba([texto])[0];idx=int(p.argmax());score=float(p[idx]);categoria=str(modelo.classes_[idx])
 if score<a['umbral']:return {'categoria':None,'puntuacion':score,'motivo':'Puntuación insuficiente; selecciona la categoría manualmente.'}
 return {'categoria':categoria,'puntuacion':score,'modelo':a['seleccionado'],'motivo':'Sugerencia experimental entrenada con textos en inglés. Revisa la categoría; la puntuación no es una probabilidad calibrada.'}
