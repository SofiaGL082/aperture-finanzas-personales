"""Clasificación exploratoria: descripciones disjuntas; prueba solo al final."""
from pathlib import Path
import hashlib,json,re,unicodedata,sys
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.dummy import DummyClassifier
from sklearn.metrics import classification_report,confusion_matrix,f1_score,accuracy_score
import joblib,sklearn
ROOT=Path(__file__).resolve().parents[1]
def normalizar(s):
 s=''.join(c for c in unicodedata.normalize('NFKD',str(s).lower()) if not unicodedata.combining(c))
 return re.sub(r'[^a-z]+',' ',s).strip()
MAPA={'Restaurants':'restaurantes','Fast Food':'restaurantes','Coffee Shops':'restaurantes','Alcohol & Bars':'restaurantes','Food & Dining':'restaurantes','Gas & Fuel':'transporte','Transportation':'transporte','Utilities':'vivienda','Internet':'vivienda','Mobile Phone':'vivienda','Mortgage & Rent':'vivienda','Apparel':'ropa','Beauty':'ropa','Haircut':'ropa','Movies & Dvds':'entretenimiento','Television':'entretenimiento','Entertainment':'entretenimiento','Music':'suscripciones','Shopping':'compras','Electronics & Software':'compras'}
def main():
 rows=[];sources=[]
 for p in sorted((ROOT/'data/demo').rglob('*')):
  if p.suffix not in ('.csv','.xlsx'):continue
  d=pd.read_csv(p) if p.suffix=='.csv' else pd.read_excel(p)
  sources.append({'archivo':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'filas':len(d),'columnas':list(d)})
  for _,r in d.iterrows():
   if 'Income/Expense' in d and r['Income/Expense']!='Expense':continue
   if 'Transaction Type' in d and str(r['Transaction Type']).lower()!='debit':continue
   cat=MAPA.get(r['Category']);text=r.get('Note',r.get('Description'))
   if cat and pd.notna(text) and normalizar(text):rows.append({'texto':normalizar(text),'categoria':cat})
 d=pd.DataFrame(rows);conf=d.groupby('texto').categoria.nunique();bad=set(conf[conf>1].index)
 d=d[~d.texto.isin(bad)].drop_duplicates(['texto','categoria'])
 counts=d.categoria.value_counts();eligible=sorted(counts[counts>=6].index);excluded=counts[counts<6].to_dict()
 d=d[d.categoria.isin(eligible)].copy();d['division']='';rng=np.random.default_rng(20261213)
 for cat,g in d.groupby('categoria',sort=True):
  ids=rng.permutation(g.sort_values('texto').index);n=len(ids);nt=max(1,int(n*.2));nv=max(1,int(n*.2))
  d.loc[ids[:nt],'division']='prueba';d.loc[ids[nt:nt+nv],'division']='validacion';d.loc[ids[nt+nv:],'division']='entrenamiento'
 train=d[d.division=='entrenamiento'];val=d[d.division=='validacion'];test=d[d.division=='prueba']
 assert not(set(train.texto)&set(test.texto) or set(val.texto)&set(test.texto) or set(train.texto)&set(val.texto))
 candidates={'mayoritaria':DummyClassifier(strategy='most_frequent'),'tfidf_logistica':LogisticRegression(C=1,class_weight='balanced',max_iter=2000,random_state=20261213),'tfidf_naive_bayes':MultinomialNB(alpha=1)}
 models={};scores={}
 for name,clf in candidates.items():
  model=Pipeline([('tfidf',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=1,sublinear_tf=True)),('modelo',clf)])
  model.fit(train.texto,train.categoria);pred=model.predict(val.texto)
  scores[name]={'f1_macro':f1_score(val.categoria,pred,labels=eligible,average='macro',zero_division=0),'accuracy':accuracy_score(val.categoria,pred)};models[name]=model
 winner=max(scores,key=lambda n:scores[n]['f1_macro']);model=models[winner]
 # Solo ahora se abre la partición de prueba para una evaluación final; no se reajusta.
 pred=model.predict(test.texto)
 report={'fuentes':sources,'semilla':20261213,'unidad':'descripcion normalizada unica, no transaccion repetida','variables':['texto: TF-IDF caracteres 3-5'],'sin_montos_fechas_categorias_como_entrada':True,'filas_candidatas':len(rows),'conflictos_excluidos':len(bad),'categorias_sin_seis_descripciones':excluded,'categorias':eligible,'conteos':pd.crosstab(d.categoria,d.division).to_dict(),'seleccion_solo_validacion':scores,'seleccionado':winner,'umbral_app_predefinido':0.60,'prueba':{'n':len(test),'accuracy':accuracy_score(test.categoria,pred),'f1_macro':f1_score(test.categoria,pred,labels=eligible,average='macro',zero_division=0),'por_categoria':classification_report(test.categoria,pred,labels=eligible,output_dict=True,zero_division=0),'matriz_confusion':confusion_matrix(test.categoria,pred,labels=eligible).tolist()},'sklearn':sklearn.__version__,'limitaciones':['Muestra pequena, etiquetas originales sin auditoria humana independiente.','Textos en ingles: no demuestra calidad en espanol ni generalizacion a Colombia.','Separar texto exacto evita duplicados; no garantiza comercios o familias semanticas distintos.','Umbral operativo no equivale a probabilidad calibrada.','Berka, MoneyData, cuentas reservadas y 1998 no se leen.','No se usan etiquetas generadas con reglas como verdad para entrenar.']}
 out=ROOT/'reports/clasificacion_gastos';out.mkdir(parents=True,exist_ok=True)
 (out/'metricas.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 # El manifiesto publica hashes, no nombres o descripciones personales.
 manifest=[{'sha256_texto':hashlib.sha256(r.texto.encode()).hexdigest(),'categoria':r.categoria,'division':r.division} for r in d.itertuples()]
 (out/'division.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 artifact=ROOT/'data/processed/clasificador_gastos.joblib';artifact.parent.mkdir(parents=True,exist_ok=True)
 joblib.dump({'pipeline':model,'categorias':eligible,'umbral':.60,'seleccionado':winner,'version':1},artifact)
 print(json.dumps({'seleccionado':winner,'validacion':scores,'prueba':report['prueba'],'conteos':report['conteos']},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
