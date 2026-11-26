"""Resolución centralizada de colores (hex) para UI Flet y HTML.

Contiene la lógica robusta y actual de report.py para que la UI Flet y el
reporte HTML usen exactamente la misma tabla y reglas de resolución de colores,
sin duplicar datos ni lógica entre capas.
"""
from __future__ import annotations

import re
import unicodedata

PANTONE_HEX: dict[str, str] = {
    # Amarillos / cremas / naranjas
    "102": "#fce300",
    "102c": "#fce300",
    "1225": "#ffc845",
    "1225c": "#ffc845",
    "123": "#ffc72c",
    "123c": "#ffc72c",
    "136": "#fbbd40",
    "136c": "#fbbd40",
    "7401": "#f5e1a4",
    "7401c": "#f5e1a4",
    "7479": "#00b140",
    "7479c": "#00b140",
    "803": "#ffed00",
    "803c": "#ffed00",
    # Rojos / guindas / corales
    "1787": "#f4364c",
    "1787c": "#f4364c",
    "1795": "#d9272e",
    "1795c": "#d9272e",
    "185": "#e4002b",
    "185c": "#e4002b",
    "2010": "#ff8200",
    "2010c": "#ff8200",
    "227": "#a50050",
    "227c": "#a50050",
    "2345": "#ff7f32",
    "2345c": "#ff7f32",
    "805": "#ff585d",
    "805c": "#ff585d",
    # Rosas / magentas
    "190": "#f49ac1",
    "190c": "#f49ac1",
    "1905": "#f4a6c9",
    "1905c": "#f4a6c9",
    "203": "#f49ac1",
    "203c": "#f49ac1",
    "2038": "#d9027d",
    "2038c": "#d9027d",
    "2075": "#b884cb",
    "2075c": "#b884cb",
    "2087": "#8b5cf6",
    "2087c": "#8b5cf6",
    "211": "#f57eb6",
    "211c": "#f57eb6",
    "2114": "#9b7ede",
    "2114c": "#9b7ede",
    "2129": "#8c82c3",
    "2129c": "#8c82c3",
    "213": "#e31c79",
    "213c": "#e31c79",
    "218": "#e56db1",
    "218c": "#e56db1",
    "219": "#da1884",
    "219c": "#da1884",
    "2195": "#0077c8",
    "2195c": "#0077c8",
    "2197": "#0085ca",
    "2197c": "#0085ca",
    "230": "#f57eb6",
    "230c": "#f57eb6",
    "231": "#e85ca9",
    "231c": "#e85ca9",
    "232": "#df1995",
    "232c": "#df1995",
    "2369": "#a855f7",
    "2369c": "#a855f7",
    "2572": "#b390d4",
    "2572c": "#b390d4",
    "2582": "#9e479c",
    "2582c": "#9e479c",
    "2645": "#c4b5fd",
    "2645c": "#c4b5fd",
    "265": "#9063cd",
    "265c": "#9063cd",
    "2655": "#a882dd",
    "2655c": "#a882dd",
    "2715": "#8b84d7",
    "2715c": "#8b84d7",
    "2716": "#9fa3e3",
    "2716c": "#9fa3e3",
    "purple": "#bb29bb",
    "purplec": "#bb29bb",
    "reflexblue": "#001489",
    "reflexbluec": "#001489",
    "2736": "#1e22aa",
    "2736c": "#1e22aa",
    "279": "#418fde",
    "279c": "#418fde",
    "283": "#92c1e9",
    "283c": "#92c1e9",
    "284": "#6cace4",
    "284c": "#6cace4",
    "2925": "#009cde",
    "2925c": "#009cde",
    "298": "#41b6e6",
    "298c": "#41b6e6",
    "2995": "#00a9e0",
    "2995c": "#00a9e0",
    "636": "#71c5e8",
    "636c": "#71c5e8",
    "801": "#009ace",
    "801c": "#009ace",
    "806": "#ff0090",
    "806c": "#ff0090",
    "807": "#d6006e",
    "807c": "#d6006e",
    # Verdes / turquesas
    "2400": "#009a44",
    "2400c": "#009a44",
    "3248": "#6eceb2",
    "3248c": "#6eceb2",
    "3252": "#2cd5c4",
    "3252c": "#2cd5c4",
    "326": "#00b2a9",
    "326c": "#00b2a9",
    "3262": "#00bfb3",
    "3262c": "#00bfb3",
    "3265": "#00c7b1",
    "3265c": "#00c7b1",
    "332": "#8ce2d0",
    "332c": "#8ce2d0",
    "333": "#3cdbc0",
    "333c": "#3cdbc0",
    "3385": "#47d7ac",
    "3385c": "#47d7ac",
    "3545": "#47d7ac",
    "3545c": "#47d7ac",
    "355": "#009639",
    "355c": "#009639",
    "3570": "#43b02a",
    "3570c": "#43b02a",
    "375": "#97d700",
    "375c": "#97d700",
    "2297": "#84bd00",
    "2297c": "#84bd00",
}

BASE_COLOR_HEX: dict[str, str] = {
    "rojo": "#ef4444", "roj": "#ef4444", "roja": "#ef4444", "rojizo": "#ef4444",
    "guinda": "#881337", "gui": "#881337", "vino": "#881337", "vin": "#881337",
    "verde": "#22c55e", "ver": "#22c55e", "vrd": "#22c55e", "verdoso": "#22c55e",
    "menta": "#34d399", "oliva": "#65a30d", "oli": "#65a30d",
    "azul": "#3b82f6", "azu": "#3b82f6", "azl": "#3b82f6", "az": "#3b82f6",
    "azulino": "#2563eb", "marino": "#1d4ed8",
    "celeste": "#38bdf8", "cel": "#38bdf8",
    "turquesa": "#14b8a6", "tur": "#14b8a6", "tq": "#14b8a6",
    "aqua": "#22d3ee", "agua": "#22d3ee", "cian": "#06b6d4", "cyan": "#06b6d4",
    "amarillo": "#eab308", "ama": "#eab308", "amr": "#eab308", "amarilla": "#eab308",
    "mostaza": "#ca8a04", "mos": "#ca8a04",
    "naranja": "#f97316", "nar": "#f97316", "nja": "#f97316", "melon": "#fb923c",
    "coral": "#fb7185", "salmon": "#fb923c", "sandia": "#f43f5e",
    "rosa": "#ec4899", "ros": "#ec4899", "rosado": "#ec4899", "rosada": "#ec4899",
    "fucsia": "#d946ef", "fuc": "#d946ef", "fuxia": "#d946ef",
    "magenta": "#ec4899", "mag": "#ec4899", "mgt": "#ec4899",
    "violeta": "#8b5cf6", "vio": "#8b5cf6",
    "morado": "#8b5cf6", "mor": "#8b5cf6",
    "lila": "#a78bfa", "lil": "#a78bfa", "lavanda": "#a78bfa",
    "negro": "#1e293b", "neg": "#1e293b", "ngr": "#1e293b", "negra": "#1e293b",
    "blanco": "#f8fafc", "bla": "#f8fafc", "blc": "#f8fafc", "blanca": "#f8fafc",
    "marron": "#92400e", "mar": "#92400e", "cafe": "#92400e", "ocre": "#b45309",
    "ladrillo": "#b91c1c",
    "gris": "#94a3b8", "grs": "#94a3b8", "grisaceo": "#94a3b8",
    "plomo": "#64748b", "humo": "#64748b", "acero": "#94a3b8",
    "plateado": "#94a3b8", "plata": "#94a3b8", "plt": "#94a3b8", "pla": "#94a3b8",
    "dorado": "#f59e0b", "dor": "#f59e0b", "oro": "#f59e0b",
    "beige": "#d6c7a1", "bei": "#d6c7a1", "champagne": "#d6c7a1", "champan": "#d6c7a1",
    "crema": "#e7d9b9", "cre": "#e7d9b9", "marfil": "#e7d9b9",
    "perla": "#cbd5e1", "transparente": "#cbd5e1", "transp": "#cbd5e1",
    "multicolor": "#8b5cf6", "multi": "#8b5cf6",
}

NEUTRAL_FALLBACK = "#94a3b8"

LIGHT_HEXES = {"#f8fafc", "#ffffff", "#94a3b8", "#cbd5e1", "#e2e8f0", "#d6c7a1", "#e7d9b9"}


def _norm_segment(s: str) -> str:
    """Normaliza un segmento de color: quita tildes, minúsculas, colapsa espacios."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().strip()
    s = re.sub(r"[.,]+", " ", s)
    return " ".join(s.split())


def _resolve_segment(seg: str) -> str | None:
    """Resuelve un segmento de color (ej. 'ROJO 1795C', 'BLA', 'PANTONE 190C') a 1 hex."""
    norm = _norm_segment(seg)
    if not norm:
        return None

    # 1. Códigos nombrados especiales (purple / reflex blue)
    if "purple" in norm:
        return PANTONE_HEX["purplec"]
    if "reflex blue" in norm:
        return PANTONE_HEX["reflexbluec"]

    # 2. Buscar código Pantone explícito o numérico (ej. "1795c", "pantone 218c", "pantone298")
    pantone_match = re.search(r"\b(?:pantone\s*)?(\d{3,4})c?\b", norm)
    pantone_hx = PANTONE_HEX.get(pantone_match.group(1)) if pantone_match else None

    # 3. Buscar palabra base de color en el segmento
    base_hx = None
    for tok in norm.split():
        if tok in BASE_COLOR_HEX:
            base_hx = BASE_COLOR_HEX[tok]
            break

    # Prioridad: Pantone exacto > Color base > Neutro si solo había un Pantone desconocido
    if pantone_hx:
        return pantone_hx
    if base_hx:
        return base_hx
    if pantone_match:
        return "#94a3b8"
    return None


def color_hexes(nombre: str, max_dots: int = 3) -> list[str]:
    """Resuelve los hex de un nombre de color separando primero por '-' o '/'."""
    raw = (nombre or "").strip()
    if not raw:
        return [NEUTRAL_FALLBACK]

    if _norm_segment(raw) in {"surtido", "surtidos"}:
        return ["#94a3b8"]

    # Dividir por separadores de combinación ('-' o '/') antes de tokenizar palabras
    segments = [s.strip() for s in re.split(r"[-/]+", raw) if s.strip()]

    hexes: list[str] = []
    for seg in segments:
        hx = _resolve_segment(seg)
        if hx:
            hexes.append(hx)
        if len(hexes) >= max_dots:
            break

    return hexes or [NEUTRAL_FALLBACK]
