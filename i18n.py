"""
OpenBurn - Internationalization (i18n) Module
Centralized translation lookup dictionary supporting English (en) and German (de).
"""

TRANSLATIONS = {
    "en": {
        "menu_file": "File", "menu_load_svg": "Load SVG...", "menu_load_gcode": "Load G-Code...",
        "menu_load_img": "Engrave Image (PNG/JPG)...", "menu_open_proj": "Open Project (.oburn)...",
        "menu_save_proj": "Save Project (.oburn)...", "menu_clear": "Clear Workspace",
        "menu_tools": "Tools", "menu_test_grid": "Material Test Generator...",
        "menu_union": "Boolean Union (∪)", "menu_diff": "Boolean Subtract (−)", "menu_inter": "Boolean Intersect (∩)",
        "menu_settings": "Settings", "menu_app_settings": "Program Settings...",
        "menu_machine_settings": "Machine Settings...", "menu_help": "Help", "menu_about": "About OpenBurn...",
        "tab_layers": "Layers & Export", "tab_control": "Laser Control",
        "app_settings_title": "OpenBurn - Program Settings",
        "lbl_language": "Language:", "lbl_canvas_bg": "Canvas Background:",
        "lbl_grid_major": "Major Grid (50mm):", "lbl_grid_minor": "Minor Grid (10mm):",
        "btn_group": "Group", "btn_ungroup": "Ungroup", "btn_array": "⊞ Grid Array",
        "btn_preview": "👁 Preview", "btn_export": "Save G-Code",
        "grp_layers": "Cut / Engrave Layers (Order = Execution)",
        "btn_up": "▲ Up", "btn_down": "▼ Down",
        "grp_params": "Layer Parameters", "lbl_op": "Operation:", "lbl_speed": "Speed:",
        "lbl_power": "Power:", "lbl_passes": "Passes:", "lbl_zstep": "Z-Step:",
        "lbl_kerf": "Kerf Offset:", "lbl_interval": "Fill Interval:",
        "grp_origin": "Job Origin & Postprocessor", "lbl_start_from": "Start From:", "lbl_dialect": "Dialect:",
        "msg_no_vectors_title": "No Vectors", "msg_no_vectors_body": "Please load a file or draw a shape first.",
        "msg_done": "Done", "msg_saved": "G-Code saved:\n{path}",
        "about_title": "About OpenBurn",
    },
    "de": {
        "menu_file": "Datei", "menu_load_svg": "SVG laden...", "menu_load_gcode": "G-Code laden...",
        "menu_load_img": "Bild gravieren (PNG/JPG)...", "menu_open_proj": "Projekt öffnen (.oburn)...",
        "menu_save_proj": "Projekt speichern (.oburn)...", "menu_clear": "Arbeitsfläche leeren",
        "menu_tools": "Werkzeuge", "menu_test_grid": "Material-Lasertest Generator...",
        "menu_union": "Boolesch Vereinigen (∪)", "menu_diff": "Boolesch Subtrahieren (−)", "menu_inter": "Boolesch Schnittmenge (∩)",
        "menu_settings": "Einstellungen", "menu_app_settings": "Programm-Einstellungen...",
        "menu_machine_settings": "Maschinen-Einstellungen...", "menu_help": "Hilfe", "menu_about": "Über OpenBurn...",
        "tab_layers": "Layer & Export", "tab_control": "Laser Steuerung",
        "app_settings_title": "OpenBurn - Programm-Einstellungen",
        "lbl_language": "Sprache:", "lbl_canvas_bg": "Canvas Hintergrund:",
        "lbl_grid_major": "Haupt-Raster (50mm):", "lbl_grid_minor": "Neben-Raster (10mm):",
        "btn_group": "Gruppieren", "btn_ungroup": "Auflösen", "btn_array": "⊞ Grid-Array",
        "btn_preview": "👁 Vorschau", "btn_export": "G-Code speichern",
        "grp_layers": "Cut / Engrave Layer (Reihenfolge = Schnittfolge)",
        "btn_up": "▲ Hoch", "btn_down": "▼ Runter",
        "grp_params": "Layer-Parameter", "lbl_op": "Operation:", "lbl_speed": "Geschwindigkeit:",
        "lbl_power": "Intensität:", "lbl_passes": "Durchgänge:", "lbl_zstep": "Z-Zustellung:",
        "lbl_kerf": "Kerf Offset:", "lbl_interval": "Füll-Abstand:",
        "grp_origin": "Job-Ursprung & Postprozessor", "lbl_start_from": "Starten von:", "lbl_dialect": "Dialekt:",
        "msg_no_vectors_title": "Keine Vektoren", "msg_no_vectors_body": "Bitte lade eine Datei oder zeichne eine Form.",
        "msg_done": "Fertig", "msg_saved": "G-Code gespeichert:\n{path}",
        "about_title": "Über OpenBurn",
    },
}

_CURRENT_LANG = "en"

def set_language(lang_code: str) -> None:
    """Switches the active UI language code ('en' or 'de')."""
    global _CURRENT_LANG
    if lang_code in TRANSLATIONS:
        _CURRENT_LANG = lang_code

def tr(key: str, **kwargs) -> str:
    """Translates a lookup key into the active language with optional format arguments."""
    text = TRANSLATIONS.get(_CURRENT_LANG, TRANSLATIONS["en"]).get(key, key)
    return text.format(**kwargs) if kwargs else text

