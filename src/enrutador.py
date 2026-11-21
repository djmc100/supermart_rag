"""Enrutador de preguntas POR REGLAS (no usa el LLM: uno de 1B clasifica mal).

Decide si una pregunta es estructurada (SQL), documental (búsqueda híbrida) o mixta (ambas),
elige UNA consulta del catálogo y detecta sus parámetros (región, categoría, proveedor, tienda).
Todo es determinista, así que se puede explicar y modificar en la defensa.
"""
import re

from consultas import Consulta
from texto import normalizar, palabras

# Palabras (sin tildes, se comparan como prefijo de palabra) que indican que la respuesta está en documentos.
PALABRAS_DOC = [
    "contrato", "clausula", "politica", "manual", "procedimiento", "ficha tecnica", "fichas tecnicas",
    "garantia", "almacenamiento", "reposicion", "jurisdiccion", "sancion", "penalizacion",
    "codigo interno", "aprobacion", "normativa", "protocolo", "reglamento", "segun el documento",
]
MIN_COINCIDENCIAS = 2          # una consulta se activa si coinciden al menos 2 de sus palabras
BONO_PARAMETRO = 2             # y suma puntos si la pregunta trae un parámetro que ella usa

REGIONES = {"occidente": "Occidente", "occidental": "Occidente", "centro": "Centro",
            "oriente": "Oriente", "oriental": "Oriente"}
CATEGORIAS = {"juguet": "Juguete", "aliment": "Alimento", "limpiez": "Limpieza", "hogar": "Hogar",
              "electr": "Electrónico", "lact": "Lácteo"}
SUFIJOS_LEGALES = {"sa", "s", "a", "co", "corp"}   # 'S.A.' normaliza a 's a'


def _contiene(texto, frase):
    """¿aparece `frase` como prefijo de palabra en `texto`? ('region' acepta 'regiones')."""
    return re.search(r"(?<![a-z0-9])" + re.escape(frase), texto) is not None


def _clave(nombre, sin_sufijo=False):
    pal = palabras(nombre)
    while sin_sufijo and len(pal) > 1 and pal[-1] in SUFIJOS_LEGALES:
        pal.pop()
    return " ".join(pal)


def _buscar_entidad(texto_palabras, nombres):
    """Devuelve (nombre_original, clave) de la entidad cuyo nombre aparece en la pregunta.
    Gana el nombre más largo ('Panificadora Central S.A.' antes que 'Panificadora Central'); el nombre
    sin 'S.A.' solo se prueba si ningún nombre completo coincide, para no confundir 'Lácteos del Valle'
    con 'Lácteos del Valle S.A.'."""
    for sin_sufijo in (False, True):
        mejores = [(n, _clave(n, sin_sufijo)) for n in nombres]
        mejores = [(n, k) for n, k in mejores if k and f" {k} " in f" {texto_palabras} "]
        if mejores:
            return max(mejores, key=lambda x: len(x[1]))
    return None


def extraer_parametros(pregunta, entidades=None):
    """Detecta parámetros: proveedor y tienda por nombre (lista leída del DW), y región/categoría
    por palabras. Los nombres de proveedor/tienda se quitan antes de buscar región y categoría
    para que 'Lácteos del Valle' no se interprete como la categoría Lácteo."""
    entidades = entidades or {}
    params = {}
    texto = " ".join(palabras(pregunta))
    for campo, clave in (("proveedor", "proveedores"), ("tienda", "tiendas")):
        hallado = _buscar_entidad(texto, entidades.get(clave, []))
        if hallado:
            params[campo] = hallado[0]
            texto = texto.replace(hallado[1], " ")
    for palabra in texto.split():
        for raiz, region in REGIONES.items():
            if palabra == raiz:
                params.setdefault("region", region)
        for raiz, cat in CATEGORIAS.items():
            if palabra.startswith(raiz):
                params.setdefault("categoria", cat)
    return params


def puntuar(consulta, texto, params):
    """(coincidencias, puntaje) de una consulta para esta pregunta, o None si no puede ejecutarse."""
    if any(r not in params for r in consulta.requiere):
        return None
    coincidencias = sum(1 for p in consulta.palabras if _contiene(texto, p))
    usados = set(consulta.parametros) | set(consulta.requiere)
    return coincidencias, coincidencias + BONO_PARAMETRO * len(usados & set(params))


def clasificar(pregunta, catalogo, entidades=None):
    """Devuelve {'tipo', 'consulta' (Consulta|None), 'parametros', 'puntajes'}."""
    texto = normalizar(pregunta)
    params = extraer_parametros(pregunta, entidades)
    candidatas = []
    for c in catalogo.values():
        p = puntuar(c, texto, params)
        if p and p[0] >= MIN_COINCIDENCIAS:
            candidatas.append((p[1], c))
    elegida = max(candidatas, key=lambda x: x[0])[1] if candidatas else None   # empate: orden del catálogo
    hay_doc = any(_contiene(texto, p) for p in PALABRAS_DOC)
    if elegida and hay_doc:
        tipo = "mixta"
    elif elegida:
        tipo = "estructurada"
    else:
        tipo = "documental"      # por defecto: la búsqueda + el umbral deciden si hay información
    return {"tipo": tipo, "consulta": elegida, "parametros": params,
            "puntajes": {c.nombre: s for s, c in candidatas}}


def consulta_documental(pregunta, consulta, columnas, filas):
    """Para preguntas mixtas: amplía la búsqueda documental con valores del resultado SQL.
    Ej.: '¿qué proveedor vende más y qué país indica su contrato?' -> el SQL dice 'Detergentes Químicos
    S.A.' y ese nombre se añade a la consulta para encontrar SU contrato."""
    if not consulta or not consulta.enriquece or not filas:
        return pregunta
    extra = [str(fila_val) for col, fila_val in zip(columnas, filas[0]) if col in consulta.enriquece]
    return f"{pregunta} {' '.join(extra)}".strip()


def cargar_entidades(conn_dw):
    """Nombres de proveedores y tiendas del mercado de datos (para detectarlos en la pregunta)."""
    prov = [r[0] for r in conn_dw.execute("SELECT DISTINCT nombre_proveedor FROM dim_producto "
                                          "WHERE nombre_proveedor IS NOT NULL").fetchall()]
    tiendas = [r[0] for r in conn_dw.execute("SELECT nombre_tienda FROM dim_tienda").fetchall()]
    return {"proveedores": prov, "tiendas": tiendas}
