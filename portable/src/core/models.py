from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum


class AlertaSeveridad(str, Enum):
    ALTA = "alta"
    MEDIA = "media"
    BAJA = "baja"
    INFO = "info"


class AlertaTipo(str, Enum):
    PREDESPACHO_EXCEDE_STOCK = "predespacho_excede_stock"
    COLORES_EXCEDEN_STOCK = "colores_exceden_stock"
    COLORES_MENOR_A_STOCK = "colores_menor_a_stock"
    SIN_STOCK = "sin_stock"
    DISPONIBLE_CERO = "disponible_cero"
    REFERENCIA_STOCK_FALTANTE = "referencia_stock_faltante"
    DETALLE_COLOR_FALTANTE = "detalle_color_faltante"
    STOCK_EN_OTRO_ALMACEN = "stock_en_otro_almacen"
    PREDESPACHO_SIN_DISPONIBLE = "predespacho_sin_disponible"


class Categoria:
    """Un nivel de la jerarquía de taxonomía."""
    def __init__(self, id: str = "", nombre: str = ""):
        self.id = str(id).strip()
        self.nombre = str(nombre).strip()

    @property
    def etiqueta(self) -> str:
        if self.id and self.nombre:
            return f"{self.id} - {self.nombre}"
        return self.nombre or self.id or ""

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Categoria):
            return NotImplemented
        return self.id == other.id and self.nombre == other.nombre

    def __hash__(self) -> int:
        return hash((self.id, self.nombre))

    def __repr__(self) -> str:
        return f"Categoria(id={self.id!r}, nombre={self.nombre!r})"


class Taxonomia:
    """Jerarquía completa de un producto: línea > grupo > tipo > familia."""
    def __init__(
        self,
        linea: Categoria | None = None,
        grupo: Categoria | None = None,
        tipo: Categoria | None = None,
        familia: Categoria | None = None,
    ):
        self.linea = linea
        self.grupo = grupo
        self.tipo = tipo
        self.familia = familia

    def get_nivel(self, nivel: str) -> Categoria | None:
        return getattr(self, nivel, None)

    def etiqueta(self, nivel: str) -> str:
        c = self.get_nivel(nivel)
        return c.etiqueta if c else ""

    def _key(self) -> tuple:
        def ck(c: Categoria | None):
            return (c.id, c.nombre) if c else None
        return (ck(self.linea), ck(self.grupo), ck(self.tipo), ck(self.familia))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Taxonomia):
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    def __repr__(self) -> str:
        return f"Taxonomia(linea={self.linea!r}, grupo={self.grupo!r}, tipo={self.tipo!r}, familia={self.familia!r})"



@dataclass
class Diseno:
    nombre: str
    cantidad: int


@dataclass
class ColorStock:
    nombre: str
    total: int
    disenos: list[Diseno] = field(default_factory=list)


@dataclass
class Alerta:
    tipo: AlertaTipo
    mensaje: str
    severidad: AlertaSeveridad


@dataclass
class ProductoConsolidado:
    sku: str
    descripcion: str
    stock_referencial: int
    predespacho_total: int
    disponible: int
    modelo: str = ""
    colores: list[ColorStock] = field(default_factory=list)
    alertas: list[Alerta] = field(default_factory=list)
    taxonomia: Taxonomia | None = None
    taxonomia_fuente: str = ""
