"""Generación de reportes XLSX/HTML."""
from __future__ import annotations

import base64
import json
import os
import tempfile
from datetime import datetime

from openpyxl import Workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

from src.core.constants import (
    COLOR_SIN_COLOR,
    REPORT_FILENAME_FORMAT,
    WAREHOUSE_PRINCIPAL,
    WAREHOUSE_ALTERNATIVAS,
)
from src.core.models import ProductoConsolidado


def _tax_cells(p: ProductoConsolidado) -> list[str]:
    tax = p.taxonomia
    if not tax:
        return ["", "", "", ""]
    return [
        tax.etiqueta("linea"),
        tax.etiqueta("grupo"),
        tax.etiqueta("tipo"),
        tax.etiqueta("familia"),
    ]


def generar_reporte_xlsx(
    productos: list[ProductoConsolidado],
    path: str,
    source1_raw: dict[str, dict[str, dict]] | None = None,
):
    """Genera un reporte XLSX con dos hojas: Con Color y Sin Color."""
    wb = Workbook()
    wb.properties.creator = "ccusi"
    wb.properties.description = "Generado por G360"

    warehouses = sorted(
        c for c in (source1_raw or {}).keys() if c != "VES"
    )

    username = os.environ.get("G360_S2_USER", "")
    today_str = datetime.now().strftime(REPORT_FILENAME_FORMAT)

    def _warehouse_vals(sku: str) -> list:
        if not source1_raw:
            return [None] * len(warehouses)
        return [
            max(0, source1_raw.get(w, {}).get(sku, {}).get("stock", 0)
                - source1_raw.get(w, {}).get(sku, {}).get("predespacho", 0))
            or None
            for w in warehouses
        ]

    def _has_real_color(p: ProductoConsolidado) -> bool:
        return any(c.nombre != COLOR_SIN_COLOR for c in p.colores)

    # ── Styles ─────────────────────────────────────────────────────────
    title_font = Font(bold=True, size=14, color="ffffff")
    title_fill = PatternFill(start_color="1B3A5C", end_color="1B3A5C", fill_type="solid")
    header_font = Font(bold=True, size=11, color="ffffff")
    header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    def _write_sheet(ws, title_suffix, headers, data_rows):
        ncols = len(headers)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
        c = ws.cell(row=1, column=1)
        c.value = f"Reporte de Stock - Colores | {title_suffix} | Usuario: {username} | {today_str}"
        c.font = title_font
        c.fill = title_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 30

        for ci, h in enumerate(headers, start=1):
            cell = ws.cell(row=2, column=ci, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center")
            cell.border = thin_border

        for ri, row_data in enumerate(data_rows, start=3):
            for ci, val in enumerate(row_data, start=1):
                cell = ws.cell(row=ri, column=ci, value=val)
                cell.border = thin_border

        ws.freeze_panes = "A3"

        for col in ws.columns:
            real_cells = [c for c in col if not isinstance(c, MergedCell)]
            if not real_cells:
                continue
            max_len = max((len(str(c.value or "")) for c in real_cells), default=8)
            ws.column_dimensions[real_cells[0].column_letter].width = min(max_len + 3, 40)

    # ── Sheet 1: Con Color ─────────────────────────────────────────────
    headers1 = ["#", "SKU", "Descripción", "Linea", "Grupo", "Tipo", "Familia",
                "Stock", "Predesp", "Disponible", "Modelo", "Color", "Cantidad"]
    for w in warehouses:
        headers1.append(w)

    rows1 = []
    i = 1
    for p in sorted(productos, key=lambda x: x.sku):
        if not _has_real_color(p):
            continue
        wh_vals = _warehouse_vals(p.sku)
        tax = _tax_cells(p)
        for c in sorted(p.colores, key=lambda x: x.nombre):
            if c.nombre == COLOR_SIN_COLOR:
                continue
            if c.disenos:
                for d in sorted(c.disenos, key=lambda x: x.nombre):
                    rows1.append([i, p.sku, p.descripcion, *tax, p.stock_referencial,
                                  p.predespacho_total, p.disponible,
                                  d.nombre, c.nombre, d.cantidad] + wh_vals)
                    i += 1
            else:
                rows1.append([i, p.sku, p.descripcion, *tax, p.stock_referencial,
                              p.predespacho_total, p.disponible,
                              "", c.nombre, c.total] + wh_vals)
                i += 1

    ws1 = wb.active
    assert ws1 is not None
    ws1.title = "Con Color"
    _write_sheet(ws1, "Con Color", headers1, rows1)

    # ── Sheet 2: Sin Color ─────────────────────────────────────────────
    headers2 = ["#", "SKU", "Descripción", "Linea", "Grupo", "Tipo", "Familia",
                "Stock", "Predesp", "Disponible"]
    for w in warehouses:
        headers2.append(w)

    rows2 = []
    for j, p in enumerate(sorted(productos, key=lambda x: x.sku), start=1):
        if _has_real_color(p):
            continue
        rows2.append([j, p.sku, p.descripcion, *_tax_cells(p), p.stock_referencial,
                       p.predespacho_total, p.disponible] + _warehouse_vals(p.sku))

    ws2 = wb.create_sheet("Sin Color")
    _write_sheet(ws2, "Sin Color", headers2, rows2)

    wb.save(path)



def _wh_key(name: str) -> str:
    """Normaliza una clave de almacén: mayúsculas, sin espacios."""
    return str(name or "").strip().upper()


def _warehouses_index(source1_raw: dict | None) -> dict[str, dict[str, dict]]:
    """Vista canónica de source1_raw por {almacen: {sku: {stock, predespacho, descripcion, taxonomia}}}.

    Ignora claves vacías. Colisiones de claves normalizadas (p.ej. "121" y " 121 ")
    agregan stock y predespacho de forma determinista; conservan la primera
    descripción/taxonomía no vacía.
    """
    index: dict[str, dict[str, dict]] = {}
    if not source1_raw:
        return index
    for almacen, skus in (source1_raw or {}).items():
        w = _wh_key(almacen)
        if not w:
            continue
        sku_map = index.setdefault(w, {})
        if not isinstance(skus, dict):
            continue
        for sku, info in skus.items():
            if not sku:
                continue
            entry = sku_map.setdefault(sku, {"stock": 0, "predespacho": 0})
            if isinstance(info, dict):
                entry["stock"] = entry.get("stock", 0) + int(info.get("stock", 0) or 0)
                entry["predespacho"] = entry.get("predespacho", 0) + int(info.get("predespacho", 0) or 0)
                if not entry.get("descripcion") and info.get("descripcion"):
                    entry["descripcion"] = info.get("descripcion")
                if "taxonomia" not in entry and info.get("taxonomia") is not None:
                    entry["taxonomia"] = info.get("taxonomia")
    return index


def _metrics_ves(p: ProductoConsolidado, source1_raw: dict | None) -> dict:
    """Métricas del almacén VES con fallback a consolidado."""
    index = _warehouses_index(source1_raw)
    ves = index.get(WAREHOUSE_PRINCIPAL, {}).get(p.sku)
    if ves:
        stock = int(ves.get("stock", 0) or 0)
        predespacho = int(ves.get("predespacho", 0) or 0)
        return {
            "stock": stock,
            "predespacho": predespacho,
            "disponible": max(0, stock - predespacho),
            "origen": "s1_raw",
        }
    return {
        "stock": int(p.stock_referencial or 0),
        "predespacho": int(p.predespacho_total or 0),
        "disponible": int(p.disponible or 0),
        "origen": "consolidado",
    }


def _alternativas(sku: str, source1_raw: dict | None) -> list[dict]:
    """Alternativas informativas de WAREHOUSE_ALTERNATIVAS.

    Solo almacenes en la whitelist y solo si stock>0 o predespacho>0.
    """
    index = _warehouses_index(source1_raw)
    out: list[dict] = []
    for code in WAREHOUSE_ALTERNATIVAS:
        entry = index.get(code, {}).get(sku)
        if not entry:
            continue
        stock = int(entry.get("stock", 0) or 0)
        predespacho = int(entry.get("predespacho", 0) or 0)
        if stock <= 0 and predespacho <= 0:
            continue
        out.append({
            "almacen": code,
            "stock": stock,
            "predespacho": predespacho,
            "disponible": max(0, stock - predespacho),
        })
    return out


def _surtido(p: ProductoConsolidado) -> dict:
    """Surtido de colores: n_colores reales distintos (excluyendo SIN COLOR),
    total_colores = suma de unidades, has_color."""
    reales = [c for c in p.colores if (c.nombre or "").strip().upper() != COLOR_SIN_COLOR]
    n_colores = len(reales)
    total_colores = sum(int(c.total or 0) for c in reales)
    return {
        "has_color": n_colores > 0,
        "n_colores": n_colores,
        "total_colores": total_colores,
    }


def _alertas_payload(p: ProductoConsolidado, ves: dict, total_colores: int) -> list[dict]:
    """Payload de alertas: conserva tipo/mensaje/severidad, sin duplicados por tipo.
    Agrega alertas de presentación (solo UI) cuando aplican y no existen.
    """
    seen: set[str] = set()
    out: list[dict] = []
    for a in p.alertas or []:
        t = str(a.tipo)
        if t in seen:
            continue
        seen.add(t)
        out.append({
            "tipo": t,
            "mensaje": a.mensaje,
            "severidad": str(a.severidad),
        })

    def _add(tipo: str, mensaje: str, severidad: str) -> None:
        if tipo in seen:
            return
        seen.add(tipo)
        out.append({"tipo": tipo, "mensaje": mensaje, "severidad": severidad})

    pred = int(ves.get("predespacho", 0) or 0)
    stock = int(ves.get("stock", 0) or 0)
    if pred > stock:
        _add("PREDESPACHO_EXCEDE_STOCK",
             f"Predespacho ({pred}) excede stock ({stock})", "alta")
    if total_colores > stock:
        _add("COLORES_EXCEDEN_STOCK",
             f"Total colores ({total_colores}) excede stock ({stock})", "alta")
    elif 0 < total_colores < stock:
        _add("COLORES_MENOR_A_STOCK",
             f"Total colores ({total_colores}) menor a stock ({stock})", "info")
    return out


def _build_products(productos: list[ProductoConsolidado], source1_raw: dict | None) -> list[dict]:
    """Payload de productos ordenado por SKU."""
    payload: list[dict] = []
    for p in sorted(productos, key=lambda x: x.sku):
        ves = _metrics_ves(p, source1_raw)
        s = _surtido(p)
        total_colores = s["total_colores"]
        max_cant = 1
        colors: list[dict] = []
        reales = [c for c in p.colores if (c.nombre or "").strip().upper() != COLOR_SIN_COLOR]
        for c in reales:
            for d in (c.disenos or []):
                qty = int(d.cantidad or 0)
                colors.append({
                    "modelo": d.nombre or "",
                    "color": c.nombre or "",
                    "cantidad": qty,
                    "dots": _color_hexes(c.nombre or ""),
                })
                max_cant = max(max_cant, qty)
            if not c.disenos:
                qty = int(c.total or 0)
                colors.append({
                    "modelo": "",
                    "color": c.nombre or "",
                    "cantidad": qty,
                    "dots": _color_hexes(c.nombre or ""),
                })
                max_cant = max(max_cant, qty)
        max_cant = max_cant or 1

        alertas = _alertas_payload(p, ves, total_colores)
        payload.append({
            "sku": p.sku,
            "descripcion": p.descripcion,
            "linea": p.taxonomia.etiqueta("linea") if p.taxonomia else "",
            "grupo": p.taxonomia.etiqueta("grupo") if p.taxonomia else "",
            "tipo": p.taxonomia.etiqueta("tipo") if p.taxonomia else "",
            "familia": p.taxonomia.etiqueta("familia") if p.taxonomia else "",
            "ves": ves,
            "surtido": s,
            "alertas": alertas,
            "colors": colors,
            "max_cant": max_cant,
            "alternativas": _alternativas(p.sku, source1_raw),
        })
    return payload


def _norm_color_token(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().strip()
    for ch in ['/', '_', '-', '.', ',']:
        s = s.replace(ch, ' ')
    return ' '.join(s.split())


def _color_hexes(nombre: str) -> list[str]:
    pantone = {
        "211": "#F57EB6", "211c": "#F57EB6",
        "219": "#DA1884", "219c": "#DA1884",
        "298": "#41B6E6", "298c": "#41B6E6",
        "375": "#97D700", "375c": "#97D700",
    }
    base = {
        "rojo": "#ef4444", "roj": "#ef4444", "roja": "#ef4444",
        "verde": "#22c55e", "ver": "#22c55e", "vrd": "#22c55e",
        "azul": "#3b82f6", "azu": "#3b82f6", "az": "#3b82f6",
        "amarillo": "#eab308", "ama": "#eab308", "amr": "#eab308", "amarilla": "#eab308",
        "naranja": "#f97316", "nar": "#f97316", "nja": "#f97316",
        "violeta": "#8b5cf6", "vio": "#8b5cf6",
        "rosa": "#ec4899", "ros": "#ec4899", "rosado": "#ec4899", "rosada": "#ec4899",
        "negro": "#1e293b", "neg": "#1e293b", "ngr": "#1e293b", "negra": "#1e293b",
        "blanco": "#94a3b8", "bla": "#94a3b8", "blc": "#94a3b8", "blanca": "#94a3b8",
        "marron": "#92400e", "mar": "#92400e", "cafe": "#92400e",
        "gris": "#94a3b8", "grs": "#94a3b8",
        "celeste": "#38bdf8", "cel": "#38bdf8",
        "lila": "#a78bfa", "lil": "#a78bfa",
        "turquesa": "#14b8a6", "tur": "#14b8a6", "tq": "#14b8a6",
        "fucsia": "#d946ef", "fuc": "#d946ef", "fuxia": "#d946ef",
        "magenta": "#ec4899", "mag": "#ec4899",
        "dorado": "#f59e0b", "dor": "#f59e0b", "oro": "#f59e0b",
        "plateado": "#94a3b8", "plata": "#94a3b8", "plt": "#94a3b8",
        "morado": "#8b5cf6", "mor": "#8b5cf6",
        "coral": "#fb7185",
        "salmon": "#fb923c",
        "beige": "#d6c7a1", "bei": "#d6c7a1",
        "crema": "#e7d9b9", "cre": "#e7d9b9",
        "vino": "#881337", "vin": "#881337", "guinda": "#881337",
        "mostaza": "#ca8a04", "mos": "#ca8a04",
        "oliva": "#65a30d", "oli": "#65a30d",
        "aqua": "#22d3ee", "agua": "#22d3ee",
        "cian": "#06b6d4", "cyan": "#06b6d4",
        "perla": "#cbd5e1",
        "humo": "#64748b",
        "transparente": "#cbd5e1", "transp": "#cbd5e1",
        "multicolor": "#8b5cf6", "multi": "#8b5cf6",
        "plomo": "#64748b", "acero": "#94a3b8", "marfil": "#e7d9b9",
        "champagne": "#d6c7a1", "champan": "#d6c7a1",
        "marino": "#1d4ed8", "azulino": "#3b82f6",
        "rojizo": "#ef4444", "verdoso": "#22c55e", "grisaceo": "#94a3b8",
        "ocre": "#b45309", "ladrillo": "#b91c1c", "lavanda": "#a78bfa",
        "menta": "#34d399", "melon": "#fb923c", "sandia": "#f43f5e",
    }
    norm = _norm_color_token(nombre)
    parts = [p2 for p2 in norm.split() if p2]
    hexes = []
    for part in parts:
        if part in base:
            hx = base[part]
            if hx not in hexes:
                hexes.append(hx)
        if len(hexes) >= 3:
            break
    if not hexes and norm in base:
        hexes = [base[norm]]
    if not hexes:
        for tok in parts:
            t = tok.replace('c', '') if tok.endswith('c') and tok[:-1].isdigit() else tok
            if t in pantone:
                hexes = [pantone[t]]; break
            if tok in pantone:
                hexes = [pantone[tok]]; break
    return hexes or ["#0F766E"]


def generar_reporte_html(
    productos: list[ProductoConsolidado],
    path: str,
    source1_raw: dict[str, dict[str, dict]] | None = None,
):
    """Genera un reporte HTML autocontenido con opción de exportar XLSX."""
    all_warehouses = sorted((source1_raw or {}).keys())
    warehouses = [w for w in all_warehouses if w.upper() == "VES"]

    tmp_xlsx = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
    tmp_xlsx.close()
    try:
        generar_reporte_xlsx(productos, tmp_xlsx.name, source1_raw)
        with open(tmp_xlsx.name, "rb") as f:
            xlsx_b64 = base64.b64encode(f.read()).decode("ascii")
    finally:
        try:
            os.unlink(tmp_xlsx.name)
        except Exception:
            pass

    products = _build_products(productos, source1_raw)

    data = {
        "products": products,
        "warehouses": [WAREHOUSE_PRINCIPAL],
        "alt_warehouses": list(WAREHOUSE_ALTERNATIVAS),
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "user": os.environ.get("G360_S2_USER", ""),
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    title = f"Reporte de Stock - Colores | {datetime.now().strftime(REPORT_FILENAME_FORMAT)}"

    html = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>__TITLE__</title>
<style>
:root{--bg:#f8fafc;--surface:#fff;--surface2:#f1f5f9;--text:#0f172a;--muted:#475569;--border:#e2e8f0;--accent:#0F766E;--danger:#dc2626;--warn:#d97706;--info:#1d4ed8}
*{box-sizing:border-box}body{margin:0;font-family:Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--text);font-size:15px;padding:12px;padding-bottom:calc(12px + env(safe-area-inset-bottom));padding-top:calc(12px + env(safe-area-inset-top));padding-left:env(safe-area-inset-left);padding-right:env(safe-area-inset-right)}
.wrap{max-width:1200px;margin:0 auto}
.header{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap;margin-bottom:14px}
.header-left{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.btn-xlsx{background:var(--accent);color:#fff;border:none;padding:8px 12px;border-radius:8px;cursor:pointer;font-weight:600;font-size:13px;min-height:40px}
h1{margin:0;font-size:20px}.sub{color:var(--muted);font-size:13px;margin-top:4px}
@media (max-width: 719px){
  .header-left{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
  h1{font-size:17px}
  .btn-xlsx{width:auto;padding:10px 14px}
}
.actions{display:flex;gap:8px;flex-wrap:wrap}
button{background:var(--accent);color:#fff;border:none;padding:10px 14px;border-radius:8px;cursor:pointer;font-weight:600;font-size:14px;min-height:44px}
button.secondary{background:#fff;color:var(--text);border:1px solid var(--border)}
button.ghost{background:transparent;color:var(--muted);border:1px solid var(--border);border-radius:8px;padding:6px 10px;min-height:40px;cursor:pointer}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:10px 0 14px}
@media (max-width: 719px){
  .kpis{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;gap:8px;margin:10px 0 14px;scrollbar-width:none}
  .kpis::-webkit-scrollbar{display:none}
  .kpi{flex:0 0 auto;width:150px;scroll-snap-align:center}
}
.kpi{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px}
.kpi .v{font-size:20px;font-weight:700}.kpi .l{font-size:12px;color:var(--muted)}
.filters{display:grid;grid-template-columns:2fr repeat(5,minmax(0,1fr));gap:8px;margin-bottom:12px}
input,select{width:100%;padding:9px 10px;border:1px solid var(--border);border-radius:8px;background:#fff;color:var(--text);font-size:14px;min-height:44px}
.cards{display:grid;grid-template-columns:1fr;gap:10px;margin-bottom:14px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px;overflow-wrap:anywhere}
.card .sku{color:var(--accent);font-weight:700;font-size:15px}
.card .tax{font-size:12px;color:var(--muted)}
.card .main-row{display:flex;gap:10px;align-items:flex-start;margin-top:8px}
.card .big{font-size:26px;font-weight:700}
.card .tag{font-size:11px;color:var(--muted);background:var(--surface2);border-radius:6px;padding:2px 8px;display:inline-block;margin-top:2px}
.card .sec{display:flex;gap:12px;margin-top:8px;flex-wrap:wrap}
.card .sec-item{font-size:13px}
.card .sec-item b{color:var(--text)}
.surtido{margin-top:8px}
.surtido .title{font-weight:700;font-size:13px;margin-bottom:4px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.surtido button.ver{background:transparent;border:1px solid var(--border);color:var(--accent);border-radius:8px;padding:6px 10px;font-size:13px;cursor:pointer;min-height:40px}
.surtido .colors{max-height:0;opacity:0;overflow:hidden;transition:max-height .25s ease,opacity .2s ease;display:flex;flex-direction:column;gap:4px}
.surtido .colors.open{max-height:600px;opacity:1}
.surtido .color{display:flex;align-items:center;gap:8px;font-size:13px}
.alt{margin-top:8px;font-size:11.5px;color:var(--muted);background:var(--surface2);border-radius:8px;padding:6px 10px;overflow-wrap:anywhere}
.alerts{margin-top:8px;display:flex;flex-wrap:wrap;gap:6px}
.badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:11px;font-weight:600}
.badge.alta{background:#fef2f2;color:#991b1b;border:1px solid #fecaca}
.badge.media,.badge.baja{background:#fffbeb;color:#92400e;border:1px solid #fcd34d}
.badge.info{background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe}
.badge-alt{background:var(--surface2);color:var(--muted);border:1px solid var(--border)}
.legend{font-size:11px;color:var(--muted);margin-top:6px}
.pager{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:10px;flex-wrap:wrap}
#pageInfo{font-size:12px;color:var(--muted)}
.footer{margin-top:10px;color:var(--muted);font-size:12px}
.btn-scroll-top{position:fixed;bottom:24px;right:24px;background:var(--accent);color:#fff;border:none;border-radius:50%;width:48px;height:48px;cursor:pointer;font-size:20px;font-weight:700;box-shadow:0 4px 12px rgba(0,0,0,.25);opacity:0;visibility:hidden;transition:opacity .25s,visibility .25s;z-index:60;padding:0}
.btn-scroll-top.show{opacity:1;visibility:visible}
@media (max-width: 719px){
  .btn-scroll-top{bottom:calc(24px + env(safe-area-inset-bottom));right:env(safe-area-inset-right)}
}
@media (min-width: 720px){
  .btn-filtros{display:none}
  .filters-backdrop{display:none}
  .filters{position:static;box-shadow:none;border-top:none;padding:0;background:transparent}
}
@media (min-width: 720px){.cards{grid-template-columns:repeat(2,1fr)}}
@media (min-width: 1100px){.cards{grid-template-columns:repeat(3,1fr)}}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div class="header-left">
      <div class="header-title"><h1>Reporte de Stock - Colores</h1><div class="sub" id="subtitle"></div></div>
      <button class="btn-xlsx" onclick="exportXlsx()">Exportar XLSX</button>
    </div>
    <div class="actions">
      <button onclick="toggleAllFiltered(true)">Expandir todo</button>
      <button class="secondary" onclick="toggleAllFiltered(false)">Contraer todo</button>
    </div>
  </div>
  <div class="legend">Predespacho = comprometido/en proceso (no usable). Las alternativas son informativas, no suman al techo VES.</div>
  <div class="kpis" id="kpis"></div>
  <div class="filters-wrap">
    <div class="filters" id="filtersPanel">
      <input id="q" placeholder="Buscar SKU / descripción / modelo / color" oninput="page=0;render()">
      <select id="fTipo" onchange="page=0;render()"><option value="">Todos</option><option value="con_color">Con color</option><option value="sin_color">Sin color</option></select>
      <select id="fGrupo" onchange="onTaxChange('grupo')"></select>
      <select id="fTipoTax" onchange="onTaxChange('tipo')"></select>
      <select id="fFamilia" onchange="onTaxChange('familia')"></select>
      <select id="fAlertas" onchange="page=0;render()"><option value="">Todas</option><option value="con">Con alertas</option><option value="sin">Sin alertas</option></select>
      <div class="filters-actions">
        <button class="secondary" onclick="limpiarFiltros();closeFilters()">Limpiar</button>
        <button onclick="closeFilters()">Ver resultados</button>
      </div>
    </div>
    <button class="btn-filtros" onclick="toggleFilters()" id="btnFiltros">Filtros</button>
    <div class="filters-backdrop" id="filtersBackdrop" onclick="closeFilters()"></div>
  </div>
  <ul class="cards" id="cards"></ul>
  <div class="pager">
    <div class="footer" id="footer"></div>
    <div style="display:flex;gap:8px;align-items:center">
      <select id="pageSize" onchange="pageSize=Number(this.value);page=0;render()" style="width:auto;padding:6px 8px"><option value="25">25</option><option value="50" selected>50</option><option value="100">100</option></select>
      <button class="secondary ghost" onclick="page=Math.max(0,page-1);render()">Anterior</button>
      <span id="pageInfo" class="muted" style="font-size:12px"></span>
      <button class="secondary ghost" onclick="page=Math.min(maxPage(),page+1);render()">Siguiente</button>
    </div>
  </div>
  <button id="btnScrollTop" class="btn-scroll-top" onclick="scrollToTop()">▲</button>
</div>
<script>
/*G360_DATA_START*/ const DATA = __DATA__; /*G360_DATA_END*/
const XLSX_B64 = "__XLSX__";
let sortK='__tax', sortAsc=true, expanded=new Set(), page=0, pageSize=50, activeKpi=null;
function esc(s){return String(s??'').replace(/[&<>"']/g,m=>({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[m]))}
function uniqByHierarchy(key){
  const g=document.getElementById('fGrupo').value, tt=document.getElementById('fTipoTax').value;
  return [...new Set(DATA.products.filter(r=>{
    if(key!=='grupo' && g && r.grupo!==g) return false;
    if(key==='familia' && tt && r.tipo!==tt) return false;
    return true;
  }).map(r=>r[key]).filter(Boolean))].sort();
}
function fillSelect(id,key,label,keep){
  const s=document.getElementById(id); const cur=keep? s.value : '';
  const vals=uniqByHierarchy(key);
  s.innerHTML=`<option value="">${label}</option>`+vals.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('');
  if(vals.includes(cur)) s.value=cur; else s.value='';
}
function refreshTaxFilters(){
  fillSelect('fGrupo','grupo','Todos los grupos',true);
  fillSelect('fTipoTax','tipo','Todos los tipos',true);
  fillSelect('fFamilia','familia','Todas las familias',true);
}
refreshTaxFilters();
document.getElementById('subtitle').textContent = `Generado: ${DATA.generated}${DATA.user? ' | Usuario: '+DATA.user:''} | ${DATA.products.length} SKUs`;
function colorState(nc){return nc===0?'0':(nc===1?'1':'2+');}
function getFiltered(){
  const q=document.getElementById('q').value.toLowerCase().trim();
  const t=document.getElementById('fTipo').value, g=document.getElementById('fGrupo').value, tt=document.getElementById('fTipoTax').value, f=document.getElementById('fFamilia').value, a=document.getElementById('fAlertas').value;
  const disp=document.getElementById('fDisp').value;
  const colores=document.getElementById('fColores').value;
  const sinDetalle=document.getElementById('fSinDetalle').value;
  const inc=document.getElementById('fInconsistencia').value;
  const otros=document.getElementById('fOtrosAlmacenes').value;
  let rows=DATA.products.filter(r=>{
    if(activeKpi==='con_disp' && Number((r.ves||{}).disponible||0)<=0) return false;
    if(activeKpi==='sin_disp' && Number((r.ves||{}).disponible||0)>0) return false;
    if(activeKpi==='con_alertas' && !(r.alertas&&r.alertas.length)) return false;
    if(t==='con_color' && !r.surtido.has_color) return false;
    if(t==='sin_color' && r.surtido.has_color) return false;
    if(g && r.grupo!==g) return false; if(tt && r.tipo!==tt) return false; if(f && r.familia!==f) return false;
    if(a==='con' && !r.alertas.length) return false; if(a==='sin' && r.alertas.length) return false;
    const dispVal=Number((r.ves||{}).disponible||0);
    if(disp==='con' && dispVal<=0) return false;
    if(disp==='sin' && dispVal>0) return false;
    const nc=Number((r.surtido||{}).n_colores||0);
    if(colores==='0' && nc!==0) return false;
    if(colores==='1' && nc!==1) return false;
    if(colores==='2plus' && nc<2) return false;
    const hasColors = !!(r.colors&&r.colors.length);
    if(sinDetalle==='sin' && hasColors) return false;
    if(inc==='con' && !r.alertas.length) return false;
    if(inc==='sin' && r.alertas.length) return false;
    const hasAlts=!!(r.alternativas&&r.alternativas.length);
    if(otros==='con' && !hasAlts) return false;
    if(otros==='sin' && hasAlts) return false;
    if(q){if(!r.sku.toLowerCase().includes(q)) return false;}
    return true;
  });
  function sortNum(r,k){
    const v=r.ves||{};
    if(k==='disponible') return Number(v.disponible||0);
    if(k==='stock') return Number(v.stock||0);
    if(k==='predespacho') return Number(v.predespacho||0);
    if(k==='surtido') return Number((r.surtido||{}).total_colores||0);
    return 0;
  }
  rows.sort((a,b)=>{
    if(sortK==='__tax'){
      const ka=[a.linea||'zzz',a.grupo||'zzz',a.tipo||'zzz',a.familia||'zzz',a.sku||''].join('|').toLowerCase();
      const kb=[b.linea||'zzz',b.grupo||'zzz',b.tipo||'zzz',b.familia||'zzz',b.sku||''].join('|').toLowerCase();
      if(ka<kb) return sortAsc?-1:1; if(ka>kb) return sortAsc?1:-1; return 0;
    }
    const isNum=sortK==='disponible'||sortK==='stock'||sortK==='predespacho'||sortK==='surtido';
    let va,vb;
    if(isNum){va=sortNum(a,sortK); vb=sortNum(b,sortK);} else {va=String(a[sortK]||'').toLowerCase(); vb=String(b[sortK]||'').toLowerCase();}
    if(va<vb) return sortAsc?-1:1; if(va>vb) return sortAsc?1:-1; return 0;
  });
  return rows;
}
function sevClass(sev){if(sev==='alta')return 'alta';if(sev==='info')return 'info';return 'media'}
function badgeText(r,al){if(al.tipo==='COLORES_MENOR_A_STOCK')return '≈ referencial / por validar';if(al.tipo==='COLORES_EXCEDEN_STOCK'){const tc=Number((r.surtido||{}).total_colores||0); const st=Number((r.ves||{}).stock||0); const n=tc-st; return `Colores exceden stock (+${n})`;}return al.mensaje;}
function applyKpi(k){
  if(activeKpi===k){activeKpi=null;}else{
    activeKpi=k;
    document.getElementById('q').value='';
    document.getElementById('fTipo').value='';
    document.getElementById('fGrupo').value='';
    document.getElementById('fTipoTax').value='';
    document.getElementById('fFamilia').value='';
    document.getElementById('fAlertas').value='';
    document.getElementById('fDisp').value='';
    document.getElementById('fColores').value='';
    document.getElementById('fSinDetalle').value='';
    document.getElementById('fInconsistencia').value='';
    document.getElementById('fOtrosAlmacenes').value='';
    refreshTaxFilters();
  }
  page=0; render();
}
function render(){
  const all=getFiltered();
  const rows=pagedRows();
  const cards=document.getElementById('cards');
  cards.innerHTML='';
  for(const r of rows){
    const isExp=expanded.has(r.sku);
    const ves=r.ves||{};
    const tc=Number((r.surtido||{}).n_colores||0);
    const cs=colorState(tc);
    const alts=(r.alternativas||[]).filter(a=>Number(a.predespacho||0)>0||Number(a.disponible||0)>0);
    const altMin=alts.length?`${alts[0].almacen} ${alts[0].predespacho}/${alts[0].disponible}`:'–';
    const altFull=alts.map(a=>`<div class="alt">${esc(a.almacen)}: pred ${esc(a.predespacho)} / disp ${esc(a.disponible)}</div>`).join('');
    const alertCount=(r.alertas||[]).length;
    let alertHtml='';
    const alertTitles=[];
    for(const al of r.alertas||[]){alertHtml+=`<span class="badge ${sevClass(al.severidad)}" title="${esc(al.mensaje)}">${esc(badgeText(r,al))}</span>`; alertTitles.push(esc(al.mensaje));}
    const dispVal=Number(ves.disponible||0);
    const hasColors = !!(r.colors&&r.colors.length);
    let colorsHtml='';
    if(hasColors){
      colorsHtml=`<div class="surtido"><div class="title"><span>Colores: ${cs}</span> <button class="ver ghost" aria-expanded="${isExp}" aria-controls="col-${esc(r.sku)}" onclick="toggle('${esc(r.sku)}')">${isExp?'Ocultar':'Ver'} colores <span class="chev">${isExp?'▼':'▶'}</span></button></div><div class="colors" id="col-${esc(r.sku)}"${isExp?' class="open"':''}>`+r.colors.map(c=>`<div class="color"><div style="flex:1">${esc(c.modelo||'S/M')} ${esc(c.color)}</div> <strong>${esc(c.cantidad||0)}</strong></div>`).join('')+`</div></div>`;
    }
    const taxHtml=`<div class="tax">${esc(r.linea||'')} / ${esc(r.grupo||'')} / ${esc(r.tipo||'')} / ${esc(r.familia||'')}</div>`;
    let badges='';
    badges+=`<span class="badge ${dispVal>0?'disp':'nodisp'}" title="Disponible VES">${dispVal>0?'Disponible':'Sin disponible'}</span>`;
    badges+=`<span class="badge cols" title="Cantidad de colores">${cs===0?'0 colores':(cs===1?'1 color':'2+ colores')}</span>`;
    if(!hasColors) badges+=`<span class="badge detail" title="Sin detalle de colores">Sin detalle</span>`;
    if(alertCount>0) badges+=`<span class="badge inc" title="Inconsistencias">${alertCount} inconsistencia${alertCount!==1?'s':''}</span>`;
    if(alts.length>0) badges+=`<span class="badge altwh" title="Existencias en otros almacenes">+${alts.length} otros almacenes</span>`;
    cards.insertAdjacentHTML('beforeend',`<li class="card"><div class="sku">${esc(r.sku)}</div>${taxHtml}<div class="main-row"><div><div class="big">${dispVal}</div><div class="tag">Disponible VES · techo de decisión</div></div><div class="sec" style="flex-wrap:wrap">${badges}</div></div>${colorsHtml}${altFull}<div class="alerts">${alertHtml}</div></li>`);
  }
  const skus=new Set(all.map(r=>r.sku));
  const conDisp=new Set(all.filter(r=>Number((r.ves||{}).disponible)>0).map(r=>r.sku)).size;
  const sinDisp=new Set(all.filter(r=>Number((r.ves||{}).disponible)<=0).map(r=>r.sku)).size;
  const conAlert=new Set(all.filter(r=>r.alertas&&r.alertas.length).map(r=>r.sku)).size;
  const kpis=[['skus','SKUs',skus.size],['con_disp','Con disponible',conDisp],['sin_disp','Sin disponible',sinDisp],['con_alertas','Con alertas',conAlert]];
  document.getElementById('kpis').innerHTML=kpis.map(([key,l,v])=>`<div class="kpi ${activeKpi===key?'active':''}" onclick="applyKpi('${key}')"><div class="v">${v}</div><div class="l">${l}</div></div>`).join('');
  const totalPages=Math.max(1,Math.ceil(all.length/pageSize));
  if(page>totalPages-1) page=totalPages-1;
  const from=all.length? page*pageSize+1 : 0;
  const to=Math.min(all.length,(page+1)*pageSize);
  document.getElementById('footer').textContent=`Mostrando ${from}-${to} de ${all.length} SKUs filtrados (${DATA.products.length} total)`;
  document.getElementById('pageInfo').textContent=`Página ${page+1} / ${totalPages}`;
}
function pagedRows(){ const rows=getFiltered(); const totalPages=Math.max(1,Math.ceil(rows.length/pageSize)); if(page>totalPages-1) page=totalPages-1; return rows.slice(page*pageSize, (page+1)*pageSize); }
function maxPage(){ return Math.max(0,Math.ceil(getFiltered().length/pageSize)-1); }
function toggle(sku){const el=document.getElementById('col-'+esc(sku));const btn=document.querySelector('button[aria-controls="col-'+esc(sku)+'"]');const isNow=!expanded.has(sku);if(isNow)expanded.add(sku);else expanded.delete(sku);el&&el.classList.toggle('open',isNow);if(btn){btn.innerHTML=(isNow?'Ocultar':'Ver')+' colores <span class="chev">'+(isNow?'▼':'▶')+'</span>';btn.setAttribute('aria-expanded',String(isNow));}}
function onTaxChange(nivel){ if(nivel==='grupo'){document.getElementById('fTipoTax').value=''; document.getElementById('fFamilia').value='';} if(nivel==='tipo'){document.getElementById('fFamilia').value='';} refreshTaxFilters(); page=0; render(); }
function setSort(k){ if(sortK===k) sortAsc=!sortAsc; else {sortK=k; sortAsc=true;} page=0; render(); }
function toggleAllFiltered(open){ const rows=getFiltered();rows.forEach(r=>{if(!r.colors||!r.colors.length)return;const el=document.getElementById('col-'+esc(r.sku));const btn=document.querySelector('button[aria-controls="col-'+esc(r.sku)+'"]');if(open){expanded.add(r.sku);el&&el.classList.add('open');if(btn){btn.innerHTML='Ocultar colores <span class="chev">▼</span>';btn.setAttribute('aria-expanded','true');}}else{expanded.delete(r.sku);el&&el.classList.remove('open');if(btn){btn.innerHTML='Ver colores <span class="chev">▶</span>';btn.setAttribute('aria-expanded','false');}}});}
function exportXlsx(){ const a=document.createElement('a'); a.href='data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,'+XLSX_B64; a.download='__FILENAME__'; document.body.appendChild(a); a.click(); a.remove(); }
function toggleFilters(){ const p=document.getElementById('filtersPanel'); const b=document.getElementById('filtersBackdrop'); const isOpen=!p.classList.contains('show'); if(isOpen){p.classList.add('show');b.classList.add('show');}else{p.classList.remove('show');b.classList.remove('show');} }
function closeFilters(){ document.getElementById('filtersPanel').classList.remove('show'); document.getElementById('filtersBackdrop').classList.remove('show'); }
function limpiarFiltros(){ document.getElementById('q').value=''; document.getElementById('fTipo').value=''; document.getElementById('fGrupo').value=''; document.getElementById('fTipoTax').value=''; document.getElementById('fFamilia').value=''; document.getElementById('fAlertas').value=''; document.getElementById('fDisp').value=''; document.getElementById('fColores').value=''; document.getElementById('fSinDetalle').value=''; document.getElementById('fInconsistencia').value=''; document.getElementById('fOtrosAlmacenes').value=''; activeKpi=null; page=0; render(); closeFilters(); }
function scrollToTop(){ window.scrollTo({top:0,behavior:'smooth'}); }
window.addEventListener('scroll',function(){ const btn=document.getElementById('btnScrollTop'); if(window.scrollY>600){btn.classList.add('show')}else{btn.classList.remove('show')} });
render();
</script>
</body></html>"""
    html = html.replace("__TITLE__", esc_html(title)).replace("__DATA__", data_json).replace("__XLSX__", xlsx_b64).replace("__FILENAME__", esc_html(os.path.basename(path).replace('.html','.xlsx')))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


def esc_html(s: str) -> str:
    return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")
