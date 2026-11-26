"""Taxonomía jerárquica de Source 1 (línea/grupo/tipo/familia).

Módulo puro (sin dependencias de Flet) que define las funciones de parseo y
resolución de la taxonomía de Source 1, reutilizando los modelos
Categoria/Taxonomia definidos en src.core.models.
"""
from __future__ import annotations

from typing import Iterable, Mapping

from src.core.models import Categoria, Taxonomia

# Niveles de jerarquía en orden de granularidad (del más general al más específico)
NIVELES: tuple[str, ...] = ("linea", "grupo", "tipo", "familia")


def normalizar_nombre(texto: str | None) -> str:
    """Normaliza un nombre para comparaciones: minúsculas, sin espacios extremos."""
    if not texto:
        return ""
    return " ".join(texto.split()).strip().lower()


def _nombre_para_match(texto: str | None) -> str:
    """Normaliza y, si viene como 'ID - NOMBRE', devuelve solo NOMBRE."""
    n = normalizar_nombre(texto)
    if " - " in n:
        # tomar parte después del primer ' - ' si la izquierda parece id/código
        left, right = n.split(" - ", 1)
        if left.strip() and right.strip():
            return right.strip()
    return n


def _es_valor_todo(texto: str) -> bool:
    """Detecta si un valor representa 'todos' (sin clasificación real)."""
    if not texto:
        return True
    t = texto.strip().lower()
    return t in ("todos", "todo", "todas", "toda", "general", "-", "", "n/a", "na")


def _es_fila_total_por_etiqueta(texto: str | None) -> bool:
    """Detecta si una celda de etiqueta/SKU representa una fila de total."""
    if texto is None:
        return False
    t = texto.strip().upper()
    return t.startswith("TOTAL") or t.startswith("SUBTOTAL") or t == "TOTAL GENERAL"


def es_fila_total(celdas: list[str]) -> bool:
    """Detecta si una fila es una fila de total/resumen.

    Se examinan las celdas de etiqueta/SKU (col 0 y col 1) buscando "TOTAL",
    "SUBTOTAL" o "TOTAL GENERAL". Esto evita falsos positivos cuando una
    descripción contiene la palabra "total".
    """
    if not celdas:
        return False
    for idx in (0, 1):
        if idx < len(celdas):
            if _es_fila_total_por_etiqueta(celdas[idx]):
                return True
    return False


def parse_fila_categoria(celdas: list[str]) -> dict[str, Categoria]:
    """Extrae la taxonomía de una fila de Source 1.

    Escanea TODAS las celdas buscando patrones de nivel:
    "LINEA: ...", "GRUPO: ...", "TIPO: ...", "FAMILIA: ..." (case-insensitive).
    Cada nivel puede venir como "ID - NOMBRE" o solo "NOMBRE". Los valores
    "TODOS"/vacíos se ignoran. Devuelve 0..4 niveles encontrados.
    """
    resultado: dict[str, Categoria] = {}

    for celda in celdas:
        texto = (celda or "").strip()
        if not texto or _es_valor_todo(texto):
            continue

        # Buscar prefijo de nivel: "LINEA:", "GRUPO:", "TIPO:", "FAMILIA:"
        nivel: str | None = None
        resto = ""
        upper = texto.upper()
        for pref in ("LINEA", "GRUPO", "TIPO", "FAMILIA"):
            if upper.startswith(pref + ":"):
                nivel = pref.lower()
                resto = texto[len(pref) + 1 :].strip()
                break
        if nivel is None:
            continue

        if _es_valor_todo(resto):
            continue

        # Separar "ID - NOMBRE" si existe
        id_part = ""
        nombre_part = resto
        if "-" in resto:
            partes = resto.split("-", 1)
            id_part = partes[0].strip()
            nombre_part = partes[1].strip()
            if not id_part:
                id_part = ""
            if not nombre_part:
                nombre_part = ""

        # Si el nombre es TODO/vacío, ignorar aunque haya id
        if _es_valor_todo(nombre_part):
            continue

        resultado[nivel] = Categoria(id=id_part, nombre=nombre_part)

    return resultado


def construir_indice_nombres(
    items: Mapping[str, Taxonomia],
) -> dict[str, dict[str, list[Taxonomia]]]:
    """Construye un índice invertido por nivel y nombre normalizado.

    Devuelve {nivel: {nombre_normalizado: [taxonomias]}}. Se usa para búsquedas
    por nombre en el fallback de S2 y para detectar ambigüedad.
    """
    indice: dict[str, dict[str, list[Taxonomia]]] = {n: {} for n in NIVELES}
    for tax in items.values():
        for nivel in NIVELES:
            cat = tax.get_nivel(nivel)
            if cat and cat.nombre:
                key = normalizar_nombre(cat.nombre)
                if key:
                    indice[nivel].setdefault(key, []).append(tax)
    return indice


def resolver_fallback(
    indice: dict[str, dict[str, list[Taxonomia]]],
    grupo: str | None = None,
    tipo: str | None = None,
    familia: str | None = None,
) -> Taxonomia | None:
    """Resuelve una taxonomía a partir de nombres de S2 (grupo/tipo/familia).

    Estrategia: intenta combinar los nombres disponibles de forma coherente.
    Devuelve None si no hay match único o si es ambiguo. No hace fuzzy matching.
    """
    candidatos_por_nivel: dict[str, list[Taxonomia]] = {}
    for nivel, valor in (("grupo", grupo), ("tipo", tipo), ("familia", familia)):
        if not valor:
            continue
        key = _nombre_para_match(valor)
        key_full = normalizar_nombre(valor)
        if not key and not key_full:
            continue
        index_nivel = indice.get(nivel, {})
        candidatos = list(index_nivel.get(key, []))
        if key_full != key:
            candidatos.extend(index_nivel.get(key_full, []))
        if candidatos:
            # dedupe preservando identidad/valor
            seen = set()
            uniq = []
            for t in candidatos:
                if t not in seen:
                    seen.add(t)
                    uniq.append(t)
            candidatos_por_nivel[nivel] = uniq

    if not candidatos_por_nivel:
        return None

    nivel_orden = [n for n in ("grupo", "tipo", "familia") if n in candidatos_por_nivel]
    if not nivel_orden:
        return None

    comunes: set[Taxonomia] = set(candidatos_por_nivel[nivel_orden[0]])
    for nivel in nivel_orden[1:]:
        comunes &= set(candidatos_por_nivel[nivel])
        if not comunes:
            return None

    if len(comunes) == 1:
        return next(iter(comunes))

    # Múltiples taxonomías coinciden: ambiguo, no adoptar.
    return None
