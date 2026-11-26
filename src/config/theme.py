from __future__ import annotations
from dataclasses import dataclass
from enum import Enum

import flet as ft


class Modo(str, Enum):
    LIGHT = "light"
    DARK = "dark"


@dataclass
class Paleta:
    bg: str
    surface: str
    surface_hover: str
    accent: str
    text: str
    text_secondary: str
    border: str
    success: str
    success_bg: str
    warning: str
    warning_bg: str
    danger: str
    danger_bg: str
    info: str
    info_bg: str
    violet: str
    violet_bg: str
    color_alerta: str
    glass_bg: str
    glass_border: str
    input_bg: str
    on_accent: str = "#ffffff"
    on_danger: str = "#ffffff"
    accent_hover: str = "#047857"
    overlay: str = "rgba(0,0,0,0.4)"
    overlay_strong: str = "rgba(0,0,0,0.6)"
    shadow: str = "rgba(15,23,42,0.08)"


LIGHT: Paleta = Paleta(
    bg="#f8fafc",
    surface="#ffffff",
    surface_hover="#f1f5f9",
    accent="#0F766E",
    text="#0f172a",
    text_secondary="#475569",
    border="#e2e8f0",
    success="#059669",
    success_bg="#ecfdf5",
    warning="#d97706",
    warning_bg="#fffbeb",
    danger="#dc2626",
    danger_bg="#fef2f2",
    info="#0284c7",
    info_bg="#f0f9ff",
    violet="#7c3aed",
    violet_bg="#f5f3ff",
    color_alerta="#0F766E",
    glass_bg="#f8fafc",
    glass_border="#e2e8f0",
    input_bg="#f1f5f9",
    on_accent="#ffffff",
    on_danger="#ffffff",
    accent_hover="#0D6962",
    overlay="rgba(15,23,42,0.35)",
    overlay_strong="rgba(15,23,42,0.55)",
    shadow="rgba(15,23,42,0.08)",
)

DARK: Paleta = Paleta(
    bg="#090d16",
    surface="#111827",
    surface_hover="#1f2937",
    accent="#14B8A6",
    text="#f9fafb",
    text_secondary="#9ca3af",
    border="#243041",
    success="#34d399",
    success_bg="#052e1a",
    warning="#fbbf24",
    warning_bg="#3b2308",
    danger="#f87171",
    danger_bg="#3b1212",
    info="#38bdf8",
    info_bg="#082c45",
    violet="#a78bfa",
    violet_bg="#1e1b4b",
    color_alerta="#14B8A6",
    glass_bg="#111827",
    glass_border="#243041",
    input_bg="#1e293b",
    on_accent="#ffffff",
    on_danger="#ffffff",
    accent_hover="#0F766E",
    overlay="rgba(0,0,0,0.45)",
    overlay_strong="rgba(0,0,0,0.65)",
    shadow="rgba(0,0,0,0.35)",
)


# ── KPI configuration ───────────────────────────────────────────────

@dataclass
class KpiConf:
    key: str
    label: str
    icon: str
    color: str
    idle_bg: str
    hover_bg: str


KPI_LIGHT: list[KpiConf] = [
    KpiConf("total", "Total", ft.Icons.GRID_VIEW_ROUNDED, "#475569", "#FFFFFF", "#F8FAFC"),
    KpiConf("con_stock", "Con Stock", ft.Icons.CHECK_CIRCLE_ROUNDED, "#0F766E", "#FFFFFF", "#F8FAFC"),
    KpiConf("sin_stock", "Sin Stock", ft.Icons.REMOVE_SHOPPING_CART_ROUNDED, "#DC2626", "#FFFFFF", "#F8FAFC"),
    KpiConf("traslados", "Traslados", ft.Icons.LOCAL_SHIPPING_ROUNDED, "#6D28D9", "#FFFFFF", "#F8FAFC"),
]

KPI_DARK: list[KpiConf] = [
    KpiConf("total", "Total", ft.Icons.GRID_VIEW_ROUNDED, "#94A3B8", "#111827", "#182233"),
    KpiConf("con_stock", "Con Stock", ft.Icons.CHECK_CIRCLE_ROUNDED, "#14B8A6", "#111827", "#182233"),
    KpiConf("sin_stock", "Sin Stock", ft.Icons.REMOVE_SHOPPING_CART_ROUNDED, "#F87171", "#111827", "#182233"),
    KpiConf("traslados", "Traslados", ft.Icons.LOCAL_SHIPPING_ROUNDED, "#A78BFA", "#111827", "#182233"),
]


def kpi_config(modo: Modo) -> list[KpiConf]:
    return KPI_DARK if modo == Modo.DARK else KPI_LIGHT
