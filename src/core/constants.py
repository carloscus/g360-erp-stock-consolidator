"""Constantes centralizadas del proyecto G360 Stock Consolidator."""
from __future__ import annotations


# Almacenes
WAREHOUSE_PRINCIPAL = "VES"
WAREHOUSE_ALTERNATIVAS = ("121", "129", "40")  # Almacenes informativos, no suman al techo VES

# URLs
SOURCE1_DEFAULT_URL = (
    'http://appweb.cipsa.com.pe:8054/AlmacenStock/DownLoadFiles'
    '?value={"linea":"0101","porLinea":"tbLinea","grupo":"","porGrupo":"tbGrupo","tipo":"","porTipo":"tbTipo","familia":"","porFamilia":"tbFamilia","parametroX1":"1","parametroX1":"0"}'
)
SOURCE1_URL_SIMPLE = (
    'http://appweb.cipsa.com.pe:8054/AlmacenStock/DownLoadFiles'
    '?value={"linea":"0101","parametroX2":"","parametroX1":"0"}'
)
SOURCE2_DEFAULT_URL = "http://appweb.cipsa.com.pe:9091/"

# UI
PAGE_SIZE = 50
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 780
WINDOW_MIN_WIDTH = 720
WINDOW_MIN_HEIGHT = 600

# Colores de botones header
BTN_S1_COLOR = "#1B3A5C"
BTN_S1_HOVER = "#244b75"
BTN_S2_COLOR = "#2C3E50"
BTN_S2_HOVER = "#34495e"

# Logging / temp
TEMP_DIR_PREFIX = "g360_s2_"

# Colores
COLOR_SIN_COLOR = "SIN COLOR"
COLOR_SIN_COLOR_ABBR = "S/C"
MODELO_SIN_MODELO = "S/M"

# ── Selectores del ERP CIPSA (Source 2 / Playwright) ──────────────────
# IDs/selectores del formulario de login y navegación del ERP.
# Se mantienen como constantes para facilitar el mantenimiento sin alterar
# el flujo ni los valores por defecto de la automatización.
S2_LOGIN_USER_SELECTOR = "#Codigo"
S2_LOGIN_PASS_SELECTOR = "#contrasena"
S2_EMPRESA_SELECTOR = "#TbEmpresa"
S2_EMPRESA_FALLBACK_ROW = "#TbEmpresa > tbody > tr:nth-child(3) > td"
S2_EMPRESA_FALLBACK_ROW_2 = "#TbEmpresa > tbody > tr:nth-of-type(2) > td"
S2_ALMACEN_BTN = "#divAlmanecesMultiple > button"
S2_ALMACEN_LIST_ITEMS = "#divAlmanecesMultiple li"
S2_LINEA_SELECT_IDS = ["cboLinea", "cbo_Linea", "cbLinea", "linea", "Linea"]
S2_LINEA_CHOSEN = "#cboLinea_chosen"
S2_LINEA_CHOSEN_INPUT = "#cboLinea_chosen > div > div > input"
S2_LINEA_CHOSEN_RESULTS = "#cboLinea_chosen .active-result"
S2_LINEA_CHOSEN_ALL_LI = "#cboLinea_chosen li"
S2_LINEA_CHOSEN_EM = "#cboLinea_chosen em"
S2_CHK_SELECTOR = "#chk"
S2_BTN_ARBOL = "#btnArbol"
S2_TREE_SELECTOR = "#tree"
S2_MODAL_OK_BTN = "#mdlListaGrupo button.btn.btn-sm.btn-primary"
S2_RADIO_EXPORTAR = "#idTabsTablas > div.widget-box > div.widget-body > div > div > div:nth-child(4) > div > label:nth-child(3) > span"
S2_BTN_BUSCAR = "#btnBuscar"
S2_TBODY_ROWS = "table tbody tr"
S2_EXPORT_BTN = "#hrefExportar"
S2_EXPORT_ICON = "#hrefExportar > i"
S2_LOGOUT_TRIGGER = "div.navbar-buttons span"
S2_LOGOUT_LINK = "#navbar li > ul a"
S2_MODAL_CLEAN_SELECTORS = ".bootbox, .modal, .modal-backdrop"

# Export
REPORT_FILENAME_PREFIX = "reporte_stock_colores_"
REPORT_FILENAME_FORMAT = "%d%m%Y"