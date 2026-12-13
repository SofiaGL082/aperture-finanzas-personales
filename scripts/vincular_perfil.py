"""Solo terminal local del responsable; nunca se expone en la web."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse
from core.repositorio import Repositorio
from core.autenticacion import Autenticacion
from core.config import ruta_base_datos
p=argparse.ArgumentParser(description='Vincular registros anteriores sin mover ni borrar datos.')
p.add_argument('--perfil',type=int,help='ID del perfil personal que se desea vincular')
a=p.parse_args();r=Repositorio(ruta_base_datos())
if a.perfil is None:
    for u in r.listar_usuarios():
        if not u.es_demo and not r._con.execute('SELECT 1 FROM cuentas WHERE usuario_id=?',(u.id,)).fetchone():print(u.id,u.nombre,u.moneda)
    print('Elige un perfil propio y ejecuta con --perfil ID. No compartas códigos.')
else:
    print('Código de un solo uso, válido durante 24 horas:')
    print(Autenticacion(r).codigo_local(a.perfil))
r.cerrar()
