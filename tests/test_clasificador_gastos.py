from pathlib import Path
import json
from core import clasificador_gastos as c

def test_sin_modelo_no_falla(tmp_path,monkeypatch):
 monkeypatch.setattr(c,'RUTA',tmp_path/'no-existe.joblib')
 assert c.predecir('Netflix')['categoria'] is None

def test_texto_vacio_no_clasifica():
 assert c.predecir('')['categoria'] is None

def test_particiones_sin_descripciones_compartidas():
 p=Path(__file__).resolve().parents[1]/'reports/clasificacion_gastos/division.json'
 filas=json.loads(p.read_text())
 conjuntos={k:{r['sha256_texto'] for r in filas if r['division']==k} for k in ['entrenamiento','validacion','prueba']}
 assert len(conjuntos['entrenamiento'])==52
 assert not conjuntos['entrenamiento']&conjuntos['prueba']
 assert not conjuntos['validacion']&conjuntos['prueba']
 assert not conjuntos['entrenamiento']&conjuntos['validacion']

def test_inferencia_con_artefacto_local():
 if not c.RUTA.exists():
  import pytest
  pytest.skip('Artefacto local no distribuido en Git')
 assert c.predecir('Thai Restaurant')['categoria']=='restaurantes'
 assert c.predecir('zzzzzzzzzzzzzzzzzzzz')['categoria'] is None
