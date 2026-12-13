import pandas as pd
import pytest
from investigacion.moneydata import adaptar


def ejemplo():
    filas=[]; saldo=0.
    for mes in pd.period_range("2015-07",periods=8,freq="M"):
        for dia,tipo,desc,deb,cre in [(1,"BGC","INGRESO",0.,100.),(5,"","INTEREST (GROSS)",0.,.1),(10,"DEB","COFFEE HOUSE",4.,0.),(20,"FEE","ACCOUNT FEE",1.,0.)]:
            saldo+=cre-deb
            filas.append({"Transaction Date":f"{dia:02}/{mes.month:02}/{mes.year}","Transaction Type":tipo,
                "Transaction Description":desc,"Debit Amount":f"{deb:.2f}" if deb else "",
                "Credit Amount":f"{cre:.2f}" if cre else "","Balance":f"{saldo:.2f}","Account Number":"demo"})
    return pd.DataFrame(filas[::-1]).reset_index(drop=True)


def test_adaptador_excluye_bordes_y_no_confunde_coffee_con_fee():
    paneles,cuentas,calidad=adaptar(ejemplo())
    p=paneles["principal"]
    assert p.mes.min()=="2015-08" and p.mes.max()=="2016-01"
    assert p.entradas.eq(10010).all() and p.salidas.eq(500).all()
    assert p.cargos.eq(100).all() and p.intereses.eq(10).all()
    assert p.movimientos.eq(4).all()
    assert calidad["apertura_real_conocida"] is False
    assert calidad["tipo_vacio"]==8


def test_adaptador_no_acepta_saldo_inconsistente():
    raw=ejemplo();raw.loc[0,"Balance"]="1.00"
    with pytest.raises(ValueError,match="Saldo"): adaptar(raw)


def test_adaptador_rechaza_importes_negativos_y_doble_sentido():
    raw=ejemplo();raw.loc[0,"Debit Amount"]="-1.00"
    with pytest.raises(ValueError,match="Importes"): adaptar(raw)
    raw=ejemplo();raw.loc[0,"Credit Amount"]="1.00"
    with pytest.raises(ValueError,match="sentido"): adaptar(raw)
