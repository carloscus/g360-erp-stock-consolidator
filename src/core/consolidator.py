from __future__ import annotations

from src.core.models import (
    ProductoConsolidado, ColorStock, Diseno, Alerta, AlertaTipo, AlertaSeveridad, Taxonomia
)
from src.core.constants import COLOR_SIN_COLOR
from src.core.taxonomy import construir_indice_nombres, resolver_fallback


def consolidar(
    source1: dict[str, dict],
    source2: dict[str, list[tuple[str, str, int]]],
    source2_tax: dict[str, dict[str, str]] | None = None,
) -> list[ProductoConsolidado]:
    """Consolida datos de Source 1 (stock ERP) y Source 2 (colores)."""
    all_skus = set(source1.keys()) | set(source2.keys())
    productos: list[ProductoConsolidado] = []

    s1_tax_items = {sku: info["taxonomia"] for sku, info in source1.items() if info.get("taxonomia") is not None}
    indice_s1 = construir_indice_nombres(s1_tax_items) if s1_tax_items else {}

    for sku in sorted(all_skus):
        s1 = source1.get(sku, {})
        s2_rows = source2.get(sku, [])

        descripcion = s1.get("descripcion", "") or ""
        stock = max(0, s1.get("stock", 0))
        predespacho = max(0, s1.get("predespacho", 0))
        disponible = max(0, stock - predespacho)

        tax = s1.get("taxonomia")
        tax_fuente = "s1" if tax is not None else ""

        if tax is None and source2_tax and sku in source2_tax:
            t2 = source2_tax.get(sku) or {}
            cand = resolver_fallback(
                indice_s1,
                grupo=t2.get("grupo"),
                tipo=t2.get("tipo"),
                familia=t2.get("familia"),
            )
            if cand is not None:
                tax = cand
                tax_fuente = "s2_fallback"

        colores = _agrupar_colores(s2_rows)

        # Fallback descripción: S2 modelo, luego SKU
        if not descripcion and s2_rows:
            for _, mod, _ in s2_rows:
                if mod and mod.strip():
                    descripcion = mod
                    break
        if not descripcion:
            descripcion = f"ARTÍCULO {sku}"

        alertas = _inferir_alertas_nuevo(stock, predespacho, disponible, colores, bool(s1), bool(s2_rows))

        modelo = ""
        if colores:
            for c in colores:
                if c.disenos:
                    modelo = c.disenos[0].nombre
                    break

        productos.append(ProductoConsolidado(
            sku=sku,
            descripcion=descripcion,
            stock_referencial=stock,
            predespacho_total=predespacho,
            disponible=disponible,
            modelo=modelo,
            colores=colores,
            alertas=alertas,
            taxonomia=tax,
            taxonomia_fuente=tax_fuente,
        ))

    return productos


def _agrupar_colores(rows: list[tuple[str, str, int]]) -> list[ColorStock]:
    grupos: dict[str, dict[str, int]] = {}
    for color, modelo, cant in rows:
        if color not in grupos:
            grupos[color] = {}
        grupos[color][modelo] = grupos[color].get(modelo, 0) + cant

    result = []
    for color, disenos_map in grupos.items():
        disenos = [Diseno(nombre=m, cantidad=c) for m, c in disenos_map.items() if c > 0]
        total = sum(d.cantidad for d in disenos)
        if total > 0:
            result.append(ColorStock(nombre=color, total=total, disenos=disenos))
    return result


def _inferir_alertas_nuevo(
    stock: int,
    predespacho: int,
    disponible: int,
    colores: list[ColorStock],
    found_in_s1: bool = True,
    found_in_s2: bool = True,
) -> list[Alerta]:
    alertas: list[Alerta] = []
    if not found_in_s1:
        alertas.append(Alerta(
            tipo=AlertaTipo.REFERENCIA_STOCK_FALTANTE,
            mensaje="SKU no encontrado en reporte de Stock (Source 1)",
            severidad=AlertaSeveridad.ALTA,
        ))
        return alertas
    if found_in_s1 and not found_in_s2:
        alertas.append(Alerta(
            tipo=AlertaTipo.DETALLE_COLOR_FALTANTE,
            mensaje="Sin detalle de colores (Source 2)",
            severidad=AlertaSeveridad.BAJA,
        ))
    if predespacho > stock:
        alertas.append(Alerta(
            tipo=AlertaTipo.PREDESPACHO_EXCEDE_STOCK,
            mensaje=f"Predespacho ({predespacho}) excede stock ({stock})",
            severidad=AlertaSeveridad.ALTA,
        ))
    if stock == 0 and predespacho > 0:
        alertas.append(Alerta(
            tipo=AlertaTipo.SIN_STOCK,
            mensaje="Sin stock con predespacho pendiente",
            severidad=AlertaSeveridad.ALTA,
        ))
    elif disponible == 0 and stock > 0:
        alertas.append(Alerta(
            tipo=AlertaTipo.DISPONIBLE_CERO,
            mensaje="Stock comprometido al 100%",
            severidad=AlertaSeveridad.MEDIA,
        ))
    total_colores = sum(c.total for c in colores)
    if total_colores > 0 and total_colores > stock:
        alertas.append(Alerta(
            tipo=AlertaTipo.COLORES_EXCEDEN_STOCK,
            mensaje=f"Total colores ({total_colores}) excede stock total ({stock})",
            severidad=AlertaSeveridad.ALTA,
        ))
    elif total_colores > 0 and total_colores < stock:
        alertas.append(Alerta(
            tipo=AlertaTipo.COLORES_MENOR_A_STOCK,
            mensaje=f"Total colores ({total_colores}) menor a stock ({stock}); diferencia {stock - total_colores} (posible detalle incompleto en ERP)",
            severidad=AlertaSeveridad.INFO,
        ))
    return alertas


def _inferir_alertas(*args, **kwargs):
    """Compatibilidad con firma antigua: (stock, predespacho, suma_colores, disponible, found_in_s1=True, found_in_s2=True)."""
    if kwargs:
        stock = kwargs.get("stock", args[0] if len(args) > 0 else 0)
        predespacho = kwargs.get("predespacho", args[1] if len(args) > 1 else 0)
        suma_colores = kwargs.get("suma_colores", args[2] if len(args) > 2 else 0)
        disponible = kwargs.get("disponible", args[3] if len(args) > 3 else 0)
        found_in_s1 = kwargs.get("found_in_s1", args[4] if len(args) > 4 else True)
        found_in_s2 = kwargs.get("found_in_s2", args[5] if len(args) > 5 else True)
    else:
        stock = args[0] if len(args) > 0 else 0
        predespacho = args[1] if len(args) > 1 else 0
        suma_colores = args[2] if len(args) > 2 else 0
        disponible = args[3] if len(args) > 3 else 0
        found_in_s1 = args[4] if len(args) > 4 else True
        found_in_s2 = args[5] if len(args) > 5 else True
    colores = [ColorStock(nombre="__x__", total=int(suma_colores), disenos=[])] if suma_colores else []
    return _inferir_alertas_nuevo(int(stock), int(predespacho), int(disponible), colores, bool(found_in_s1), bool(found_in_s2))
