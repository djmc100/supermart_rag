"""Utilidades de texto compartidas por el enrutador y la búsqueda léxica."""
import re
import unicodedata


def normalizar(texto):
    """Minúsculas y sin tildes: 'Categoría' -> 'categoria'. Sirve para comparar sin
    preocuparse por cómo escribió el usuario."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def palabras(texto):
    """Lista de palabras (letras y dígitos) ya normalizadas."""
    return re.findall(r"[^\W_]+", normalizar(texto))
