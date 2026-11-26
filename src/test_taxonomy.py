import unittest
from src.core.taxonomy import parse_fila_categoria, es_fila_total, resolver_fallback, construir_indice_nombres
from src.core.models import Categoria, Taxonomia
from src.core.parsers import (
    parse_source1_rows,
    agregar_almacenes,
    parse_source2_con_taxonomia,
    _parse_cant,
)
from src.core.consolidator import consolidar
from src.core.report import generar_reporte_xlsx
import tempfile, os
from openpyxl import load_workbook


class TestTaxonomy(unittest.TestCase):
    def test_parse_fila_categoria_nivel(self):
        cats = parse_fila_categoria(['', 'GRUPO: 01 - NACIONAL', ''])
        self.assertEqual(cats['grupo'].id, '01')
        self.assertEqual(cats['grupo'].nombre, 'NACIONAL')

    def test_parse_fila_categoria_todos_ignorado(self):
        cats = parse_fila_categoria(['', 'GRUPO: TODOS', ''])
        self.assertNotIn('grupo', cats)
        cats2 = parse_fila_categoria(['', 'GRUPO: 01 - TODOS', ''])
        self.assertNotIn('grupo', cats2)

    def test_es_fila_total(self):
        self.assertTrue(es_fila_total(['TOTAL FAMILIA 01 - FUTBOL', '', '']))
        self.assertTrue(es_fila_total(['', 'TOTAL GRUPO 01', '']))
        self.assertFalse(es_fila_total(['011603', 'PELOTA', '']))


class TestParserS1Tax(unittest.TestCase):
    def test_parse_source1_rows_sticky_tax(self):
        filas = [['']*19 for _ in range(10)]
        filas.append(['', 'LINEA: 0101 - PELOTAS', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', 'GRUPO: 01 - NACIONAL', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', 'TIPO: 01 - DEPORTIVA', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', 'FAMILIA: 01 - FUTBOL', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', '011603', 'N DEPORTIVA FUTBOL PENTA BLANCO #5', '', '', '', '', '', '', 'VES', '', '', 'UND', '10', '', '', '2', '', '8'])
        filas.append(['', 'TOTAL FAMILIA 01 - FUTBOL', '', '', '', '', '', '', '', '', '', '', '', '10', '', '', '2', '', '8'])
        data = parse_source1_rows(filas, 10)
        sku = data['VES']['011603']
        self.assertEqual(sku['stock'], 10)
        self.assertEqual(sku['predespacho'], 2)
        self.assertEqual(sku['taxonomia'].grupo.id, '01')
        self.assertEqual(sku['taxonomia'].familia.nombre, 'FUTBOL')

    def test_agregar_almacenes_propagates_tax(self):
        filas = [['']*19 for _ in range(10)]
        filas.append(['', 'LINEA: 0101 - PELOTAS', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', 'GRUPO: 01 - NACIONAL', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', 'TIPO: 01 - DEPORTIVA', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', 'FAMILIA: 01 - FUTBOL', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        filas.append(['', '011603', 'PELOTA', '', '', '', '', '', '', 'VES', '', '', 'UND', '5', '', '', '1', '', '4'])
        data = parse_source1_rows(filas, 10)
        agg = agregar_almacenes(data, ['VES'])
        self.assertIsNotNone(agg['011603'].get('taxonomia'))


class TestConsolidatorTax(unittest.TestCase):
    def test_fallback_s2_unico(self):
        s1 = {
            'A': {'stock': 1, 'predespacho': 0, 'descripcion': 'A', 'taxonomia': Taxonomia(grupo=Categoria('01','NACIONAL'), tipo=Categoria('01','DEPORTIVA'), familia=Categoria('01','FUTBOL'))}
        }
        s2 = {'B': [('ROJO', 'M1', 1)]}
        s2_tax = {'B': {'grupo': 'NACIONAL', 'tipo': 'DEPORTIVA', 'familia': 'FUTBOL'}}
        res = consolidar(s1, s2, s2_tax)
        b = [p for p in res if p.sku == 'B'][0]
        self.assertEqual(b.taxonomia_fuente, 's2_fallback')
        self.assertEqual(b.taxonomia.grupo.id, '01')

    def test_fallback_ambiguo_none(self):
        s1 = {
            'A': {'stock': 1, 'predespacho': 0, 'descripcion': 'A', 'taxonomia': Taxonomia(grupo=Categoria('01','NACIONAL'), familia=Categoria('01','FUTBOL'))},
            'C': {'stock': 1, 'predespacho': 0, 'descripcion': 'C', 'taxonomia': Taxonomia(grupo=Categoria('02','IMPORTADA'), familia=Categoria('01','FUTBOL'))},
        }
        s2 = {'B': [('ROJO', 'M1', 1)]}
        s2_tax = {'B': {'familia': 'FUTBOL'}}
        res = consolidar(s1, s2, s2_tax)
        b = [p for p in res if p.sku == 'B'][0]
        self.assertIsNone(b.taxonomia)
        self.assertEqual(b.taxonomia_fuente, '')

    def test_fallback_s2_raw_id_nombre(self):
        s1 = {
            'A': {'stock': 1, 'predespacho': 0, 'descripcion': 'A', 'taxonomia': Taxonomia(grupo=Categoria('01','NACIONAL'), tipo=Categoria('01','DEPORTIVA'), familia=Categoria('01','FUTBOL'))}
        }
        s2 = {'B': [('ROJO', 'M1', 1)]}
        s2_tax = {'B': {'grupo': '01 - NACIONAL', 'tipo': '01 - DEPORTIVA', 'familia': '01 - FUTBOL'}}
        res = consolidar(s1, s2, s2_tax)
        b = [p for p in res if p.sku == 'B'][0]
        self.assertEqual(b.taxonomia_fuente, 's2_fallback')
        self.assertEqual(b.taxonomia.grupo.id, '01')

    def test_fallback_multiples_skus_misma_jerarquia(self):
        s1 = {
            'A': {'stock': 1, 'predespacho': 0, 'descripcion': 'A', 'taxonomia': Taxonomia(grupo=Categoria('01','NACIONAL'), familia=Categoria('01','FUTBOL'))},
            'C': {'stock': 1, 'predespacho': 0, 'descripcion': 'C', 'taxonomia': Taxonomia(grupo=Categoria('01','NACIONAL'), familia=Categoria('01','FUTBOL'))},
        }
        s2 = {'B': [('ROJO', 'M1', 1)]}
        s2_tax = {'B': {'grupo': '01 - NACIONAL', 'familia': '01 - FUTBOL'}}
        res = consolidar(s1, s2, s2_tax)
        b = [p for p in res if p.sku == 'B'][0]
        self.assertEqual(b.taxonomia_fuente, 's2_fallback')
        self.assertEqual(b.taxonomia.grupo.id, '01')


class TestReportTax(unittest.TestCase):
    def test_report_headers_and_tax_cells(self):
        p = consolidar(
            {'011603': {'stock': 10, 'predespacho': 1, 'descripcion': 'X', 'taxonomia': Taxonomia(linea=Categoria('0101','PELOTAS'), grupo=Categoria('01','NACIONAL'), tipo=Categoria('01','DEPORTIVA'), familia=Categoria('01','FUTBOL'))}},
            {'011603': [('ROJO', 'M1', 2)]}
        )
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, 'r.xlsx')
            generar_reporte_xlsx(p, path, {'VES': {'011603': {'stock':10,'predespacho':1}}})
            wb = load_workbook(path)
            ws = wb['Con Color']
            headers = [ws.cell(row=2, column=c).value for c in range(1, 15)]
            self.assertIn('Linea', headers)
            self.assertIn('Grupo', headers)
            self.assertEqual(ws.cell(row=3, column=4).value, '0101 - PELOTAS')
            self.assertEqual(ws.cell(row=3, column=5).value, '01 - NACIONAL')


class TestDownloaderAndS2Tax(unittest.TestCase):
    def test_get_source1_url_fallback(self):
        from src.core import downloader
        old = os.environ.get('G360_S1_URL')
        try:
            os.environ['G360_S1_URL'] = ''
            self.assertTrue(downloader._get_source1_url().startswith('http'))
        finally:
            if old is None:
                os.environ.pop('G360_S1_URL', None)
            else:
                os.environ['G360_S1_URL'] = old

    def test_parse_source2_con_taxonomia_basic(self):
        html = """<table>
        <tr><th>Grupo</th><th>Tipo</th><th>Familia</th><th>Código</th><th>Descripción</th><th>Modelo</th><th>Color</th><th>Cantidad</th></tr>
        <tr><td>01 - NACIONAL</td><td>01 - DEPORTIVA</td><td>01 - FUTBOL</td><td>011603</td><td>PELOTA</td><td>M1</td><td>ROJO</td><td>2</td></tr>
        </table>"""
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, 's2.xls')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(html)
            data, tax = parse_source2_con_taxonomia(path)
            self.assertIn('011603', data)
            self.assertEqual(tax['011603']['grupo'], '01 - NACIONAL')


class TestParseCantStripTrailingZeros(unittest.TestCase):
    def test_strip_dot_zeros_true(self):
        self.assertEqual(_parse_cant("4533.000", strip_trailing_decimal_zeros=True), 4533)

    def test_strip_comma_zeros_true(self):
        self.assertEqual(_parse_cant("4533,000", strip_trailing_decimal_zeros=True), 4533)

    def test_strip_thousands_and_decimal_zeros_true(self):
        self.assertEqual(_parse_cant("4.533.000", strip_trailing_decimal_zeros=True), 4533)

    def test_strip_no_flag_identity(self):
        self.assertEqual(_parse_cant("4.533"), 4533)

    def test_strip_no_flag_preserves_decimal_zeros(self):
        self.assertEqual(_parse_cant("4533.000"), 4533000)

    def test_parse_source2_con_taxonomia_strips_zeros(self):
        html = """<table>
        <tr><th>Grupo</th><th>Tipo</th><th>Familia</th><th>Código</th><th>Descripción</th><th>Modelo</th><th>Color</th><th>Cantidad</th></tr>
        <tr><td>01 - NACIONAL</td><td>01 - DEPORTIVA</td><td>01 - FUTBOL</td><td>011603</td><td>PELOTA</td><td>M1</td><td>ROJO</td><td>4533.000</td></tr>
        </table>"""
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, 's2.xls')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(html)
            data, _ = parse_source2_con_taxonomia(path)
            self.assertEqual(data['011603'][0][2], 4533)


if __name__ == '__main__':
    unittest.main()
