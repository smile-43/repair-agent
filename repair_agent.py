from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
import json
import math
import re

MATERIAL_NORMS = {
    # --- ПОЛ ---
    "laminate": {"unit": "м²", "waste_factor": 1.10, "price_per_m2": 800, "display": "Ламинат"},
    "linoleum": {"unit": "м²", "waste_factor": 1.05, "price_per_m2": 450, "display": "Линолеум"},
    "carpet": {"unit": "м²", "waste_factor": 1.10, "price_per_m2": 600, "display": "Ковролин"},
    "vinyl_floor": {"unit": "м²", "waste_factor": 1.10, "price_per_m2": 1400, "display": "Виниловый пол (LVT/SPC)"},
    "cork_floor": {"unit": "м²", "waste_factor": 1.10, "price_per_m2": 1800, "display": "Пробковое покрытие"},
    "floor_tiles": {"unit": "м²", "waste_factor": 1.15, "price_per_m2": 1200, "display": "Плитка напольная"},
    "porcelain_stoneware": {"unit": "м²", "waste_factor": 1.15, "price_per_m2": 1500, "display": "Керамогранит"},
    "floor_skirting": {"unit": "шт 2.5м", "length_per_pc": 2.5, "price_per_pc": 150, "display": "Плинтус напольный"},
    "laminate_underlay": {"unit": "м²", "waste_factor": 1.05, "price_per_m2": 80, "display": "Подложка под ламинат (3мм)"},
    "vinyl_underlay": {"unit": "м²", "waste_factor": 1.05, "price_per_m2": 120, "display": "Подложка под виниловый пол"},
    "cork_underlay": {"unit": "м²", "waste_factor": 1.05, "price_per_m2": 250, "display": "Подложка пробковая"},

    # ОСНОВАНИЕ ПОД ПОЛ
    "plywood": {"unit": "лист 1.5×1.5м (2.25м²)", "waste_factor": 1.10, "price_per_sheet": 1800, "sheet_area": 2.25, "display": "Фанера 12мм"},
    "osb": {"unit": "лист 2.5×1.25м (3.125м²)", "waste_factor": 1.10, "price_per_sheet": 1200, "sheet_area": 3.125, "display": "ОСБ плита 9мм"},
    "dvb": {"unit": "лист 2.75×1.7м (4.675м²)", "waste_factor": 1.10, "price_per_sheet": 450, "sheet_area": 4.675, "display": "ДВП 3.2мм"},
    "floor_screws": {"unit": "уп 200шт", "consumption_pack_per_m2": 0.15, "price_per_pack": 200, "display": "Саморезы по дереву (для плит основания)"},

    # --- СТЯЖКА ---
    "screed_mix": {"unit": "мешок 25кг", "consumption_kg_per_m2_per_cm": 18, "price_per_bag": 320, "display": "Смесь для стяжки"},
    "screed_reinforcement": {"unit": "м²", "price_per_m2": 90, "display": "Сетка армирующая для стяжки"},

    # --- СТЕНЫ ---
    "wallpaper": {"unit": "рулон", "waste_factor": 1.05, "price_per_roll": 900, "roll_area": 5.3, "display": "Обои"},
    "wallpaper_glue": {"unit": "уп 200г", "pack_per_m2": 0.04, "price_per_pack": 220, "display": "Клей для обоев"},
    "wall_tiles": {"unit": "м²", "waste_factor": 1.15, "price_per_m2": 1400, "display": "Плитка настенная"},
    "plaster_cement": {"unit": "мешок 25кг", "consumption_kg_per_m2_per_mm": 17, "price_per_bag": 380, "display": "Штукатурка цементная"},
    "plaster_gypsum": {"unit": "мешок 30кг", "consumption_kg_per_m2_per_mm": 8.5, "price_per_bag": 450, "display": "Штукатурка гипсовая (Ротбанд)"},
    "putty": {"unit": "мешок 20кг", "consumption_kg_per_m2": 1.2, "price_per_bag": 420, "display": "Шпатлёвка финишная"},
    "metal_corner": {"unit": "м.п.", "consumption_per_m2": 0.08, "price_per_mp": 65, "display": "Уголок металлический перфорированный"},

    # --- ГКЛ (облицовка стен) ---
    "drywall": {"unit": "лист 1.2×2.5м (3м²)", "waste_factor": 1.10, "price_per_sheet": 550, "sheet_area": 3.0, "display": "ГКЛ обычный"},
    "drywall_moisture_resistant": {"unit": "лист 1.2×2.5м (3м²)", "waste_factor": 1.10, "price_per_sheet": 780, "sheet_area": 3.0, "display": "ВГКЛ влагостойкий"},

    # --- Каркас для облицовки СТЕН ГКЛ ---
    "profile_cd": {"unit": "шт 3м", "consumption_per_m2": 0.9, "price_per_pc": 320, "display": "Профиль CD 60×27"},
    "profile_ud": {"unit": "шт 3м", "consumption_per_m2": 0.3, "price_per_pc": 280, "display": "Профиль UD 28×27"},
    "suspense_direct": {"unit": "шт", "consumption_per_m2": 1.5, "price_per_pc": 25, "display": "Подвес прямой"},
    "drywall_screws": {"unit": "уп 200шт", "consumption_per_m2": 0.1, "price_per_pack": 180, "display": "Саморезы для ГКЛ"},

    # Каркас для ПОТОЛКА из ГКЛ
    "ceiling_profile_main": {"unit": "шт 3м", "consumption_per_m2": 1.2, "price_per_pc": 320, "display": "Профиль потолочный CD 60×27 (основной)"},
    "ceiling_profile_guide": {"unit": "шт 3м", "consumption_per_m2": 0.4, "price_per_pc": 280, "display": "Профиль потолочный UD 28×27 (направляющий)"},
    "ceiling_suspension": {"unit": "шт", "consumption_per_m2": 1.3, "price_per_pc": 35, "display": "Подвес прямой потолочный"},
    "ceiling_screws": {"unit": "уп 200шт", "consumption_per_m2": 0.12, "price_per_pack": 180, "display": "Саморезы для потолка из ГКЛ"},
    "ceiling_crab_connector": {"unit": "шт", "consumption_per_m2": 0.6, "price_per_pc": 45, "display": "Соединитель 'краб' для профилей"},

    # --- ПЕРЕГОРОДКИ ИЗ ГКЛ ---
    "partition_drywall": {"unit": "лист 1.2×2.5м (3м²)", "waste_factor": 1.15, "sheets_per_m2_double_side": 0.75, "price_per_sheet": 550, "sheet_area": 3.0, "display": "ГКЛ для перегородок (2 слоя)"},
    "profile_cw": {"unit": "шт", "consumption_per_m2": 0.6, "price_per_pc": 550, "display": "Профиль CW 50×50 (2.5м) - стойка"},
    "profile_uw": {"unit": "шт", "consumption_per_m2": 0.4, "price_per_pc": 380, "display": "Профиль UW 50×40 (3м) - направляющая"},
    "mineral_wool": {"unit": "м²", "consumption_per_m2": 1.0, "price_per_m2": 180, "display": "Минвата для звукоизоляции (50мм)"},
    "partition_screws": {"unit": "уп 200шт", "consumption_per_m2": 0.15, "price_per_pack": 220, "display": "Саморезы для перегородок"},

    # --- ВСПОМОГАТЕЛЬНЫЕ ---
    "tile_adhesive": {"unit": "мешок 25кг", "consumption_kg_per_m2": 4.0, "price_per_bag": 420, "display": "Плиточный клей"},
    "grout": {"unit": "упаковка 2кг", "consumption_kg_per_m2": 0.5, "price_per_pack": 280, "display": "Затирка для плитки"},
    "primer": {"unit": "литр", "consumption_l_per_m2": 0.2, "price_per_l": 180, "display": "Грунтовка"},

    # --- ПОТОЛОК ---
    "stretch_ceiling": {"unit": "м²", "price_per_m2": 650, "display": "Натяжной потолок (полотно)"},
    "ceiling_molding": {"unit": "м.п.", "price_per_mp": 120, "display": "Потолочный плинтус (маскировочная лента)"},
    "ceiling_light_housing": {"unit": "шт", "price_per_pc": 350, "display": "Закладная под светильник"},
    "ceiling_light": {"unit": "шт", "price_per_pc": 800, "display": "Встраиваемый светильник"},

    # --- ЭЛЕКТРИКА ---
    "cable_vvg_3x2_5": {"unit": "м", "consumption_per_outlet": 15, "price_per_m": 95, "display": "Кабель ВВГ-нг 3×2.5 (розетки)"},
    "cable_vvg_3x1_5": {"unit": "м", "consumption_per_m2": 1.2, "price_per_m": 65, "display": "Кабель ВВГ-нг 3×1.5 (освещение)"},
    "flush_mounted_box": {"unit": "шт", "price_per_pc": 45, "display": "Подрозетник"},
    "socket": {"unit": "шт", "price_per_pc": 380, "display": "Розетка (с заземлением)"},
    "switch": {"unit": "шт", "price_per_pc": 320, "display": "Выключатель"},
    "circuit_breaker": {"unit": "шт", "price_per_pc": 450, "display": "Автомат 16А"},
    "corrugation": {"unit": "м", "price_per_m": 18, "display": "Гофра ПВХ 20мм"},
    "electrical_tape": {"unit": "шт", "price_per_pc": 120, "display": "Изолента / клеммы WAGO (уп)"},
}

FLOOR_BASE_MATERIALS = ["plywood", "osb", "dvb"]

SYNONYMS_WALL = {
    "mortar": "plaster_cement", "cement": "plaster_cement", "concrete": "plaster_cement",
    "rendering": "plaster_cement", "stucco": "plaster_cement", "штукатурка": "plaster_gypsum",
    "цементная_штукатурка": "plaster_cement", "гипсовая_штукатурка": "plaster_gypsum",
    "ротбанд": "plaster_gypsum", "plaster": "plaster_gypsum",
    "шпаклевка": "putty", "шпатлевка": "putty", "spackle": "putty",
    "gypsum_board": "drywall", "gkl": "drywall", "гкл": "drywall",
    "vgkl": "drywall_moisture_resistant", "вгкл": "drywall_moisture_resistant",
    "moisture_resistant_drywall": "drywall_moisture_resistant",
    "ceramic": "wall_tiles", "керамика": "wall_tiles", "кафель": "wall_tiles",
    "paint": "putty", "побелка": "putty",
}

SYNONYMS_FLOOR = {
    "laminate_flooring": "laminate", "lamella": "laminate",
    "vinyl": "vinyl_floor", "pvh": "vinyl_floor", "lvt": "vinyl_floor", "spc": "vinyl_floor",
    "виниловый": "vinyl_floor",
    "cork": "cork_floor", "пробка": "cork_floor", "пробковый": "cork_floor",
    "carpet_floor": "carpet", "ковролин": "carpet",
    "ceramic_tile": "floor_tiles", "плитка": "floor_tiles",
    "керамогранит": "porcelain_stoneware", "porcelain": "porcelain_stoneware",
    "фанера": "plywood", "plywood_floor": "plywood", "фанерный_пол": "plywood",
    "осб": "osb", "osb_floor": "osb", "osb_плита": "osb", "осб_плита": "osb",
    "двп": "dvb", "dvb_floor": "dvb", "оргалит": "dvb", "древесноволокнистая_плита": "dvb",
}

def normalize_wall_type(wt: str) -> str:
    return SYNONYMS_WALL.get(wt.lower().strip(), wt.lower().strip())

def normalize_floor_type(ft: str) -> str:
    return SYNONYMS_FLOOR.get(ft.lower().strip(), ft.lower().strip())

def parse_plaster_thickness(text: str) -> int:
    """
    Извлекает толщину штукатурки из текста запроса.
    Возвращает толщину в мм. Если не найдена — возвращает None.
    
    Поддерживает:
    - "штукатурка 1 см" -> 10 мм
    - "штукатурка 10 мм" -> 10 мм
    - "штукатурка 1.5 см" -> 15 мм
    - "штукатурка 15мм" -> 15 мм
    - "слой штукатурки 2 см" -> 20 мм
    """
    text_lower = text.lower()
    
    # Паттерн 1: "штукатурка N см" / "штукатурка N мм" / "штукатурка N,N см"
    m = re.search(
        r'штукатурк[аиуе]?\s*[:=]?\s*(\d+[.,]?\d*)\s*(см|мм|сантиметр|миллиметр)',
        text_lower
    )
    if m:
        value = float(m.group(1).replace(',', '.'))
        unit = m.group(2)
        if unit.startswith('см') or unit.startswith('сантиметр'):
            return int(value * 10)
        else:
            return int(value)
    
    # Паттерн 2: "слой N см/мм" (если рядом есть штукатурка)
    if 'штукатур' in text_lower:
        m = re.search(r'сло[йяю]\s*[:=]?\s*(\d+[.,]?\d*)\s*(см|мм|сантиметр|миллиметр)', text_lower)
        if m:
            value = float(m.group(1).replace(',', '.'))
            unit = m.group(2)
            if unit.startswith('см') or unit.startswith('сантиметр'):
                return int(value * 10)
            else:
                return int(value)
    
    return None

def force_add_mentioned_materials(description: str, data: dict) -> dict:
    text_lower = description.lower()

    # --- Стены ---
    wall_types = data.get("wall_types", [])

    has_gypsum_mention = 'гипсов' in text_lower or 'ротбанд' in text_lower
    has_cement_mention = 'цементн' in text_lower
    has_plaster_word = 'штукатур' in text_lower

    if has_plaster_word and not has_gypsum_mention and not has_cement_mention:
        room_type = data.get('room_type', 'living_room')
        default_plaster = 'plaster_cement' if room_type in ['bathroom', 'kitchen'] else 'plaster_gypsum'
        other_plaster = 'plaster_gypsum' if default_plaster == 'plaster_cement' else 'plaster_cement'

        if other_plaster in wall_types:
            wall_types.remove(other_plaster)
            print(f"   [~] Убран дубликат штукатурки: {other_plaster} (оставлен {default_plaster})")
        if default_plaster not in wall_types:
            wall_types.append(default_plaster)
            print(f"   [+] Добавлена штукатурка по умолчанию: {default_plaster}")

    elif has_gypsum_mention and has_plaster_word:
        if 'plaster_cement' in wall_types:
            wall_types.remove('plaster_cement')
            print(f"   [~] Исправлено: цементная штукатурка заменена на гипсовую")
        if 'plaster_gypsum' not in wall_types:
            wall_types.append('plaster_gypsum')
            print(f"   [+] Принудительно добавлено: гипсовая штукатурка")

    elif has_cement_mention and has_plaster_word:
        if 'plaster_gypsum' in wall_types:
            wall_types.remove('plaster_gypsum')
            print(f"   [~] Исправлено: гипсовая штукатурка заменена на цементную")
        if 'plaster_cement' not in wall_types:
            wall_types.append('plaster_cement')
            print(f"   [+] Принудительно добавлено: цементная штукатурка")

    if 'plaster_cement' in wall_types and 'plaster_gypsum' in wall_types:
        room_type = data.get('room_type', 'living_room')
        if room_type in ['bathroom', 'kitchen']:
            wall_types.remove('plaster_gypsum')
            print(f"   [~] ФИНАЛЬНО: убрана гипсовая штукатурка (осталась цементная для {room_type})")
        else:
            wall_types.remove('plaster_cement')
            print(f"   [~] ФИНАЛЬНО: убрана цементная штукатурка (осталась гипсовая для {room_type})")

    # Обои
    if ('обо' in text_lower) and ('wallpaper' not in wall_types):
        wall_types.append('wallpaper')
        print(f"   [+] Принудительно добавлено: обои")

    # Плитка на стенах
    if ('плитк' in text_lower and 'стен' in text_lower) and ('wall_tiles' not in wall_types):
        wall_types.append('wall_tiles')
        print(f"   [+] Принудительно добавлено: плитка на стенах")

    # Шпатлёвка для СТЕН
    has_wall_putty_context = False
    if 'шпатл' in text_lower or 'шпакл' in text_lower:
        wall_putty_patterns = [
            r'стен[аыуе].*?(шпатл|шпакл)',
            r'(шпатл|шпакл).*?стен[аыуе]',
        ]
        has_wall_putty_context = any(re.search(p, text_lower) for p in wall_putty_patterns)
        if not has_wall_putty_context and ('штукатур' in text_lower or 'обо' in text_lower):
            has_wall_putty_context = True

    if has_wall_putty_context and 'putty' not in wall_types:
        wall_types.append('putty')
        print(f"   [+] Принудительно добавлено: шпатлёвка для стен")

    # ГКЛ на стенах — с учётом типа помещения
    has_wall_gkl_context = False
    wall_gkl_patterns = [
        r'стен[аыуе].*?(гкл|гипсокартон)',
        r'(гкл|гипсокартон).*?стен[аыуе]',
        r'облицовк[аиу].*?(гкл|гипсокартон)',
    ]
    has_wall_gkl_context = any(re.search(p, text_lower) for p in wall_gkl_patterns)

    room_type = data.get('room_type', 'living_room')
    requires_moisture_resistant = room_type in ['bathroom', 'kitchen'] or 'влагостойк' in text_lower

    if has_wall_gkl_context or 'drywall' in wall_types or 'drywall_moisture_resistant' in wall_types:
        if requires_moisture_resistant:
            if 'drywall' in wall_types:
                wall_types.remove('drywall')
                print(f"   [~] ВЛАЖНОЕ ПОМЕЩЕНИЕ ({room_type}): ГКЛ заменён на ВГКЛ")
            if 'drywall_moisture_resistant' not in wall_types:
                wall_types.append('drywall_moisture_resistant')
                print(f"   [+] ВЛАЖНОЕ ПОМЕЩЕНИЕ ({room_type}): добавлен ВГКЛ")
        else:
            if 'drywall_moisture_resistant' in wall_types and 'влагостойк' not in text_lower:
                wall_types.remove('drywall_moisture_resistant')
                wall_types.append('drywall')
                print(f"   [~] СУХОЕ ПОМЕЩЕНИЕ: ВГКЛ заменён на обычный ГКЛ")
            elif 'drywall' not in wall_types and 'drywall_moisture_resistant' not in wall_types:
                wall_types.append('drywall')
                print(f"   [+] Добавлено: ГКЛ (стены)")

    data["wall_types"] = list(dict.fromkeys(wall_types))

    # Извлечение толщины штукатурки (если LLM не распарсил)
    if has_plaster_word and data.get("plaster_thickness_mm") in [None, 0, 20]:
        parsed_thickness = parse_plaster_thickness(description)
        if parsed_thickness is not None and parsed_thickness != data.get("plaster_thickness_mm"):
            data["plaster_thickness_mm"] = parsed_thickness
            print(f"   [+] Толщина штукатурки: {parsed_thickness} мм (извлечено из запроса)")

    # --- Пол ---
    floor_type = data.get("floor_type", "laminate")
    if 'ламинат' in text_lower and floor_type != "laminate":
        data["floor_type"] = "laminate"
        print(f"   [~] Исправлен тип пола: ламинат")
    elif 'линолеум' in text_lower and floor_type != "linoleum":
        data["floor_type"] = "linoleum"
        print(f"   [~] Исправлен тип пола: линолеум")
    elif 'ковролин' in text_lower and floor_type != "carpet":
        data["floor_type"] = "carpet"
        print(f"   [~] Исправлен тип пола: ковролин")
    elif 'винилов' in text_lower and floor_type != "vinyl_floor":
        data["floor_type"] = "vinyl_floor"
        print(f"   [~] Исправлен тип пола: виниловый")
    elif 'пробк' in text_lower and floor_type != "cork_floor":
        data["floor_type"] = "cork_floor"
        print(f"   [~] Исправлен тип пола: пробковый")
    elif 'керамогранит' in text_lower and floor_type != "porcelain_stoneware":
        data["floor_type"] = "porcelain_stoneware"
        print(f"   [~] Исправлен тип пола: керамогранит")
    elif ('плитк' in text_lower and 'пол' in text_lower) and floor_type not in ["floor_tiles", "porcelain_stoneware"]:
        data["floor_type"] = "floor_tiles"
        print(f"   [~] Исправлен тип пола: плитка")

    # Плиты основания пола
    floor_materials = data.get("floor_materials", [])
    base_material_map = {
        'фанер': 'plywood', 'осб': 'osb', 'osb': 'osb',
        'двп': 'dvb', 'оргалит': 'dvb',
    }
    for keyword, material_key in base_material_map.items():
        if keyword in text_lower and material_key not in floor_materials:
            floor_materials.append(material_key)
            print(f"   [+] Принудительно добавлено основание пола: {material_key}")
    data["floor_materials"] = list(dict.fromkeys(floor_materials))

    # Потолок — СНАЧАЛА натяжной (приоритет), потом ГКЛ
    if 'натяжн' in text_lower:
        data["ceiling_type"] = "stretch"
        print(f"   [~] Потолок: натяжной (по явному указанию)")
    else:
        has_ceiling_gkl = False
        ceiling_gkl_patterns = [
            r'потолок.*?(гкл|гипсокартон)',
            r'(гкл|гипсокартон).*?потолок',
            r'потолочн.*?(гкл|гипсокартон)',
        ]
        has_ceiling_gkl = any(re.search(p, text_lower) for p in ceiling_gkl_patterns)
        if has_ceiling_gkl and data.get("ceiling_type") != "drywall":
            data["ceiling_type"] = "drywall"
            print(f"   [~] Потолок: гипсокартон")

    # Шпатлёвка для потолка
    if data.get("ceiling_type") == "drywall":
        data["ceiling_needs_putty"] = True
        print(f"   [+] Потолок ГКЛ: добавлена шпатлёвка для потолка")
    elif 'шпатл' in text_lower or 'шпакл' in text_lower:
        ceiling_putty_patterns = [
            r'потолок.*?(шпатл|шпакл)',
            r'(шпатл|шпакл).*?потолок',
        ]
        if any(re.search(p, text_lower) for p in ceiling_putty_patterns):
            data["ceiling_needs_putty"] = True
            print(f"   [+] Добавлена шпатлёвка для потолка (по явному указанию)")

    # --- Электрика ---
    electricity_keywords = ['розетк', 'выключател', 'электрик', 'электропроводк', 'проводк', 'электромонтаж']
    if any(kw in text_lower for kw in electricity_keywords) and not data.get("electrical_explicit"):
        data["electrical_explicit"] = True
        print(f"   [+] Включена электрика")

        if data.get("outlets_count", 0) == 0:
            m = re.search(r'(\d+)\s*стен.*?по\s*(\d+)\s*розетк', text_lower)
            if m:
                data["outlets_count"] = int(m.group(1)) * int(m.group(2))
            else:
                m = re.search(r'(\d+)\s*(розетк)', text_lower)
                if m:
                    data["outlets_count"] = int(m.group(1))
                else:
                    defaults = {'bathroom': 2, 'kitchen': 6, 'bedroom': 4, 'living_room': 5, 'hallway': 2}
                    data["outlets_count"] = defaults.get(data.get('room_type', 'living_room'), 4)

        if data.get("switches_count", 0) == 0:
            m = re.search(r'(\d+)\s*(выключател)', text_lower)
            if m:
                data["switches_count"] = int(m.group(1))
            else:
                data["switches_count"] = 1

    # --- Двери ---
    doors = data.get("doors", [])
    m = re.search(r'(один|одна|два|две|три|четыре|пять|\d+)\s*(дверн\w*|двер\w*)\s*(проём\w*|проем\w*)?\s*(по)?\s*(\d+[.,]?\d*)\s*[*xх×]\s*(\d+[.,]?\d*)', text_lower)
    if m:
        count_str = m.group(1)
        count_map = {'один': 1, 'одна': 1, 'два': 2, 'две': 2, 'три': 3, 'четыре': 4, 'пять': 5}
        if count_str in count_map:
            count = count_map[count_str]
        else:
            try:
                count = int(count_str)
            except ValueError:
                count = 1
        door_w = float(m.group(5).replace(',', '.'))
        door_h = float(m.group(6).replace(',', '.'))
        new_doors = [{"width": door_w, "height": door_h} for _ in range(count)]
        if len(new_doors) != len(doors):
            data["doors"] = new_doors
            print(f"   [~] Исправлено количество дверей: {count} шт ({door_w}x{door_h}м)")

    return data

# LLM
llm = ChatOllama(model="qwen2.5:7b", temperature=0.0)

def call_llm(system_prompt: str, user_prompt: str) -> str:
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    return llm.invoke(messages).content

def parse_room_dimensions(description: str) -> dict:
    system_prompt = """Ты - парсер. Извлеки данные из текста о ремонте.
Верни ТОЛЬКО валидный JSON без markdown, без пояснений.

ВАЖНО: ОБОИ, ШТУКАТУРКА И ШПАТЛЁВКА — ЭТО НЕ АЛЬТЕРНАТИВЫ, А ЭТАПЫ РАБОТЫ!
Обои клеятся ПОВЕРХ подготовленной стены (штукатурка + шпатлёвка).
Поэтому если пользователь упомянул и обои, и штукатурку, и шпатлёвку — ВСЕ ТРИ должны быть в wall_types.

ТИП ШТУКАТУРКИ (КРИТИЧНО):
- Если пользователь написал "гипсовая штукатурка" или "Ротбанд" -> plaster_gypsum
- Если пользователь написал "цементная штукатурка" -> plaster_cement
- НЕ ПУТАЙ эти два типа! Это разные материалы!
- Если пользователь НЕ уточнил тип — выбери ОДИН: plaster_gypsum для жилых комнат, plaster_cement для ванной/кухни.

ТОЛЩИНА ШТУКАТУРКИ (КРИТИЧНО):
- Если пользователь указал толщину штукатурки (например, "штукатурка 1 см", "штукатурка 10 мм", "слой 15 мм") — 
  ИЗВЛЕКИ её в поле plaster_thickness_mm в МИЛЛИМЕТРАХ!
- "1 см" = 10 мм, "1.5 см" = 15 мм, "2 см" = 20 мм
- "10 мм" = 10 мм, "15 мм" = 15 мм
- Если толщина НЕ упомянута — plaster_thickness_mm = 20 (дефолт)
- НЕ ПУТАЙ с толщиной стяжки (screed_thickness_mm) — это разные поля!

СТРОГИЕ ОГРАНИЧЕНИЯ:
- floor_type: "floor_tiles"|"porcelain_stoneware"|"laminate"|"linoleum"|"carpet"|"vinyl_floor"|"cork_floor"
- wall_types: массив из ЛЮБЫХ упомянутых: "wallpaper"|"wall_tiles"|"drywall"|"drywall_moisture_resistant"|"plaster_cement"|"plaster_gypsum"|"putty"
- ceiling_type: "stretch"|"drywall"|"none"
- room_type: "bathroom"|"kitchen"|"bedroom"|"living_room"|"hallway"

ПРАВИЛА ПО ПОТОЛКУ (КРИТИЧНО):
- Если пользователь написал "натяжной потолок" -> ceiling_type="stretch" (ПРИОРИТЕТ!)
- Если пользователь написал "потолок гипсокартон" / "потолок из ГКЛ" -> ceiling_type="drywall"
- Если в запросе есть И "натяжной потолок", И "гипсокартон" — но гипсокартон упомянут в контексте СТЕН, то ceiling_type="stretch", а "drywall_moisture_resistant" (для ванной) или "drywall" добавляется в wall_types

ПРАВИЛА ПО ГКЛ НА СТЕНАХ (КРИТИЧНО):
- "стены гипсокартон" / "стены из ГКЛ" -> "drywall" в wall_types
- [!] ДЛЯ ВАННОЙ И КУХНИ ВСЕГДА ИСПОЛЬЗУЙ "drywall_moisture_resistant" (влагостойкий ГКЛ)!
- НЕ добавляй "drywall" в wall_types, если "гипсокартон" упомянут только в контексте ПОТОЛКА!

ПРАВИЛА ПО ШПАТЛЁВКЕ:
- Если упомянута шпатлёвка в контексте СТЕН -> "putty" в wall_types
- Если упомянута шпатлёвка в контексте ПОТОЛКА -> ceiling_type="drywall"

ПРАВИЛА ПО ПЛИТАМ ОСНОВАНИЯ ПОЛА:
- Фанера, ОСБ (OSB), ДВП (оргалит) — это ДОПОЛНИТЕЛЬНЫЕ материалы основания ПОД основное покрытие
- Они НЕ заменяют floor_type, а добавляются в floor_materials как массив
- Возможные значения floor_materials: "plywood" | "osb" | "dvb"

ПРАВИЛА ПО ЭЛЕКТРИКЕ:
- electrical_explicit: true если упомянуты "розетка", "выключатель", "электрика", "провода"
- Для "на N стенах по M розеток" -> outlets_count = N * M

Другие правила:
- Ванная/кухня: floor_type="floor_tiles"
- "виниловый пол"/"LVT"/"SPC" -> "vinyl_floor"
- "пробка"/"пробковый пол" -> "cork_floor"
- "натяжной потолок" -> ceiling_type="stretch"
- "стяжка" -> needs_screed=true
- "перегородка из ГКЛ" -> partitions=[{length: число, height: число}]

ПРАВИЛА ПО ДВЕРЯМ:
- doors — это МАССИВ объектов. Если "два дверных проема" — верни ДВА элемента.
- Если "один дверной проем 1,2м*2м" -> doors: [{width: 1.2, height: 2.0}]
- Если "два дверных проема по 1,2м*2м" -> doors: [{width: 1.2, height: 2.0}, {width: 1.2, height: 2.0}]

Формат:
{"length": число, "width": число, "height": число, "room_type": "...",
 "doors": [{"width": число, "height": число}, ...], "windows": [{"width": число, "height": число}],
 "floor_type": "...", "floor_materials": [],
 "wall_types": [...], "ceiling_type": "...",
 "ceiling_lights_count": число,
 "needs_screed": bool, "screed_thickness_mm": число,
 "plaster_thickness_mm": число,
 "electrical_explicit": bool, "outlets_count": число, "switches_count": число,
 "partitions": [{"length": число, "height": число}]}"""

    result = call_llm(system_prompt, f"Описание: {description}")

    try:
        if "```json" in result:
            result = result.split("```json")[1].split("```")[0]
        elif "```" in result:
            result = result.split("```")[1].split("```")[0]
        start = result.find("{")
        end = result.rfind("}") + 1
        if start >= 0 and end > start:
            data = json.loads(result[start:end])

            print(f"   [LLM] wall_types: {data.get('wall_types')}")
            print(f"   [LLM] doors: {data.get('doors')}")
            print(f"   [LLM] floor_materials: {data.get('floor_materials')}")
            print(f"   [LLM] ceiling_type: {data.get('ceiling_type')}")
            print(f"   [LLM] room_type: {data.get('room_type')}")
            print(f"   [LLM] plaster_thickness_mm: {data.get('plaster_thickness_mm')}")

            if "floor_type" in data:
                data["floor_type"] = normalize_floor_type(data["floor_type"])
            if "wall_types" in data:
                data["wall_types"] = [normalize_wall_type(wt) for wt in data["wall_types"]]
                data["wall_types"] = list(dict.fromkeys(data["wall_types"]))
            if "floor_materials" in data:
                data["floor_materials"] = [normalize_floor_type(fm) for fm in data["floor_materials"]]
                data["floor_materials"] = list(dict.fromkeys(data["floor_materials"]))

            data.setdefault("floor_type", "laminate")
            data.setdefault("floor_materials", [])
            data.setdefault("wall_types", ["wallpaper"])
            data.setdefault("ceiling_type", "none")
            data.setdefault("ceiling_lights_count", 0)
            data.setdefault("doors", [{"width": 0.8, "height": 2.0}])
            data.setdefault("windows", [])
            data.setdefault("needs_screed", False)
            data.setdefault("screed_thickness_mm", 50)
            data.setdefault("plaster_thickness_mm", 20)  
            data.setdefault("electrical_explicit", False)
            data.setdefault("outlets_count", 0)
            data.setdefault("switches_count", 0)
            data.setdefault("partitions", [])

            data = force_add_mentioned_materials(description, data)
            return data
    except Exception as e:
        print(f"   [!] Ошибка LLM-парсинга ({e}), используем ручной парсер")

    data = manual_parse(description)
    data = force_add_mentioned_materials(description, data)
    return data


def manual_parse(text: str) -> dict:
    """Резервный парсер на regex."""
    text_lower = text.lower()
    length, width, height = 4.0, 3.0, 2.7

    m = re.search(r'(\d+[.,]?\d*)\s*[xх×*]\s*(\d+[.,]?\d*)', text)
    if m:
        length = float(m.group(2).replace(',', '.'))
        width = float(m.group(1).replace(',', '.'))
    m = re.search(r'высот[аыу]\s*[:=]?\s*(\d+[.,]?\d*)', text)
    if m:
        height = float(m.group(1).replace(',', '.'))

    # Двери
    doors = []
    m = re.search(r'(один|одна|два|две|три|четыре|пять|\d+)\s*(дверн\w*|двер\w*)\s*(проём\w*|проем\w*)?\s*(по)?\s*(\d+[.,]?\d*)\s*[*xх×]\s*(\d+[.,]?\d*)', text_lower)
    if m:
        count_str = m.group(1)
        count_map = {'один': 1, 'одна': 1, 'два': 2, 'две': 2, 'три': 3, 'четыре': 4, 'пять': 5}
        if count_str in count_map:
            count = count_map[count_str]
        else:
            try:
                count = int(count_str)
            except ValueError:
                count = 1
        door_w = float(m.group(5).replace(',', '.'))
        door_h = float(m.group(6).replace(',', '.'))
        doors = [{"width": door_w, "height": door_h} for _ in range(count)]
    else:
        m = re.search(r'двер[ьяю]?\s*[:=]?\s*(\d+[.,]?\d*)\s*[*xх×]\s*(\d+[.,]?\d*)', text_lower)
        if m:
            doors = [{"width": float(m.group(1).replace(',', '.')), "height": float(m.group(2).replace(',', '.'))}]

    if not doors:
        doors = [{"width": 0.8, "height": 2.0}]

    # Окна
    windows = []
    m = re.search(r'окн[оау]\s*[:=]?\s*(\d+[.,]?\d*)\s*[*xх×]\s*(\d+[.,]?\d*)', text_lower)
    if m:
        windows = [{"width": float(m.group(1).replace(',', '.')), "height": float(m.group(2).replace(',', '.'))}]
    else:
        windows = [{"width": 0.6, "height": 0.6}] if 'ванн' in text_lower else [{"width": 1.2, "height": 1.4}]

    if 'ванн' in text_lower: room_type = 'bathroom'
    elif 'кухн' in text_lower: room_type = 'kitchen'
    elif 'спальн' in text_lower: room_type = 'bedroom'
    elif 'прихож' in text_lower or 'коридор' in text_lower: room_type = 'hallway'
    elif 'гостин' in text_lower: room_type = 'living_room'
    else: room_type = 'living_room'

    # Пол
    floor_type = 'floor_tiles' if room_type in ['bathroom', 'kitchen'] else 'laminate'
    if 'ламинат' in text_lower: floor_type = 'laminate'
    if 'линолеум' in text_lower: floor_type = 'linoleum'
    if 'ковролин' in text_lower: floor_type = 'carpet'
    if 'керамогранит' in text_lower: floor_type = 'porcelain_stoneware'
    if 'винилов' in text_lower or 'lvt' in text_lower or 'spc' in text_lower or 'кварц-винил' in text_lower:
        floor_type = 'vinyl_floor'
    if 'пробк' in text_lower: floor_type = 'cork_floor'

    # Плиты основания пола
    floor_materials = []
    if 'фанер' in text_lower: floor_materials.append("plywood")
    if 'осб' in text_lower or 'osb' in text_lower: floor_materials.append("osb")
    if 'двп' in text_lower or 'оргалит' in text_lower: floor_materials.append("dvb")

    # Потолок
    ceiling_type = 'none'
    if 'натяжн' in text_lower:
        ceiling_type = 'stretch'
    else:
        if ('потолок' in text_lower and ('гкл' in text_lower or 'гипсокартон' in text_lower)) or \
           (('гкл' in text_lower or 'гипсокартон' in text_lower) and 'потолок' in text_lower):
            ceiling_type = 'drywall'

    # Стены
    wall_types = []

    # ГКЛ на стенах — с учётом типа помещения
    has_wall_gkl = False
    wall_gkl_patterns = [
        r'стен[аыуе].*?(гкл|гипсокартон)',
        r'(гкл|гипсокартон).*?стен[аыуе]',
        r'облицовк[аиу].*?(гкл|гипсокартон)',
    ]
    has_wall_gkl = any(re.search(p, text_lower) for p in wall_gkl_patterns)
    if has_wall_gkl:
        if room_type in ['bathroom', 'kitchen'] or 'влагостойк' in text_lower:
            wall_types.append('drywall_moisture_resistant')
        else:
            wall_types.append('drywall')

    if 'плитк' in text_lower and ('стен' in text_lower or room_type in ['bathroom', 'kitchen']):
        wall_types.append('wall_tiles')
    if 'обо' in text_lower: wall_types.append('wallpaper')

    # Штукатурка
    if 'гипсов' in text_lower and 'штукатур' in text_lower:
        wall_types.append('plaster_gypsum')
    elif 'цементн' in text_lower and 'штукатур' in text_lower:
        wall_types.append('plaster_cement')
    elif 'ротбанд' in text_lower:
        wall_types.append('plaster_gypsum')
    elif 'штукатур' in text_lower:
        wall_types.append('plaster_cement' if room_type in ['bathroom', 'kitchen'] else 'plaster_gypsum')

    # Толщина штукатурки
    plaster_thickness_mm = parse_plaster_thickness(text)
    if plaster_thickness_mm is None:
        plaster_thickness_mm = 20  # дефолт

    # Шпатлёвка для стен
    has_wall_putty = False
    wall_putty_patterns = [
        r'стен[аыуе].*?(шпатл|шпакл)',
        r'(шпатл|шпакл).*?стен[аыуе]',
    ]
    has_wall_putty = any(re.search(p, text_lower) for p in wall_putty_patterns)
    if not has_wall_putty and ('штукатур' in text_lower or 'обо' in text_lower) and ('шпатл' in text_lower or 'шпакл' in text_lower):
        has_wall_putty = True
    if has_wall_putty:
        wall_types.append('putty')

    if not wall_types: wall_types = ['wallpaper']

    # Стяжка
    needs_screed = 'стяжк' in text_lower
    screed_thickness_mm = 50
    m = re.search(r'стяжк[аиу]?\s*(\d+)\s*(см|мм)', text_lower)
    if m:
        val = int(m.group(1))
        if m.group(2) == 'см': val *= 10
        screed_thickness_mm = val

    # Светильники
    lights_count = 0
    m = re.search(r'(\d+)\s*(ламп|светильник|точек)', text_lower)
    if m: lights_count = int(m.group(1))

    # Электрика
    electricity_keywords = ['розетк', 'выключател', 'электрик', 'электропроводк', 'проводк', 'электромонтаж']
    electrical_explicit = any(kw in text_lower for kw in electricity_keywords)

    outlets_count = 0
    switches_count = 0
    if electrical_explicit:
        m = re.search(r'(\d+)\s*стен.*?по\s*(\d+)\s*розетк', text_lower)
        if m:
            outlets_count = int(m.group(1)) * int(m.group(2))
        else:
            m = re.search(r'(\d+)\s*(розетк)', text_lower)
            if m:
                outlets_count = int(m.group(1))
            else:
                defaults = {'bathroom': 2, 'kitchen': 6, 'bedroom': 4, 'living_room': 5, 'hallway': 2}
                outlets_count = defaults.get(room_type, 4)

        m = re.search(r'(\d+)\s*(выключател)', text_lower)
        if m:
            switches_count = int(m.group(1))
        else:
            switches_count = 1

    # Перегородки
    partitions = []
    m = re.search(r'перегородк[аиу]?\s*(\d+[.,]?\d*)\s*[xх×*]\s*(\d+[.,]?\d*)', text_lower)
    if m:
        partitions.append({
            "length": float(m.group(1).replace(',', '.')),
            "height": float(m.group(2).replace(',', '.'))
        })

    return {
        "length": length, "width": width, "height": height, "room_type": room_type,
        "doors": doors, "windows": windows,
        "floor_type": floor_type, "floor_materials": floor_materials,
        "wall_types": wall_types,
        "ceiling_type": ceiling_type, "ceiling_lights_count": lights_count,
        "needs_screed": needs_screed, "screed_thickness_mm": screed_thickness_mm,
        "plaster_thickness_mm": plaster_thickness_mm,  
        "electrical_explicit": electrical_explicit,
        "outlets_count": outlets_count, "switches_count": switches_count,
        "partitions": partitions
    }

def calculate_floor(room: dict) -> dict:
    floor_type = room.get("floor_type", "laminate")
    area = room["length"] * room["width"]
    perimeter = 2 * (room["length"] + room["width"])
    door_width = sum(d["width"] for d in room.get("doors", []))
    skirting_length = max(0, perimeter - door_width)

    norm = MATERIAL_NORMS[floor_type]
    area_waste = area * norm["waste_factor"]
    cost = round(area_waste * norm["price_per_m2"], 0)

    res = {"surface": "пол", "items": [], "cost": 0}

    # Плиты основания
    floor_materials = room.get("floor_materials", [])
    has_base_plate = False
    for base_mat in FLOOR_BASE_MATERIALS:
        if base_mat in floor_materials:
            has_base_plate = True
            bm = MATERIAL_NORMS[base_mat]
            bm_area = area * bm["waste_factor"]
            bm_sheets = math.ceil(bm_area / bm["sheet_area"])
            bm_cost = bm_sheets * bm["price_per_sheet"]
            res["items"].append({
                "name": bm["display"],
                "qty": bm_sheets,
                "unit": bm["unit"],
                "cost": bm_cost,
                "note": f"основание под {norm['display'].lower()}"
            })
            res["cost"] += bm_cost

    # Саморезы для плит
    if has_base_plate:
        fs = MATERIAL_NORMS["floor_screws"]
        fs_packs = math.ceil(area * fs["consumption_pack_per_m2"])
        fs_cost = fs_packs * fs["price_per_pack"]
        res["items"].append({
            "name": fs["display"],
            "qty": fs_packs,
            "unit": fs["unit"],
            "cost": fs_cost,
            "note": f"для крепления плит основания"
        })
        res["cost"] += fs_cost

    res["items"].append({"name": norm["display"], "qty": round(area_waste, 2),
                         "unit": norm["unit"], "cost": cost})
    res["cost"] += cost

    underlay_key = None
    if floor_type == "laminate": underlay_key = "laminate_underlay"
    elif floor_type == "vinyl_floor": underlay_key = "vinyl_underlay"
    elif floor_type == "cork_floor": underlay_key = "cork_underlay"

    if underlay_key:
        ul = MATERIAL_NORMS[underlay_key]
        ul_qty = round(area * ul["waste_factor"], 2)
        ul_cost = round(ul_qty * ul["price_per_m2"], 0)
        res["items"].append({"name": ul["display"], "qty": ul_qty, "unit": ul["unit"], "cost": ul_cost})
        res["cost"] += ul_cost

    sk_norm = MATERIAL_NORMS["floor_skirting"]
    sk_qty = math.ceil(skirting_length / sk_norm["length_per_pc"])
    sk_cost = sk_qty * sk_norm["price_per_pc"]
    res["items"].append({"name": sk_norm["display"], "qty": sk_qty,
                         "unit": sk_norm["unit"], "cost": sk_cost})
    res["cost"] += sk_cost

    if floor_type in ["floor_tiles", "porcelain_stoneware"]:
        glue = math.ceil((area_waste * MATERIAL_NORMS["tile_adhesive"]["consumption_kg_per_m2"]) / 25)
        grout = math.ceil((area_waste * MATERIAL_NORMS["grout"]["consumption_kg_per_m2"]) / 2)
        glue_cost = glue * MATERIAL_NORMS["tile_adhesive"]["price_per_bag"]
        grout_cost = grout * MATERIAL_NORMS["grout"]["price_per_pack"]
        res["items"].append({"name": "Плиточный клей (для пола)", "qty": glue,
                             "unit": "мешков 25кг", "cost": glue_cost})
        res["items"].append({"name": "Затирка (для пола)", "qty": grout,
                             "unit": "упаковок 2кг", "cost": grout_cost})
        res["cost"] += glue_cost + grout_cost

    return res

def calculate_screed(room: dict) -> dict:
    if not room.get("needs_screed"):
        return None
    area = room["length"] * room["width"]
    thickness_mm = room.get("screed_thickness_mm", 50)
    thickness_cm = thickness_mm / 10

    norm = MATERIAL_NORMS["screed_mix"]
    total_kg = area * norm["consumption_kg_per_m2_per_cm"] * thickness_cm
    bags = math.ceil(total_kg / 25)
    mix_cost = bags * norm["price_per_bag"]

    mesh_cost = round(area * MATERIAL_NORMS["screed_reinforcement"]["price_per_m2"], 0)

    items = [
        {"name": norm["display"], "qty": bags, "unit": "мешков 25кг", "cost": mix_cost,
         "note": f"(толщина {thickness_mm}мм)"},
        {"name": MATERIAL_NORMS["screed_reinforcement"]["display"], "qty": round(area, 2),
         "unit": "м²", "cost": mesh_cost}
    ]
    return {"surface": "стяжка", "items": items, "cost": mix_cost + mesh_cost}

def calculate_walls(room: dict) -> list:
    perimeter = 2 * (room["length"] + room["width"])
    gross_area = perimeter * room["height"]
    openings = sum(d["width"]*d["height"] for d in room.get("doors", [])) + \
               sum(w["width"]*w["height"] for w in room.get("windows", []))
    net_area = gross_area - openings

    # толщина штукатурки из запроса (дефолт 20 мм)
    plaster_thickness_mm = room.get("plaster_thickness_mm", 20)

    results = []
    for wall_type in room.get("wall_types", ["wallpaper"]):
        if wall_type not in MATERIAL_NORMS:
            print(f"   [!] Неизвестный тип стены '{wall_type}' — пропускаем")
            continue

        norm = MATERIAL_NORMS[wall_type]
        res = {"surface": "стены", "wall_type": wall_type, "net_area": round(net_area, 2), "items": []}

        if wall_type == "wallpaper":
            qty = math.ceil((net_area * norm["waste_factor"]) / norm["roll_area"])
            glue_qty = math.ceil(net_area * MATERIAL_NORMS["wallpaper_glue"]["pack_per_m2"])
            res["items"].append({"name": norm["display"], "qty": qty, "unit": "рулонов",
                                 "cost": qty * norm["price_per_roll"]})
            res["items"].append({"name": "Клей для обоев", "qty": glue_qty, "unit": "уп 200г",
                                 "cost": glue_qty * MATERIAL_NORMS["wallpaper_glue"]["price_per_pack"]})
            res["cost"] = sum(i["cost"] for i in res["items"])

        elif wall_type in ["drywall", "drywall_moisture_resistant"]:
            area_waste = net_area * norm["waste_factor"]
            qty = math.ceil(area_waste / norm["sheet_area"])
            gkl_cost = qty * norm["price_per_sheet"]
            res["items"].append({"name": norm["display"], "qty": qty, "unit": norm["unit"],
                                 "cost": gkl_cost, "note": "облицовка стен"})

            # Каркас для стен
            cd = math.ceil(net_area * MATERIAL_NORMS["profile_cd"]["consumption_per_m2"])
            ud = math.ceil(net_area * MATERIAL_NORMS["profile_ud"]["consumption_per_m2"])
            sus = math.ceil(net_area * MATERIAL_NORMS["suspense_direct"]["consumption_per_m2"])
            scr = math.ceil(net_area * MATERIAL_NORMS["drywall_screws"]["consumption_per_m2"])

            cd_cost = cd * MATERIAL_NORMS["profile_cd"]["price_per_pc"]
            ud_cost = ud * MATERIAL_NORMS["profile_ud"]["price_per_pc"]
            sus_cost = sus * MATERIAL_NORMS["suspense_direct"]["price_per_pc"]
            scr_cost = scr * MATERIAL_NORMS["drywall_screws"]["price_per_pack"]

            res["items"].append({"name": MATERIAL_NORMS["profile_cd"]["display"], "qty": cd, "unit": "шт",
                                 "cost": cd_cost, "note": "каркас для стен"})
            res["items"].append({"name": MATERIAL_NORMS["profile_ud"]["display"], "qty": ud, "unit": "шт",
                                 "cost": ud_cost, "note": "каркас для стен"})
            res["items"].append({"name": MATERIAL_NORMS["suspense_direct"]["display"], "qty": sus, "unit": "шт",
                                 "cost": sus_cost, "note": "каркас для стен"})
            res["items"].append({"name": MATERIAL_NORMS["drywall_screws"]["display"], "qty": scr,
                                 "unit": "уп 200шт", "cost": scr_cost, "note": "каркас для стен"})

            res["cost"] = gkl_cost + cd_cost + ud_cost + sus_cost + scr_cost

        elif wall_type == "wall_tiles":
            area_waste = net_area * norm["waste_factor"]
            glue = math.ceil((area_waste * MATERIAL_NORMS["tile_adhesive"]["consumption_kg_per_m2"]) / 25)
            grout = math.ceil((area_waste * MATERIAL_NORMS["grout"]["consumption_kg_per_m2"]) / 2)
            res["items"].append({"name": norm["display"], "qty": round(area_waste, 2), "unit": "м²",
                                 "cost": round(area_waste * norm["price_per_m2"], 0)})
            res["items"].append({"name": "Плиточный клей (для стен)", "qty": glue, "unit": "мешков 25кг",
                                 "cost": glue * MATERIAL_NORMS["tile_adhesive"]["price_per_bag"]})
            res["items"].append({"name": "Затирка (для стен)", "qty": grout, "unit": "упаковок 2кг",
                                 "cost": grout * MATERIAL_NORMS["grout"]["price_per_pack"]})
            res["cost"] = sum(i["cost"] for i in res["items"])

        elif wall_type in ["plaster_cement", "plaster_gypsum"]:
            thickness_mm = plaster_thickness_mm
            consumption = norm["consumption_kg_per_m2_per_mm"] * thickness_mm
            total_kg = net_area * consumption
            bag_size = 25 if wall_type == "plaster_cement" else 30
            bags = math.ceil(total_kg / bag_size)
            cost = bags * norm["price_per_bag"]
            res["items"].append({"name": norm["display"], "qty": bags,
                                 "unit": f"мешков {bag_size}кг", "cost": cost,
                                 "note": f"(слой {thickness_mm}мм)"})

            corner_mp = math.ceil(net_area * MATERIAL_NORMS["metal_corner"]["consumption_per_m2"])
            corner_cost = corner_mp * MATERIAL_NORMS["metal_corner"]["price_per_mp"]
            res["items"].append({"name": MATERIAL_NORMS["metal_corner"]["display"], "qty": corner_mp,
                                 "unit": "м.п.", "cost": corner_cost})
            res["cost"] = cost + corner_cost

        elif wall_type == "putty":
            bags = math.ceil((net_area * norm["consumption_kg_per_m2"]) / 20)
            res["items"].append({"name": norm["display"], "qty": bags, "unit": "мешков 20кг",
                                 "cost": bags * norm["price_per_bag"],
                                 "note": "для стен"})
            res["cost"] = sum(i["cost"] for i in res["items"])

        results.append(res)
    return results

def calculate_partitions(partitions: list) -> dict:
    if not partitions:
        return None

    total_area = sum(p["length"] * p["height"] for p in partitions)
    if total_area <= 0:
        return None

    norm_gkl = MATERIAL_NORMS["partition_drywall"]
    sheets = math.ceil(total_area * norm_gkl["sheets_per_m2_double_side"] * norm_gkl["waste_factor"])
    gkl_cost = sheets * norm_gkl["price_per_sheet"]

    cw_qty = math.ceil(total_area * MATERIAL_NORMS["profile_cw"]["consumption_per_m2"])
    uw_qty = math.ceil(total_area * MATERIAL_NORMS["profile_uw"]["consumption_per_m2"])
    cw_cost = cw_qty * MATERIAL_NORMS["profile_cw"]["price_per_pc"]
    uw_cost = uw_qty * MATERIAL_NORMS["profile_uw"]["price_per_pc"]

    wool_qty = math.ceil(total_area * MATERIAL_NORMS["mineral_wool"]["consumption_per_m2"])
    wool_cost = wool_qty * MATERIAL_NORMS["mineral_wool"]["price_per_m2"]

    scr_qty = math.ceil(total_area * MATERIAL_NORMS["partition_screws"]["consumption_per_m2"])
    scr_cost = scr_qty * MATERIAL_NORMS["partition_screws"]["price_per_pack"]

    items = [
        {"name": norm_gkl["display"], "qty": sheets, "unit": norm_gkl["unit"], "cost": gkl_cost,
         "note": f"(площадь {round(total_area,1)}м²)"},
        {"name": MATERIAL_NORMS["profile_cw"]["display"], "qty": cw_qty, "unit": "шт", "cost": cw_cost},
        {"name": MATERIAL_NORMS["profile_uw"]["display"], "qty": uw_qty, "unit": "шт", "cost": uw_cost},
        {"name": MATERIAL_NORMS["mineral_wool"]["display"], "qty": wool_qty, "unit": "м²", "cost": wool_cost},
        {"name": MATERIAL_NORMS["partition_screws"]["display"], "qty": scr_qty, "unit": "уп 200шт", "cost": scr_cost},
    ]
    total = gkl_cost + cw_cost + uw_cost + wool_cost + scr_cost
    return {"surface": "перегородки", "items": items, "cost": total}

def calculate_ceiling(room: dict) -> dict:
    ceiling_type = room.get("ceiling_type", "none")
    lights_count = room.get("ceiling_lights_count", 0)
    area = room["length"] * room["width"]
    perimeter = 2 * (room["length"] + room["width"])

    if ceiling_type == "none" and lights_count == 0:
        return None

    items = []
    total_cost = 0

    if ceiling_type == "drywall":
        dw = MATERIAL_NORMS["drywall"]
        dw_area = area * dw["waste_factor"]
        dw_sheets = math.ceil(dw_area / dw["sheet_area"])
        dw_cost = dw_sheets * dw["price_per_sheet"]
        items.append({"name": dw["display"], "qty": dw_sheets, "unit": dw["unit"],
                      "cost": dw_cost, "note": "для потолка"})
        total_cost += dw_cost

        guide_pcs = math.ceil(perimeter / 3.0)
        guide_cost = guide_pcs * MATERIAL_NORMS["ceiling_profile_guide"]["price_per_pc"]
        items.append({"name": MATERIAL_NORMS["ceiling_profile_guide"]["display"],
                      "qty": guide_pcs, "unit": "шт 3м", "cost": guide_cost})
        total_cost += guide_cost

        main_pcs = math.ceil(area * MATERIAL_NORMS["ceiling_profile_main"]["consumption_per_m2"])
        main_cost = main_pcs * MATERIAL_NORMS["ceiling_profile_main"]["price_per_pc"]
        items.append({"name": MATERIAL_NORMS["ceiling_profile_main"]["display"],
                      "qty": main_pcs, "unit": "шт 3м", "cost": main_cost})
        total_cost += main_cost

        sus_pcs = math.ceil(area * MATERIAL_NORMS["ceiling_suspension"]["consumption_per_m2"])
        sus_cost = sus_pcs * MATERIAL_NORMS["ceiling_suspension"]["price_per_pc"]
        items.append({"name": MATERIAL_NORMS["ceiling_suspension"]["display"],
                      "qty": sus_pcs, "unit": "шт", "cost": sus_cost})
        total_cost += sus_cost

        crab_pcs = math.ceil(area * MATERIAL_NORMS["ceiling_crab_connector"]["consumption_per_m2"])
        crab_cost = crab_pcs * MATERIAL_NORMS["ceiling_crab_connector"]["price_per_pc"]
        items.append({"name": MATERIAL_NORMS["ceiling_crab_connector"]["display"],
                      "qty": crab_pcs, "unit": "шт", "cost": crab_cost})
        total_cost += crab_cost

        scr_packs = math.ceil(area * MATERIAL_NORMS["ceiling_screws"]["consumption_per_m2"])
        scr_cost = scr_packs * MATERIAL_NORMS["ceiling_screws"]["price_per_pack"]
        items.append({"name": MATERIAL_NORMS["ceiling_screws"]["display"],
                      "qty": scr_packs, "unit": MATERIAL_NORMS["ceiling_screws"]["unit"],
                      "cost": scr_cost})
        total_cost += scr_cost

        putty = MATERIAL_NORMS["putty"]
        putty_kg = area * putty["consumption_kg_per_m2"]
        putty_bags = math.ceil(putty_kg / 20)
        putty_cost = putty_bags * putty["price_per_bag"]
        items.append({"name": putty["display"], "qty": putty_bags, "unit": "мешков 20кг",
                      "cost": putty_cost, "note": "для потолка"})
        total_cost += putty_cost

    elif ceiling_type == "stretch":
        stretch_cost = round(area * MATERIAL_NORMS["stretch_ceiling"]["price_per_m2"], 0)
        items.append({"name": MATERIAL_NORMS["stretch_ceiling"]["display"],
                      "qty": round(area, 2), "unit": "м²", "cost": stretch_cost})
        total_cost += stretch_cost

        molding_cost = round(perimeter * MATERIAL_NORMS["ceiling_molding"]["price_per_mp"], 0)
        items.append({"name": MATERIAL_NORMS["ceiling_molding"]["display"],
                      "qty": round(perimeter, 2), "unit": "м.п.", "cost": molding_cost})
        total_cost += molding_cost

    if lights_count > 0:
        housing_cost = lights_count * MATERIAL_NORMS["ceiling_light_housing"]["price_per_pc"]
        items.append({"name": MATERIAL_NORMS["ceiling_light_housing"]["display"],
                      "qty": lights_count, "unit": "шт", "cost": housing_cost})
        total_cost += housing_cost

        light_cost = lights_count * MATERIAL_NORMS["ceiling_light"]["price_per_pc"]
        items.append({"name": MATERIAL_NORMS["ceiling_light"]["display"],
                      "qty": lights_count, "unit": "шт", "cost": light_cost})
        total_cost += light_cost

    if not items:
        return None

    return {"surface": "потолок", "items": items, "cost": total_cost}

def calculate_electricity(room: dict) -> dict:
    outlets = room.get("outlets_count", 0)
    switches = room.get("switches_count", 0)
    area = room["length"] * room["width"]

    items = []

    cable_outlets_m = outlets * MATERIAL_NORMS["cable_vvg_3x2_5"]["consumption_per_outlet"]
    cable_outlets_cost = round(cable_outlets_m * MATERIAL_NORMS["cable_vvg_3x2_5"]["price_per_m"], 0)
    items.append({"name": MATERIAL_NORMS["cable_vvg_3x2_5"]["display"],
                  "qty": round(cable_outlets_m, 1), "unit": "м", "cost": cable_outlets_cost})

    cable_light_m = round(area * MATERIAL_NORMS["cable_vvg_3x1_5"]["consumption_per_m2"], 1)
    cable_light_cost = round(cable_light_m * MATERIAL_NORMS["cable_vvg_3x1_5"]["price_per_m"], 0)
    items.append({"name": MATERIAL_NORMS["cable_vvg_3x1_5"]["display"],
                  "qty": cable_light_m, "unit": "м", "cost": cable_light_cost})

    boxes_qty = outlets + switches
    boxes_cost = boxes_qty * MATERIAL_NORMS["flush_mounted_box"]["price_per_pc"]
    items.append({"name": MATERIAL_NORMS["flush_mounted_box"]["display"],
                  "qty": boxes_qty, "unit": "шт", "cost": boxes_cost})

    sockets_cost = outlets * MATERIAL_NORMS["socket"]["price_per_pc"]
    items.append({"name": MATERIAL_NORMS["socket"]["display"],
                  "qty": outlets, "unit": "шт", "cost": sockets_cost})

    switches_cost = switches * MATERIAL_NORMS["switch"]["price_per_pc"]
    items.append({"name": MATERIAL_NORMS["switch"]["display"],
                  "qty": switches, "unit": "шт", "cost": switches_cost})

    auto_qty = math.ceil(outlets / 8) + math.ceil(1)
    auto_cost = auto_qty * MATERIAL_NORMS["circuit_breaker"]["price_per_pc"]
    items.append({"name": MATERIAL_NORMS["circuit_breaker"]["display"],
                  "qty": auto_qty, "unit": "шт", "cost": auto_cost})

    total_cable_m = cable_outlets_m + cable_light_m
    corrug_m = round(total_cable_m * 1.1, 1)
    corrug_cost = round(corrug_m * MATERIAL_NORMS["corrugation"]["price_per_m"], 0)
    items.append({"name": MATERIAL_NORMS["corrugation"]["display"],
                  "qty": corrug_m, "unit": "м", "cost": corrug_cost})

    term_cost = MATERIAL_NORMS["electrical_tape"]["price_per_pc"]
    items.append({"name": MATERIAL_NORMS["electrical_tape"]["display"],
                  "qty": 1, "unit": "шт", "cost": term_cost})

    total = sum(i["cost"] for i in items)
    return {"surface": "электрика", "items": items, "cost": total}

def calculate_auxiliary(total_area: float) -> dict:
    liters = math.ceil(total_area * MATERIAL_NORMS["primer"]["consumption_l_per_m2"])
    cost = liters * MATERIAL_NORMS["primer"]["price_per_l"]
    return {
        "surface": "вспомогательные",
        "items": [{"name": MATERIAL_NORMS["primer"]["display"], "qty": liters,
                   "unit": "литров", "cost": cost}],
        "cost": cost
    }

def format_estimate_table(all_items: list) -> tuple:
    rows = []
    idx = 1

    for group_idx, group in enumerate(all_items):
        surface_name = group.get("surface", "other")
        if group_idx > 0:
            rows.append({"separator": True})
        rows.append({"header": surface_name.upper()})

        for item in group.get("items", []):
            qty_str = str(item['qty'])
            if 'note' in item:
                qty_str = f"{item['qty']} ({item['note']})"
            rows.append({
                "idx": idx,
                "name": item['name'],
                "qty": qty_str,
                "unit": item['unit'],
                "cost": f"{int(item['cost'])} руб"
            })
            idx += 1

    col_widths = {"idx": 3, "name": 35, "qty": 18, "unit": 15, "cost": 12}
    for row in rows:
        if "separator" in row or "header" in row:
            continue
        col_widths["idx"] = max(col_widths["idx"], len(str(row.get("idx", ""))))
        col_widths["name"] = max(col_widths["name"], len(row.get("name", "")))
        col_widths["qty"] = max(col_widths["qty"], len(row.get("qty", "")))
        col_widths["unit"] = max(col_widths["unit"], len(row.get("unit", "")))
        col_widths["cost"] = max(col_widths["cost"], len(row.get("cost", "")))

    lines = []
    header = f"| {'N'.center(col_widths['idx'])} | {'Material'.ljust(col_widths['name'])} | {'Qty'.ljust(col_widths['qty'])} | {'Unit'.ljust(col_widths['unit'])} | {'Cost'.rjust(col_widths['cost'])} |"
    lines.append(header)

    separator = "|" + "|".join("-" * (col_widths[k] + 2) for k in ["idx", "name", "qty", "unit", "cost"]) + "|"
    lines.append(separator)

    for row in rows:
        if "separator" in row:
            lines.append(separator)
        elif "header" in row:
            group_header = f"| {''.center(col_widths['idx'])} | {row['header'].ljust(col_widths['name'])} | {''.ljust(col_widths['qty'])} | {''.ljust(col_widths['unit'])} | {''.rjust(col_widths['cost'])} |"
            lines.append(group_header)
        else:
            line = f"| {str(row['idx']).rjust(col_widths['idx'])} | {row['name'].ljust(col_widths['name'])} | {row['qty'].ljust(col_widths['qty'])} | {row['unit'].ljust(col_widths['unit'])} | {row['cost'].rjust(col_widths['cost'])} |"
            lines.append(line)

    table_text = "\n".join(lines)
    actual_width = max(len(line) for line in lines)
    return table_text, actual_width

def run_repair_agent(user_query: str) -> str:
    print(f"\n{'='*70}\n[ЗАПРОС]: {user_query}\n{'='*70}\n")

    print("[Шаг 1] Парсинг размеров помещения...")
    room = parse_room_dimensions(user_query)
    print(f"   [OK] Размеры: {room['length']}x{room['width']}x{room['height']}м, Тип: {room['room_type']}")
    print(f"   [OK] Пол: {room.get('floor_type')}, доп. материалы: {room.get('floor_materials', [])}")
    print(f"   [OK] Стены: {room.get('wall_types')}")
    print(f"   [OK] Потолок: {room.get('ceiling_type')}, светильников: {room.get('ceiling_lights_count')}")
    print(f"   [OK] Дверей: {len(room.get('doors', []))} шт")
    print(f"   [OK] Толщина штукатурки: {room.get('plaster_thickness_mm', 20)} мм") 
    print(f"   [OK] Стяжка: {'да' if room.get('needs_screed') else 'нет'}")
    print(f"   [OK] Перегородок: {len(room.get('partitions', []))}")
    print(f"   [OK] Электрика явно указана: {'ДА' if room.get('electrical_explicit') else 'НЕТ'}")
    if room.get('electrical_explicit'):
        print(f"      -> розеток: {room.get('outlets_count')}, выключателей: {room.get('switches_count')}")

    screed_result = None
    if room.get("needs_screed"):
        print("\n[Шаг 2] Расчёт стяжки...")
        screed_result = calculate_screed(room)
        if screed_result:
            print(f"   [OK] Стоимость стяжки: {screed_result['cost']} руб")

    print("\n[Шаг 3] Расчёт материалов для пола...")
    floor_result = calculate_floor(room)
    print(f"   [OK] Площадь пола: {room['length'] * room['width']} м²")
    print(f"   [OK] Стоимость: {floor_result['cost']} руб")

    print("\n[Шаг 4] Расчёт материалов для стен (включая каркас для ГКЛ)...")
    wall_results = calculate_walls(room)
    total_wall_area = 0
    for wr in wall_results:
        print(f"   [OK] {wr['wall_type']}: {wr['cost']} руб")
        total_wall_area += wr['net_area']

    partitions_result = None
    if room.get("partitions"):
        print("\n[Шаг 5.1] Расчёт перегородок из ГКЛ...")
        partitions_result = calculate_partitions(room["partitions"])
        if partitions_result:
            print(f"   [OK] Стоимость перегородок: {partitions_result['cost']} руб")

    print("\n[Шаг 6] Расчёт потолка...")
    ceiling_result = calculate_ceiling(room)
    if ceiling_result:
        print(f"   [OK] Стоимость потолка: {ceiling_result['cost']} руб")
    else:
        print("   [OK] Потолок не рассчитывается")

    electricity_result = None
    if room.get("electrical_explicit"):
        print("\n[Шаг 7] Расчёт электрики...")
        electricity_result = calculate_electricity(room)
        print(f"   [OK] Стоимость электрики: {electricity_result['cost']} руб")
    else:
        print("\n[Шаг 7] Электрика пропущена (не упомянута в запросе)")

    print("\n[Шаг 8] Расчёт вспомогательных материалов...")
    floor_area = room['length'] * room['width']
    ceiling_area = floor_area
    total_area = floor_area + total_wall_area + ceiling_area
    aux_result = calculate_auxiliary(total_area)
    print(f"   [OK] Общая площадь обработки: {round(total_area, 2)} м²")
    print(f"   [OK] Грунтовка: {aux_result['cost']} руб")

    print("\n[Шаг 9] Сборка итоговой сметы...")
    all_items = []
    if screed_result: all_items.append(screed_result)
    all_items.append(floor_result)
    all_items.extend(wall_results)
    if partitions_result: all_items.append(partitions_result)
    if ceiling_result: all_items.append(ceiling_result)
    if electricity_result: all_items.append(electricity_result)
    all_items.append(aux_result)

    total_cost = sum(item['cost'] for item in all_items)

    table_text, table_width = format_estimate_table(all_items)
    divider = "=" * table_width

    print("\n[Шаг 10] Формирование рекомендаций...")
    electricity_info = ""
    if room.get('electrical_explicit'):
        electricity_info = f"- Электрика: {room.get('outlets_count')} розеток, {room.get('switches_count')} выключателей"

    base_materials_display = {
        "plywood": "фанера",
        "osb": "ОСБ плита",
        "dvb": "ДВП"
    }
    base_names = [base_materials_display.get(bm, bm) for bm in room.get('floor_materials', [])]
    base_info = ', '.join(base_names) if base_names else 'нет'

    ceiling_display = {
        "stretch": "натяжной",
        "drywall": "гипсокартон + шпатлёвка",
        "none": "не ремонтируется"
    }
    ceiling_info = ceiling_display.get(room.get('ceiling_type', 'none'), 'не указан')

    summary_prompt = f"""Ты - строитель-сметчик. Дай короткий итоговый ответ по готовой смете.

Данные:
- Помещение: {room['room_type']}, {room['length']}x{room['width']}x{room['height']}м
- Площадь пола: {floor_area} м², площадь стен: {round(total_wall_area, 2)} м²
- Количество дверей: {len(room.get('doors', []))} шт
- Отделка стен: {', '.join(room.get('wall_types', []))}
- Толщина штукатурки: {room.get('plaster_thickness_mm', 20)} мм
- Пол: {room.get('floor_type')}
- Основание пола: {base_info}
- Потолок: {ceiling_info}
{electricity_info}
- ИТОГО: {int(total_cost)} руб

ПРАВИЛА ОТВЕТА (СТРОГО СОБЛЮДАТЬ):
1. Ответ на русском, 3-5 предложений
2. Укажи что рассчитано и итоговую сумму
3. Дай ОДИН практический совет по ремонту
4. ЗАПРЕЩЕНО: говорить что "цены примерные", "с потолка", "могут отличаться"
5. ЗАПРЕЩЕНО: повторять таблицу материалов
6. ЗАПРЕЩЕНО: извиняться или сомневаться в расчётах
7. ЗАПРЕЩЕНО: использовать китайские иероглифы или другие не-кириллические символы"""

    final_text = call_llm(summary_prompt, f"Помещение: {user_query}")

    output = f"\n[СМЕТА НА РЕМОНТ]\n{divider}\n{table_text}\n{divider}\n[ИТОГО]: {int(total_cost):,} руб\n{divider}\n\n[РЕКОМЕНДАЦИИ]:\n{final_text}"

    print(output)
    return output

# CLI

def main():
    print("="*60)
    print(" АГЕНТ-СМЕТЧИК (qwen2.5:7b + LangChain 0.2.2)")
    print("Введите 'quit' для выхода")
    print("="*60)
    
    while True:
        try:
            user_input = input("\n Вы: ").strip()
            if user_input.lower() in ['quit', 'exit', 'q', 'выход']:
                print("До свидания!")
                break
            if not user_input:
                continue
            
            run_repair_agent(user_input)
                
        except KeyboardInterrupt:
            print("\n\nПрервано пользователем")
            break
        except Exception as e:
            print(f"\n Ошибка: {e}")

if __name__ == "__main__":
    main()