from __future__ import annotations

import re

from src.core.xls_fallback import leer_xls_fallback
from src.core.taxonomy import parse_fila_categoria, es_fila_total, Taxonomia, NIVELES


def _tax_from_state(state: dict) -> Taxonomia | None:
    if any(state.get(n) is not None for n in NIVELES):
        return Taxonomia(
            linea=state.get("linea"),
            grupo=state.get("grupo"),
            tipo=state.get("tipo"),
            familia=state.get("familia"),
        )
    return None


def parse_source1_rows(filas: list[list[str]], skip: int = 10) -> dict[str, dict[str, dict]]:
    if not filas:
        return {}

    resultado: dict[str, dict[str, dict]] = {}
    last_sku, last_desc = "", ""
    tax_state: dict[str, object | None] = {n: None for n in NIVELES}

    for idx, row in enumerate(filas):
        # 1) Categoría / total antes de filtros de longitud
        cats = parse_fila_categoria(row)
        if cats:
            for nivel, cat in cats.items():
                tax_state[nivel] = cat
                # reset inferiores
                if nivel in NIVELES:
                    pos = NIVELES.index(nivel)
                    for inf in NIVELES[pos + 1:]:
                        tax_state[inf] = None
            continue

        # metadata skip: solo para filas de datos
        if idx < skip:
            continue

        if es_fila_total(row):
            last_sku = ""
            continue

        if len(row) < 17:
            continue

        r_sku = str(row[1] or "").strip().lstrip("'")
        r_desc = str(row[2] or "").strip()
        r_sku_upper = r_sku.upper()

        if r_sku_upper in ("TOTAL", "SUBTOTAL", "TOTAL GENERAL") or r_sku_upper.startswith("TOTAL"):
            last_sku = ""
            continue

        if r_sku and r_sku_upper not in (".", "ARTÍCULO", "ARTICULO"):
            last_sku = r_sku
            last_desc = r_desc

        if not last_sku:
            continue

        almacen_raw = str(row[9] or "").strip().upper()
        stock_raw = str(row[13] or "0").strip()
        pred_raw = str(row[16] or "0").strip() if len(row) > 16 else "0"

        try:
            stock = _parse_cant(stock_raw)
            pred = _parse_cant(pred_raw) if pred_raw else 0
        except (ValueError, TypeError, AttributeError):
            continue

        almacen_row = resultado.setdefault(almacen_raw, {})
        if last_sku not in almacen_row:
            entry = {"stock": 0, "predespacho": 0, "descripcion": last_desc}
            tax = _tax_from_state(tax_state)
            if tax is not None:
                entry["taxonomia"] = tax
            almacen_row[last_sku] = entry
        else:
            # primera no nula gana
            if "taxonomia" not in almacen_row[last_sku]:
                tax = _tax_from_state(tax_state)
                if tax is not None:
                    almacen_row[last_sku]["taxonomia"] = tax
            if not almacen_row[last_sku].get("descripcion") and last_desc:
                almacen_row[last_sku]["descripcion"] = last_desc

        almacen_row[last_sku]["stock"] += stock
        almacen_row[last_sku]["predespacho"] += pred

    return resultado


def parse_source1_all(path: str) -> dict[str, dict[str, dict]]:
    filas = leer_xls_fallback(path)
    if not filas:
        return {}
    return parse_source1_rows(filas, 10)


def parse_source1(path: str) -> dict[str, dict]:
    return agregar_almacenes(parse_source1_all(path), ["VES"])


def agregar_almacenes(
    data: dict[str, dict[str, dict]],
    warehouses: list[str],
) -> dict[str, dict]:
    resultado: dict[str, dict] = {}
    for w in warehouses:
        w_upper = w.strip().upper()
        for sku, info in data.get(w_upper, {}).items():
            if sku not in resultado:
                entry = {
                    "stock": 0,
                    "predespacho": 0,
                    "descripcion": info.get("descripcion", ""),
                }
                if info.get("taxonomia") is not None:
                    entry["taxonomia"] = info.get("taxonomia")
                resultado[sku] = entry
            resultado[sku]["stock"] += info.get("stock", 0)
            resultado[sku]["predespacho"] += info.get("predespacho", 0)
            if not resultado[sku].get("descripcion") and info.get("descripcion"):
                resultado[sku]["descripcion"] = info.get("descripcion")
            if resultado[sku].get("taxonomia") is None and info.get("taxonomia") is not None:
                resultado[sku]["taxonomia"] = info.get("taxonomia")
    return resultado


def parse_source2_con_taxonomia(path: str) -> tuple[dict[str, list[tuple[str, str, int]]], dict[str, dict[str, str]]]:
    from bs4 import BeautifulSoup

    resultado: dict[str, list[tuple[str, str, int]]] = {}
    tax_map: dict[str, dict[str, str]] = {}
    last_sku = ""
    last_modelo = ""
    last_grupo = ""
    last_tipo = ""
    last_familia = ""

    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return resultado, tax_map

    content = raw.decode("utf-8", errors="replace")
    soup = BeautifulSoup(content, "html.parser")
    rows = soup.find_all("tr")

    def _set_tax(sku: str):
        if not sku:
            return
        cur = tax_map.setdefault(sku, {"grupo": "", "tipo": "", "familia": ""})
        if last_grupo and not cur["grupo"]:
            cur["grupo"] = last_grupo
        if last_tipo and not cur["tipo"]:
            cur["tipo"] = last_tipo
        if last_familia and not cur["familia"]:
            cur["familia"] = last_familia

    for row in rows:
        cells = row.find_all(["td", "th"])
        tags = [c.name for c in cells]
        texts = [c.get_text(strip=True) for c in cells]
        n = len(cells)

        if n <= 1:
            continue

        last_is_td = tags[-1] == "td"
        if not last_is_td:
            # fila jerárquica/header: intentar capturar grupo/tipo/familia si vienen como texto
            joined = " ".join(texts).upper()
            # no confiamos ciegamente; solo si parecen etiquetas
            continue

        if n >= 5:
            mappings = {8: (3, 5, 6, 7), 7: (2, 4, 5, 6), 6: (1, 3, 4, 5), 5: (0, 2, 3, 4)}
            i_sku, i_mod, i_col, i_cant = mappings[n]
            sku_raw = texts[i_sku]
            modelo_raw = texts[i_mod]
            color_raw = texts[i_col]
            cant_text = texts[i_cant]

            if n == 8:
                # Grupo, Tipo, Familia, Código, Descripción, Modelo, Color, Cantidad
                g = texts[0].strip()
                t = texts[1].strip()
                f = texts[2].strip()
                if g:
                    last_grupo = g
                if t:
                    last_tipo = t
                if f:
                    last_familia = f
            elif n == 7:
                # Layout variable: no inferir grupo/tipo/familia por heurística ambigua.
                # Solo se usa taxonomía explícita de n==8 para evitar clasificación falsa.
                pass

            if sku_raw:
                last_sku = sku_raw.lstrip("'").strip()
            if modelo_raw:
                last_modelo = "" if modelo_raw in ("S/M", "") else modelo_raw

            target_color = _normalize_color(color_raw)
            if target_color is None:
                continue

            cant = _parse_cant(cant_text, strip_trailing_decimal_zeros=True)
            if not last_sku:
                continue

            _add_row(resultado, last_sku, target_color, last_modelo, cant)
            _set_tax(last_sku)

        elif n == 3:
            modelo_raw = texts[0]
            color_raw = texts[1]
            cant_text = texts[2]

            if modelo_raw:
                if modelo_raw in ("S/M", ""):
                    last_modelo = ""
                else:
                    last_modelo = modelo_raw

            target_color = _normalize_color(color_raw)
            if target_color is None:
                continue
            cant = _parse_cant(cant_text, strip_trailing_decimal_zeros=True)
            _add_row(resultado, last_sku, target_color, last_modelo, cant)
            _set_tax(last_sku)

        elif n == 2:
            color_raw = texts[0]
            cant_text = texts[1]
            target_color = _normalize_color(color_raw)
            if target_color is None:
                continue
            cant = _parse_cant(cant_text, strip_trailing_decimal_zeros=True)
            _add_row(resultado, last_sku, target_color, last_modelo, cant)
            _set_tax(last_sku)

    # limpiar entradas vacías
    tax_map = {k: v for k, v in tax_map.items() if any(v.values())}
    return resultado, tax_map


def parse_source2(path: str) -> dict[str, list[tuple[str, str, int]]]:
    colores, _ = parse_source2_con_taxonomia(path)
    return colores


def _parse_cant(text: str, strip_trailing_decimal_zeros: bool = False) -> int:
    try:
        s = str(text).strip().replace("\xa0", "").replace(" ", "")
        if strip_trailing_decimal_zeros:
            s = re.sub(r"([.,])000$", "", s)
        if not s:
            return 0
        if "," in s and "." in s:
            # el último separador es decimal
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            parts = s.split(",")
            if len(parts) == 2 and len(parts[1]) == 3 and parts[0].lstrip("-").isdigit():
                s = s.replace(",", "")  # miles
            else:
                s = s.replace(",", ".")
        elif "." in s:
            parts = s.split(".")
            if len(parts) == 2 and len(parts[1]) == 3 and parts[0].lstrip("-").isdigit():
                s = s.replace(".", "")  # miles
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def _normalize_color(raw: str) -> str | None:
    if not raw:
        return None
    if raw == "S/C":
        return "SIN COLOR"
    return raw


def _is_sm(raw: str) -> bool:
    return raw in ("S/M", "")


def _add_row(
    result: dict[str, list[tuple[str, str, int]]],
    sku: str,
    color: str | None,
    modelo: str,
    cant: int,
):
    if not sku or not color or cant <= 0:
        return
    result.setdefault(sku, []).append((color, modelo, cant))
