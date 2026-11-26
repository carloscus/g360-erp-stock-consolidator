from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import unittest
from openpyxl import load_workbook

from src.core.models import (
    ProductoConsolidado, ColorStock, Diseno, Alerta,
    AlertaTipo, AlertaSeveridad, Taxonomia, Categoria,
)
from src.core.report import (
    generar_reporte_html, generar_reporte_xlsx,
    _warehouses_index, _metrics_ves, _alternativas, _surtido,
    _alertas_payload, _build_products, _color_hexes,
)
from src.core.constants import WAREHOUSE_PRINCIPAL, WAREHOUSE_ALTERNATIVAS


def _producto(sku, descripcion, stock=10, pred=3, disp=None, colores=None, alertas=None, tax=None):
    if colores is None:
        colores = []
    if alertas is None:
        alertas = []
    if disp is None:
        disp = max(0, stock - pred)
    return ProductoConsolidado(
        sku=sku, descripcion=descripcion,
        stock_referencial=stock, predespacho_total=pred, disponible=disp,
        colores=colores, alertas=alertas, taxonomia=tax,
    )


def _color(nombre, total, disenos=None):
    return ColorStock(nombre=nombre, total=total, disenos=disenos or [])


def _alerta(tipo, mensaje, severidad=AlertaSeveridad.ALTA):
    return Alerta(tipo=AlertaTipo(tipo), mensaje=mensaje, severidad=AlertaSeveridad(severidad))


def _tax(grupo="G", tipo="T", familia="F", linea="L"):
    return Taxonomia(
        linea=Categoria("l1", linea),
        grupo=Categoria("g1", grupo),
        tipo=Categoria("t1", tipo),
        familia=Categoria("f1", familia),
    )


def _extract_data(html):
    start = html.index("/*G360_DATA_START*/")
    end = html.index("/*G360_DATA_END*/")
    chunk = html[start:end]
    ini = chunk.index("const DATA = ") + len("const DATA = ")
    fin = chunk.rindex(";")
    return json.loads(chunk[ini:fin])


class TestReportHtmlHelpers(unittest.TestCase):
    def test_ves_metrics_from_source1(self):
        p = _producto("A", "Art A", stock=10, pred=3)
        s1 = {WAREHOUSE_PRINCIPAL: {"A": {"stock": 10, "predespacho": 3}}}
        m = _metrics_ves(p, s1)
        self.assertEqual(m, {"stock": 10, "predespacho": 3, "disponible": 7, "origen": "s1_raw"})

    def test_pred_gt_stock_available_zero(self):
        p = _producto("B", "Art B", stock=2, pred=5)
        s1 = {WAREHOUSE_PRINCIPAL: {"B": {"stock": 2, "predespacho": 5}}}
        m = _metrics_ves(p, s1)
        self.assertEqual(m["disponible"], 0)

    def test_fallback_to_consolidado(self):
        p = _producto("C", "Art C", stock=4, pred=1, disp=3)
        m = _metrics_ves(p, None)
        self.assertEqual(m, {"stock": 4, "predespacho": 1, "disponible": 3, "origen": "consolidado"})

    def test_alternativas_whitelist_only(self):
        p = _producto("D", "Art D")
        s1 = {
            WAREHOUSE_PRINCIPAL: {"D": {"stock": 5, "predespacho": 1}},
            "121": {"D": {"stock": 3, "predespacho": 0}},
            "129": {"D": {"stock": 0, "predespacho": 2}},
            "40": {"D": {"stock": 0, "predespacho": 0}},
            "200": {"D": {"stock": 99, "predespacho": 1}},
        }
        alts = _alternativas("D", s1)
        codigos = [a["almacen"] for a in alts]
        self.assertEqual(codigos, ["121", "129"])
        self.assertEqual(alts[0], {"almacen": "121", "stock": 3, "predespacho": 0, "disponible": 3})
        self.assertEqual(alts[1], {"almacen": "129", "stock": 0, "predespacho": 2, "disponible": 0})

    def test_no_other_warehouse_keys_in_payload(self):
        p = _producto("E", "Art E")
        s1 = {WAREHOUSE_PRINCIPAL: {"E": {"stock": 1, "predespacho": 0}}, "200": {"E": {"stock": 5, "predespacho": 0}}}
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, s1)
            with open(path, encoding="utf-8") as f:
                html = f.read()
            data = _extract_data(html)
        prod = data["products"][0]
        claves = {k for k in prod if k not in (
            "sku", "descripcion", "linea", "grupo", "tipo", "familia",
            "ves", "surtido", "alertas", "colors", "max_cant", "alternativas",
        )}
        self.assertEqual(claves, set())
        self.assertEqual(prod["alternativas"], [])
        self.assertEqual(data["alt_warehouses"], list(WAREHOUSE_ALTERNATIVAS))

    def test_alternativa_cero_cero_omitida_pred_positiva_incluida(self):
        p = _producto("F", "Art F")
        s1 = {WAREHOUSE_PRINCIPAL: {"F": {"stock": 1, "predespacho": 0}}, "121": {"F": {"stock": 0, "predespacho": 0}}}
        self.assertEqual(_alternativas("F", s1), [])
        p2 = _producto("G", "Art G")
        s2 = {"121": {"G": {"stock": 0, "predespacho": 4}}}
        alts = _alternativas("G", s2)
        self.assertEqual(len(alts), 1)
        self.assertEqual(alts[0]["disponible"], 0)

    def test_dos_colores_treinta_unidades(self):
        disenos = [Diseno(nombre="M1", cantidad=12), Diseno(nombre="M2", cantidad=18)]
        p = _producto("H", "Art H", colores=[_color("Rojo", 30, disenos)])
        s = _surtido(p)
        self.assertEqual(s["n_colores"], 1)
        self.assertEqual(s["total_colores"], 30)

    def test_alternativas_no_sum_and_busqueda(self):
        p = _producto("I", "Art I", stock=10, pred=2)
        s1 = {
            WAREHOUSE_PRINCIPAL: {"I": {"stock": 10, "predespacho": 2}},
            "129": {"I": {"stock": 5, "predespacho": 0}},
        }
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, s1)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        data = _extract_data(html)
        prod = data["products"][0]
        self.assertEqual(prod["alternativas"][0]["almacen"], "129")
        self.assertEqual(prod["ves"]["disponible"], 8)
        campos_busqueda = [prod["sku"], prod["descripcion"], prod["linea"], prod["grupo"], prod["tipo"], prod["familia"]]
        campos_busqueda += [c["modelo"] + " " + c["color"] for c in prod["colors"]]
        self.assertFalse(any("129" in str(c).lower() for c in campos_busqueda))

    def test_alertas_inconsistencias(self):
        # Las alertas derivadas de colores (exceden/menor a stock) ya no se
        # agregan al payload; solo se conserva PREDESPACHO_EXCEDE_STOCK.
        p1 = _producto("J1", "Art J1", stock=100, pred=10)
        p1.colores = [_color("Rojo", 30)]
        payload = _build_products([p1], None)[0]
        tipos = [a["tipo"] for a in payload["alertas"]]
        self.assertNotIn("COLORES_MENOR_A_STOCK", tipos)
        self.assertNotIn("COLORES_EXCEDEN_STOCK", tipos)

        p2 = _producto("J2", "Art J2", stock=10, pred=0)
        p2.colores = [_color("Rojo", 25)]
        payload2 = _build_products([p2], None)[0]
        tipos2 = [a["tipo"] for a in payload2["alertas"]]
        self.assertNotIn("COLORES_EXCEDEN_STOCK", tipos2)

        # PREDESPACHO_EXCEDE_STOCK se conserva cuando aplica.
        p3 = _producto("J3", "Art J3", stock=5, pred=9)
        payload3 = _build_products([p3], None)[0]
        altos = [a for a in payload3["alertas"] if a["tipo"] == "PREDESPACHO_EXCEDE_STOCK"]
        self.assertEqual(len(altos), 1)

    def test_pred_gt_stock_derivada_una_vez(self):
        p = _producto("K", "Art K", stock=5, pred=9)
        payload = _build_products([p], None)[0]
        altos = [a for a in payload["alertas"] if a["tipo"] == "PREDESPACHO_EXCEDE_STOCK"]
        self.assertEqual(len(altos), 1)

    def test_html_mobile_features(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([_producto("M", "Art M")], path, None)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        self.assertIn('width=device-width, initial-scale=1', html)
        self.assertNotIn('min-width:1200px', html)
        self.assertIn('@media (min-width: 720px)', html)
        self.assertIn('overflow-wrap:anywhere', html)
        self.assertNotIn('<table', html.lower())
        self.assertIn('getFiltered', html)
        self.assertIn('fGrupo', html)
        self.assertIn('fTipoTax', html)
        self.assertIn('fFamilia', html)
        self.assertIn('Expandir todo', html)
        self.assertIn('Contraer todo', html)
        self.assertIn('Exportar XLSX', html)
        self.assertIn('value="25"', html)
        self.assertIn('value="50"', html)
        self.assertIn('value="100"', html)
        self.assertIn('/*G360_DATA_START*/', html)
        self.assertIn('/*G360_DATA_END*/', html)

    def test_xlsx_embebido_igual_logico(self):
        p = _producto("N", "Art N", stock=10, pred=2, tax=_tax())
        p.colores = [_color("Rojo", 4, [Diseno("M1", 2), Diseno("M2", 2)])]
        p.alertas = [_alerta("sin_stock", "Sin stock", AlertaSeveridad.ALTA)]
        s1 = {WAREHOUSE_PRINCIPAL: {"N": {"stock": 10, "predespacho": 2}}}
        with tempfile.TemporaryDirectory() as td:
            html_path = os.path.join(td, "r.html")
            xlsx_path = os.path.join(td, "ref.xlsx")
            generar_reporte_html([p], html_path, s1)
            generar_reporte_xlsx([p], xlsx_path, s1)
            with open(html_path, encoding="utf-8") as f:
                html = f.read()
            ini = html.index("XLSX_B64 = \"") + len("XLSX_B64 = \"")
            fin = html.index("\";", ini)
            xlsx_b64 = html[ini:fin]
            wb_html = load_workbook(io.BytesIO(base64.b64decode(xlsx_b64)))
            wb_ref = load_workbook(xlsx_path)
        self.assertEqual(wb_html.sheetnames, wb_ref.sheetnames)
        for sh in wb_html.sheetnames:
            ws_h, ws_r = wb_html[sh], wb_ref[sh]
            self.assertEqual(list(ws_h.iter_rows(values_only=True)), list(ws_r.iter_rows(values_only=True)))

    def test_escapado_descripcion(self):
        p = _producto("Z", "</script><b>")
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, None)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        data = _extract_data(html)
        self.assertEqual(data["products"][0]["descripcion"], "</script><b>")
        self.assertNotIn("</script><b>", html)

    def test_orden_numerico_usa_ves_y_surtido(self):
        p = _producto("O", "Art O", stock=10, pred=2, colores=[_color("Rojo", 5)])
        s1 = {WAREHOUSE_PRINCIPAL: {"O": {"stock": 10, "predespacho": 2}}}
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, s1)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        # El orden numérico debe leerse de r.ves.* y r.surtido.total_colores, no de claves top-level inexistentes.
        self.assertIn("function sortNum", html)
        self.assertIn("v.disponible", html)
        self.assertIn("v.stock", html)
        self.assertIn("v.predespacho", html)
        self.assertIn("(r.surtido||{}).total_colores", html)
        self.assertNotIn("Number(a[sortK]||0)", html)

    def test_toggle_all_sobre_todos_filtrados(self):
        p = _producto("P", "Art P", colores=[_color("Rojo", 5)])
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, None)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        self.assertIn("function toggleAllFiltered(open){ const rows=getFiltered()", html)
        # toggleAllFiltered debe operar sobre getFiltered() completo, no sobre
        # pagedRows() (solo página visible).
        ini = html.index("function toggleAllFiltered(open)")
        fin = html.index("function exportXlsx", ini)
        cuerpo = html[ini:fin]
        self.assertIn("const rows=getFiltered()", cuerpo)
        self.assertNotIn("const rows=pagedRows()", cuerpo)

    def test_sin_alertas_de_colores_en_payload(self):
        # COLORES_EXCEDEN_STOCK y COLORES_MENOR_A_STOCK ya no se generan como
        # alertas de presentación en el payload.
        p = _producto("Q", "Art Q", stock=10, pred=0, colores=[_color("Rojo", 25)])
        payload = _build_products([p], None)[0]
        tipos = [a["tipo"] for a in payload["alertas"]]
        self.assertNotIn("COLORES_EXCEDEN_STOCK", tipos)
        self.assertNotIn("COLORES_MENOR_A_STOCK", tipos)

    def test_escape_caracteres_reales_u2028_u2029(self):
        p = _producto("R", "Art \u2028Roto\u2029")
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, None)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        data = _extract_data(html)
        self.assertEqual(data["products"][0]["descripcion"], "Art \u2028Roto\u2029")
        # El carácter real U+2028/U+2029 no debe aparecer suelto en el bloque de datos embebido
        # (rompería el literal de string JS); debe ir como secuencia de escape \u2028 /\u2029.
        bloque = html[html.index("/*G360_DATA_START*/"):html.index("/*G360_DATA_END*/")]
        self.assertNotIn("\u2028", bloque.replace("\\u2028", ""))
        self.assertNotIn("\u2029", bloque.replace("\\u2029", ""))

    def test_sin_barra_progreso_ni_reparto_proporcional(self):
        # Se eliminó la calculadora de surtido por N unidades (max_cant / bar /
        # bar-fill). Se conserva el detalle individual de colores sin inventar
        # cantidades.
        p = _producto("DOTS", "Art Dots", colores=[_color("Rojo", 5, [Diseno("M1", 5)])])
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "r.html")
            generar_reporte_html([p], path, None)
            with open(path, encoding="utf-8") as f:
                html = f.read()
        self.assertNotIn("bar-fill", html)
        self.assertNotIn("dotsHtml", html)
        self.assertNotIn("maxc", html)
        # El detalle individual de colores viaja en los datos embebidos (no se
        # inventan cantidades por pedido).
        data = _extract_data(html)
        self.assertEqual(data["products"][0]["colors"], [{"modelo": "M1", "color": "Rojo", "cantidad": 5, "dots": ["#ef4444"]}])

    def test_color_hexes_pantone_exacto(self):
        # Pantone exacto en la tabla → su hex exacto, 1 solo dot.
        hexes = _color_hexes("PANTONE 1795C")
        self.assertEqual(hexes, ["#d9272e"])

    def test_color_hexes_pantone_desconocido_con_base(self):
        # Pantone desconocido + palabra base → gana el color base, 1 dot.
        hexes = _color_hexes("ROJO 9999C")
        self.assertEqual(hexes, ["#ef4444"])

    def test_color_hexes_solo_pantone_desconocido(self):
        # Solo Pantone desconocido → neutro, no inventa un tono áureo.
        hexes = _color_hexes("PANTONE 806C")
        self.assertEqual(hexes, ["#ff0090"])

    def test_color_hexes_pantone_gana_sobre_base(self):
        # "ROJO 1795C" resuelve por Pantone exacto (#d9272e), no por base rojo.
        hexes = _color_hexes("ROJO 1795C")
        self.assertEqual(hexes, ["#d9272e"])
        self.assertNotEqual(hexes, ["#ef4444"])

    def test_color_hexes_combinacion_guion(self):
        # "-" separa segmentos; cada uno resuelve 1 dot, max 3.
        hexes = _color_hexes("BLA-AZL-FUC")
        self.assertEqual(hexes, ["#f8fafc", "#3b82f6", "#d946ef"])

    def test_color_hexes_max_dots_tres(self):
        # Nunca más de 3 dots aunque haya más segmentos.
        hexes = _color_hexes("BLA-AZL-FUC-ROJO-VERDE")
        self.assertEqual(len(hexes), 3)

    def test_color_hexes_vacio(self):
        # Sin nombre → neutro.
        self.assertEqual(_color_hexes(""), ["#94a3b8"])

    def test_color_hexes_surtido(self):
        # "surtido" → neutro.
        self.assertEqual(_color_hexes("surtido"), ["#94a3b8"])


if __name__ == "__main__":
    unittest.main()
