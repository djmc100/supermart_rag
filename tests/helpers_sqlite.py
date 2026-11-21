"""Construye un mercado de datos en SQLite a partir de las fuentes de pentaho/datos/,
replicando la limpieza que hacen las transformaciones PDI (ver T_*.ktr).

NO sustituye la prueba contra PostgreSQL: sirve para validar aquí la sintaxis y la lógica de
las consultas SQL y para recalcular los valores de referencia de las preguntas.
"""
import json
import math
import re
import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "pentaho" / "datos"

CATEGORIAS = {"juguete": "Juguete", "alimento": "Alimento", "limpieza": "Limpieza", "hogar": "Hogar",
              "electrónico": "Electrónico", "electronico": "Electrónico", "lácteo": "Lácteo", "lacteo": "Lácteo"}
REGIONES = {"occidente": "Occidente", "occ": "Occidente", "centro": "Centro", "c": "Centro",
            "oriente": "Oriente", "ote": "Oriente"}
PAISES = {"USA": "Estados Unidos", "Peru": "Perú", "Mexico": "México", "Espana": "España"}
CIUDAD = {1: "La Habana", 2: "La Habana", 3: "La Habana", 4: "Santa Clara", 5: "Cienfuegos",
          6: "Camagüey", 7: "Santiago de Cuba", 8: "Holguín"}


def _fecha(s):
    s = str(s).strip()
    if "/" in s:
        d, m, a = s.split("/")
    else:
        a, m, d = s.split("-")
    return date(int(a), int(m), int(d))


def js_round2(x):
    """Math.round(x * 100) / 100 de JavaScript (mitad hacia arriba), que es lo que usa el script
    de T_fact_ventas.ktr. El redondeo de Python (mitad al par) daría céntimos distintos."""
    return math.floor(x * 100 + 0.5) / 100


def _precio(s):
    return float(str(s).strip().replace("$", "").replace(",", "."))


def construir_dw():
    con = sqlite3.connect(":memory:")
    # --- dimensiones ---
    pr = pd.read_excel(DATOS / "productos.xlsx")
    pv = pd.read_excel(DATOS / "proveedores.xlsx")
    ti = pd.read_excel(DATOS / "tiendas.xlsx")
    with open(DATOS / "clientes.json", encoding="utf-8") as fh:
        cl = json.load(fh)
    con.executescript("""
    CREATE TABLE dim_cliente(cliente_key INT, customer_id INT, nombre TEXT, region_cliente TEXT, rango_edad TEXT);
    CREATE TABLE dim_producto(producto_key INT, producto_id INT, nombre_producto TEXT, categoria TEXT,
        precio_base REAL, proveedor_id INT, nombre_proveedor TEXT, pais_proveedor TEXT);
    CREATE TABLE dim_tienda(tienda_key INT, store_id INT, nombre_tienda TEXT, ciudad TEXT, region TEXT);
    CREATE TABLE dim_tiempo(tiempo_key INT, fecha TEXT, mes INT, nombre_mes TEXT, anio INT);
    CREATE TABLE fact_ventas(tiempo_key INT, cliente_key INT, producto_key INT, tienda_key INT, order_id INT,
        cantidad INT, importe_bruto REAL, monto_descuento REAL, importe_neto REAL);
    CREATE TABLE hub_cliente(load_date TEXT, record_source TEXT);
    CREATE TABLE hub_producto(load_date TEXT, record_source TEXT);
    CREATE TABLE hub_proveedor(load_date TEXT, record_source TEXT);
    CREATE TABLE hub_tienda(load_date TEXT, record_source TEXT);
    """)
    con.execute("INSERT INTO dim_cliente VALUES (-1,-1,'Desconocido','Desconocida','Desconocido')")
    for i, c in enumerate(cl, start=1):
        reg = REGIONES.get(str(c["region"]).strip().lower(), "Desconocida")
        con.execute("INSERT INTO dim_cliente VALUES (?,?,?,?,?)", (i, c["customer_id"], c["nombre"], reg, "Adulto"))
    pv["nombre_proveedor"] = pv.nombre_proveedor.str.strip()
    pv["pais_n"] = pv.pais.map(lambda p: PAISES.get(str(p).strip(), str(p).strip()))
    pvd = pv.set_index("proveedor_id")
    for i, r in enumerate(pr.itertuples(), start=1):
        cat = CATEGORIAS.get(str(r.categoria).strip().lower(), "Otros")
        nom = re.sub(r"[!?]", "", str(r.nombre_producto)).strip()
        con.execute("INSERT INTO dim_producto VALUES (?,?,?,?,?,?,?,?)",
                    (i, r.product_id, nom, cat, _precio(r.precio_base), r.proveedor_id,
                     pvd.loc[r.proveedor_id, "nombre_proveedor"], pvd.loc[r.proveedor_id, "pais_n"]))
    for i, r in enumerate(ti.itertuples(), start=1):
        con.execute("INSERT INTO dim_tienda VALUES (?,?,?,?,?)",
                    (i, r.tienda_id, r.nombre_tienda, CIUDAD[r.tienda_id], r.region))
    # --- hechos (misma limpieza que T_fact_ventas.ktr) ---
    v = pd.read_csv(DATOS / "ventas.csv", dtype=str)
    meses = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
             "octubre", "noviembre", "diciembre"]
    tiempos = set()
    for r in v.itertuples():
        cant = int(r.cantidad)
        if cant <= 0:
            continue                       # filtro de PDI: cantidad > 0
        f = _fecha(r.fecha)
        tk = f.year * 10000 + f.month * 100 + f.day
        if tk not in tiempos:
            tiempos.add(tk)
            con.execute("INSERT INTO dim_tiempo VALUES (?,?,?,?,?)", (tk, f.isoformat(), f.month, meses[f.month], f.year))
        cid = -1 if pd.isna(r.customer_id) or str(r.customer_id).strip() == "" else int(round(float(r.customer_id)))
        precio = _precio(r.precio_unitario)
        try:
            d = float(r.descuento)
        except (TypeError, ValueError):
            d = 0.0
        d = 0.0 if d < 0 or d > 1 else d   # descuento fuera de rango -> 0
        bruto = js_round2(cant * precio)
        mdesc = js_round2(bruto * d)
        ck = con.execute("SELECT cliente_key FROM dim_cliente WHERE customer_id=?", (cid,)).fetchone()[0]
        pk = con.execute("SELECT producto_key FROM dim_producto WHERE producto_id=?", (int(r.product_id),)).fetchone()[0]
        sk = con.execute("SELECT tienda_key FROM dim_tienda WHERE store_id=?", (int(r.tienda_id),)).fetchone()[0]
        con.execute("INSERT INTO fact_ventas VALUES (?,?,?,?,?,?,?,?,?)",
                    (tk, ck, pk, sk, int(r.order_id), cant, bruto, mdesc, js_round2(bruto - mdesc)))
    return con


def a_sqlite(sql):
    """Adapta el SQL de PostgreSQL (psycopg) a SQLite: %(x)s[::tipo] -> :x"""
    return re.sub(r"%\((\w+)\)s(::\w+)?", r":\1", sql)
