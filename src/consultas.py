"""Carga y ejecución del catálogo de consultas SQL predefinidas (sql/consultas_estructuradas.sql)."""
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

import config
from texto import normalizar

RUTA_CATALOGO = config.RAIZ / "sql" / "consultas_estructuradas.sql"
_PARAM = re.compile(r"%\((\w+)\)s")


@dataclass
class Consulta:
    nombre: str
    bd: str                                   # "dw" o "dv"
    sql: str
    descripcion: str = ""
    palabras: list = field(default_factory=list)     # ya normalizadas (sin tildes, minúsculas)
    parametros: list = field(default_factory=list)   # opcionales
    requiere: list = field(default_factory=list)     # obligatorios
    enriquece: list = field(default_factory=list)


def _lista(valor):
    return [v.strip() for v in valor.split(",") if v.strip()]


def parsear_catalogo(texto):
    """Convierte el contenido del .sql en {nombre: Consulta}. Valida que todo parámetro usado
    en el SQL esté declarado, para detectar errores al cargar y no al ejecutar."""
    catalogo, meta, sql, activo = {}, {}, [], False

    def cerrar():
        if not meta.get("name"):
            return
        c = Consulta(nombre=meta["name"], bd=meta.get("db", "dw"), sql="\n".join(sql).strip(),
                     descripcion=meta.get("descripcion", ""),
                     palabras=[normalizar(p) for p in _lista(meta.get("palabras", ""))],
                     parametros=_lista(meta.get("parametros", "")),
                     requiere=_lista(meta.get("requiere", "")),
                     enriquece=_lista(meta.get("enriquece", "")))
        usados = set(_PARAM.findall(c.sql))
        declarados = set(c.parametros) | set(c.requiere)
        if usados != declarados:
            raise ValueError(f"Consulta {c.nombre}: parámetros usados {usados} != declarados {declarados}")
        if c.nombre in catalogo:
            raise ValueError(f"Consulta duplicada: {c.nombre}")
        catalogo[c.nombre] = c

    for linea in texto.splitlines():
        m = re.match(r"--\s*(name|db|palabras|parametros|requiere|enriquece|descripcion):\s*(.*)$", linea)
        if m:
            if m.group(1) == "name":      # empieza un bloque nuevo
                cerrar()
                meta, sql, activo = {}, [], False
            meta[m.group(1)] = m.group(2).strip()
            continue
        if linea.strip().startswith("--") or (not linea.strip() and not sql):
            continue
        if meta.get("name"):
            sql.append(linea)
    cerrar()
    return catalogo


def cargar_catalogo(ruta=None):
    return parsear_catalogo((ruta or RUTA_CATALOGO).read_text(encoding="utf-8"))


def ejecutar(consulta, parametros, conn):
    """Ejecuta la consulta con los parámetros dados (los que falten van como NULL).
    Devuelve (columnas, filas). Solo ejecuta SELECT del catálogo: nunca SQL generado."""
    valores = {p: parametros.get(p) for p in consulta.parametros + consulta.requiere}
    cur = conn.execute(consulta.sql, valores)
    columnas = [d.name for d in cur.description]
    return columnas, cur.fetchall()


def _fmt(valor):
    if isinstance(valor, Decimal):
        return f"{valor:.2f}" if valor != valor.to_integral_value() else str(int(valor))
    if isinstance(valor, float):
        return f"{valor:.2f}"
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    return str(valor)


def a_texto(consulta, columnas, filas, max_filas=20):
    """Resultado SQL como texto compacto para el contexto del LLM: una fila por línea."""
    if not filas:
        return f"La consulta {consulta.nombre} no devolvió filas."
    lineas = [" | ".join(f"{c}={_fmt(v)}" for c, v in zip(columnas, fila)) for fila in filas[:max_filas]]
    if len(filas) > max_filas:
        lineas.append(f"... ({len(filas) - max_filas} filas más)")
    return f"{consulta.descripcion}\n" + "\n".join(lineas)
