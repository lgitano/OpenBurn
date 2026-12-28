"""
OpenBurn - Internationalization (i18n) Module
Centralized translation lookup dictionary enabling multi-language UI support
without hardcoded strings scattered across widgets.
"""

TRANSLATIONS = {
    "de": {
        "menu_file": "Datei", "menu_load_svg": "SVG laden...", "menu_load_gcode": "G-Code laden...",
        "menu_clear": "Arbeitsfläche leeren", "menu_settings": "Einstellungen",
        "menu_app_settings": "Programm-Einstellungen...", "menu_machine_settings": "Maschinen-Einstellungen...",
        "tab_layers": "Layer & Export", "tab_control": "Laser Steuerung",
        "app_settings_title": "OpenBurn - Programm-Einstellungen",
        "lbl_language": "Sprache:", "lbl_canvas_bg": "Canvas Hintergrund:",
        "lbl_grid_major": "Haupt-Raster (50mm):", "lbl_grid_minor": "Neben-Raster (10mm):",
        "btn_group": "Gruppieren", "btn_ungroup": "Auflösen", "btn_array": "⊞ Grid-Array",
        "btn_union": "∪ Vereinigen", "btn_diff": "− Subtrahieren", "btn_inter": "∩ Schnittmenge",
        "btn_preview": "👁 Vorschau", "btn_export": "G-Code speichern",
        "msg_no_vectors_title": "Keine Vektoren", "msg_no_vectors_body": "Bitte lade eine Datei oder zeichne eine Form.",
        "msg_done": "Fertig", "msg_saved": "G-Code gespeichert:\n{path}",
    },
    "en": {
        "menu_file": "File", "menu_load_svg": "Load SVG...", "menu_load_gcode": "Load G-Code...",
        "menu_clear": "Clear Workspace", "menu_settings": "Settings",
        "menu_app_settings": "Program Settings...", "menu_machine_settings": "Machine Settings...",
        "tab_layers": "Layers & Export", "tab_control": "Laser Control",
        "app_settings_title": "OpenBurn - Program Settings",
        "lbl_language": "Language:", "lbl_canvas_bg": "Canvas Background:",
        "lbl_grid_major": "Major Grid (50mm):", "lbl_grid_minor": "Minor Grid (10mm):",
        "btn_group": "Group", "btn_ungroup": "Ungroup", "btn_array": "⊞ Grid Array",
        "btn_union": "∪ Union", "btn_diff": "− Subtract", "btn_inter": "∩ Intersect",
        "btn_preview": "👁 Preview", "btn_export": "Save G-Code",
        "msg_no_vectors_title": "No Vectors", "msg_no_vectors_body": "Please load a file or draw a shape first.",
        "msg_done": "Done", "msg_saved": "G-Code saved:\n{path}",
    },
}

_CURRENT_LANG = "de"


def set_language(lang_code: str) -> None:
    """Switches the active UI language code ('de' or 'en')."""
    global _CURRENT_LANG
    if lang_code in TRANSLATIONS:
        _CURRENT_LANG = lang_code


def tr(key: str, **kwargs) -> str:
    """Translates a lookup key into the active language with optional format arguments."""
    text = TRANSLATIONS.get(_CURRENT_LANG, TRANSLATIONS["de"]).get(key, key)
    return text.format(**kwargs) if kwargs else text

