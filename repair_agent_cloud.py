import os
import json
import math
import re
from langchain_community.chat_models.yandex import ChatYandexGPT
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage

MATERIAL_NORMS = {
    "laminate": {"unit": "м²", "waste_factor": 1.10, "price_per_m2": 800, "display": "Ламинат"},
    "floor_tiles": {"unit": "м²", "waste_factor": 1.15, "price_per_m2": 1200, "display": "Плитка напольная"},
    "wallpaper": {"unit": "рулон", "waste_factor": 1.05, "price_per_roll": 900, "roll_area": 5.3, "display": "Обои"},
    "plaster_gypsum": {"unit": "мешок 30кг", "consumption_kg_per_m2_per_mm": 8.5, "price_per_bag": 450, "display": "Штукатурка гипсовая"},
    "putty": {"unit": "мешок 20кг", "consumption_kg_per_m2": 1.2, "price_per_bag": 420, "display": "Шпатлёвка финишная"},
    "drywall": {"unit": "лист 3м²", "waste_factor": 1.10, "price_per_sheet": 550, "sheet_area": 3.0, "display": "ГКЛ обычный"},
    "stretch_ceiling": {"unit": "м²", "price_per_m2": 650, "display": "Натяжной потолок"},
    "primer": {"unit": "литр", "consumption_l_per_m2": 0.2, "price_per_l": 180, "display": "Грунтовка"},
}

# YANDEXGPT
FOLDER_ID = "*******************"  # ЗАМЕНИТЕ
API_KEY = "*********************"  # ЗАМЕНИТЕ

llm = ChatYandexGPT(
    model_uri=f"gpt://{FOLDER_ID}/yandexgpt/latest",
    api_key=API_KEY,
    temperature=0.0,
)

# TOOLS
@tool
def calculate_floor(room_json: str) -> str:
    """Рассчитать материалы для пола."""
    room = json.loads(room_json)
    area = room["length"] * room["width"]
    perimeter = 2 * (room["length"] + room["width"])
    door_width = sum(d["width"] for d in room.get("doors", []))
    
    f_type = room.get("floor_type", "laminate")
    norm = MATERIAL_NORMS.get(f_type, MATERIAL_NORMS["laminate"])
    
    area_waste = area * norm["waste_factor"]
    cost = round(area_waste * norm["price_per_m2"], 0)
    
    items = [{"name": norm["display"], "qty": round(area_waste, 2), "unit": norm["unit"], "cost": int(cost)}]
    
    skirting_length = max(0, perimeter - door_width)
    sk_qty = math.ceil(skirting_length / 2.5)
    items.append({"name": "Плинтус напольный (2.5м)", "qty": sk_qty, "unit": "шт", "cost": int(sk_qty * 150)})
    
    total = sum(i["cost"] for i in items)
    return json.dumps({"surface": "Пол", "items": items, "cost": int(total)}, ensure_ascii=False)

@tool
def calculate_walls(room_json: str) -> str:
    """Рассчитать материалы для стен."""
    room = json.loads(room_json)
    perimeter = 2 * (room["length"] + room["width"])
    gross_area = perimeter * room["height"]
    openings = sum(d["width"]*d["height"] for d in room.get("doors", [])) + sum(w["width"]*w["height"] for w in room.get("windows", []))
    net_area = max(1, gross_area - openings)
    thickness = room.get("plaster_thickness_mm", 20)
    
    items, total = [], 0
    for w_type in room.get("wall_types", ["wallpaper"]):
        norm = MATERIAL_NORMS.get(w_type)
        if not norm: continue
        
        if w_type == "wallpaper":
            qty = math.ceil((net_area * norm["waste_factor"]) / norm["roll_area"])
            items.append({"name": norm["display"], "qty": qty, "unit": "рулонов", "cost": int(qty * norm["price_per_roll"])})
            total += qty * norm["price_per_roll"]
        elif w_type == "plaster_gypsum":
            total_kg = net_area * norm["consumption_kg_per_m2_per_mm"] * thickness
            bags = math.ceil(total_kg / 30)
            cost = bags * norm["price_per_bag"]
            items.append({"name": norm["display"], "qty": bags, "unit": "мешков 30кг", "cost": int(cost)})
            total += cost
        elif w_type == "putty":
            bags = math.ceil((net_area * norm["consumption_kg_per_m2"]) / 20)
            cost = bags * norm["price_per_bag"]
            items.append({"name": norm["display"], "qty": bags, "unit": "мешков 20кг", "cost": int(cost)})
            total += cost

    return json.dumps({"surface": "Стены", "items": items, "cost": int(total)}, ensure_ascii=False)

@tool
def calculate_ceiling(room_json: str) -> str:
    """Рассчитать потолок."""
    room = json.loads(room_json)
    area = room["length"] * room["width"]
    perimeter = 2 * (room["length"] + room["width"])
    c_type = room.get("ceiling_type", "none")
    
    items, total = [], 0
    if c_type == "stretch":
        cost = round(area * MATERIAL_NORMS["stretch_ceiling"]["price_per_m2"], 0)
        items.append({"name": MATERIAL_NORMS["stretch_ceiling"]["display"], "qty": round(area, 2), "unit": "м²", "cost": int(cost)})
        total += cost
        items.append({"name": "Потолочный плинтус", "qty": round(perimeter, 2), "unit": "м.п.", "cost": int(round(perimeter * 120, 0))})
        total += round(perimeter * 120, 0)
        
    lights = room.get("ceiling_lights_count", 0)
    if lights > 0:
        items.append({"name": "Светильник с закладной", "qty": lights, "unit": "шт", "cost": int(lights * 1150)})
        total += lights * 1150

    return json.dumps({"surface": "Потолок", "items": items, "cost": int(total)}, ensure_ascii=False)

@tool
def calculate_auxiliary(total_area_m2: float) -> str:
    """Рассчитать грунтовку."""
    liters = math.ceil(total_area_m2 * MATERIAL_NORMS["primer"]["consumption_l_per_m2"])
    cost = liters * MATERIAL_NORMS["primer"]["price_per_l"]
    return json.dumps({"surface": "Вспомогательные", "items": [{"name": "Грунтовка", "qty": liters, "unit": "литров", "cost": int(cost)}], "cost": int(cost)}, ensure_ascii=False)

@tool
def sum_costs(costs_json: str) -> str:
    """Сложить массив чисел (стоимостей)."""
    try:
        return str(int(sum(json.loads(costs_json))))
    except:
        return "Ошибка: передайте корректный JSON-массив чисел"

TOOLS = [calculate_floor, calculate_walls, calculate_ceiling, calculate_auxiliary, sum_costs]
TOOLS_DICT = {tool.name: tool for tool in TOOLS}

# FUNCS
def extract_first_json(text: str) -> dict | None:
    parts = text.split("```")
    for part in parts:
        part = part.strip()
        if part.startswith("json"): part = part[4:].strip()
        if part.startswith("{") and part.endswith("}"):
            try: return json.loads(part)
            except json.JSONDecodeError: continue
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try: return json.loads(match.group(0))
        except json.JSONDecodeError: pass
    return None

def normalize_table_data(table_data) -> list:
    """Превращает любые данные от модели в список списков строк."""
    # Если это словарь - ищем в нём список
    if isinstance(table_data, dict):
        # Ищем самый длинный список в значениях
        lists = [v for v in table_data.values() if isinstance(v, list)]
        if lists:
            table_data = max(lists, key=len)
        else:
            return []
    
    if not isinstance(table_data, list):
        return []
    
    normalized = []
    for row in table_data:
        if isinstance(row, dict):
            # Если строка - это словарь, извлекаем нужные поля
            normalized.append([
                str(row.get("surface", row.get("Раздел", ""))),
                str(row.get("name", row.get("Материал", ""))),
                str(row.get("qty", row.get("Кол-во", ""))),
                str(row.get("unit", row.get("Ед.изм", ""))),
                str(row.get("cost", row.get("Стоимость", "")))
            ])
        elif isinstance(row, list):
            # Если это список, просто превращаем всё в строки
            normalized.append([str(item) for item in row])
    
    return normalized

def print_aligned_table(table_data, summary: str, total_cost: int = 0):
    """Красиво выравнивает и печатает таблицу сметы."""
    # Нормализуем данные
    table_data = normalize_table_data(table_data)
    
    if not table_data:
        print("\n" + "="*70 + "\nНе удалось сформировать таблицу.\n" + "="*70)
        return

    # Принудительно добавляем заголовок
    expected_header = ["Раздел", "Материал", "Кол-во", "Ед.изм", "Стоимость (руб)"]
    if not table_data or table_data[0] != expected_header:
        table_data = [expected_header] + table_data
    
    # Убираем строку "ИТОГО", если модель её добавила, и добавим свою (точную)
    table_data = [row for row in table_data if not (len(row) > 0 and str(row[0]).upper() in ["ИТОГО", "TOTAL"])]
    
    # Добавляем точную строку ИТОГО, если знаем общую стоимость
    if total_cost > 0:
        table_data.append(["ИТОГО", "", "", "", str(total_cost)])

    # Вычисляем ширину колонок
    col_widths = [max(len(str(item)) for item in col) for col in zip(*table_data)]
    
    print("\n" + "=" * (sum(col_widths) + 3 * len(col_widths) + 2))
    for i, row in enumerate(table_data):
        # Дополняем строку до 5 элементов, если не хватает
        while len(row) < 5:
            row.append("")
        formatted_row = "| " + " | ".join(str(item).ljust(col_widths[j]) for j, item in enumerate(row[:5])) + " |"
        print(formatted_row)
        if i == 0:
            sep = "|" + "|".join("-" * (col_widths[j] + 2) for j in range(len(col_widths))) + "|"
            print(sep)
    print("=" * (sum(col_widths) + 3 * len(col_widths) + 2))
    print(f"\n📝 Итог: {summary}\n")

def parse_room_dimensions(description: str) -> dict:
    text = description.lower()
    length, width, height = 4.0, 3.0, 2.7 
    
    m = re.search(r'(\d+[.,]?\d*)\s*(?:м\.?\s*)?(?:на|[xх×*])\s*(?:м\.?\s*)?(\d+[.,]?\d*)', text)
    if m:
        length, width = float(m.group(2).replace(',','.')), float(m.group(1).replace(',','.'))
    
    m_h = re.search(r'(?:потолок|высота)\s+(\d+[.,]?\d*)\s*(?:м\.?)?', text)
    if m_h:
        height = float(m_h.group(1).replace(',', '.'))

    room_type = 'bathroom' if 'ванн' in text else 'kitchen' if 'кухн' in text else 'living_room'
    floor_type = 'floor_tiles' if room_type in ['bathroom', 'kitchen'] else 'laminate'
    if 'ламинат' in text or 'фанер' in text: floor_type = 'laminate'
    
    wall_types = []
    if 'обои' in text: wall_types.append("wallpaper")
    if 'штукатур' in text: wall_types.append("plaster_gypsum")
    if 'шпатл' in text or 'шпакл' in text: wall_types.append("putty")
    if not wall_types: wall_types = ["wallpaper"]
    
    doors = []
    m_door = re.search(r'(\d+)\s*(?:дверн|двер)', text)
    if m_door: doors = [{"width": 1.2, "height": 2.0} for _ in range(int(m_door.group(1)))]
    else: doors = [{"width": 0.8, "height": 2.0}]
        
    windows = []
    m_win = re.search(r'(\d+)\s*(?:окон|окно)', text)
    if m_win: windows = [{"width": 1.3, "height": 1.3} for _ in range(int(m_win.group(1)))]
    else: windows = [{"width": 1.2, "height": 1.4}]

    ceiling_type = "stretch" if "натяжн" in text else "none"
    lights = 0
    m_light = re.search(r'(\d+)\s*(?:светильник|ламп|точек)', text)
    if m_light: lights = int(m_light.group(1))

    return {
        "length": length, "width": width, "height": height, "room_type": room_type,
        "floor_type": floor_type, "wall_types": wall_types, "ceiling_type": ceiling_type,
        "ceiling_lights_count": lights, "doors": doors, "windows": windows,
        "plaster_thickness_mm": 20
    }

# AGENT
SYSTEM_PROMPT = """Ты — ИИ-сметчик. Ты управляешь расчетами, вызывая инструменты СТРОГО по одному.

ЗАПРЕЩЕНО:
- Писать обычный текст, извиняться или просить "предоставить результаты".
- Выдавать более одного вызова инструмента за раз.

ОБЯЗАТЕЛЬНО:
- Твой ответ ДОЛЖЕН быть строго валидным JSON-объектом, начинающимся с '{' и заканчивающимся '}'.

ПЛАН ДЕЙСТВИЙ (выполняй по шагам, дожидаясь результата):
1. Вызови `calculate_floor` с аргументом `room_json` (строка JSON из задачи).
2. Вызови `calculate_walls` с аргументом `room_json`.
3. Вызови `calculate_ceiling` с аргументом `room_json`.
4. Сложи площади из ответов шагов 1-3 и вызови `calculate_auxiliary` с аргументом `total_area_m2` (число).
5. Собери все числа "cost" из ответов и вызови `sum_costs` с аргументом `costs_json` (массив чисел, например "[100, 200]").
6. Когда все посчитано, выдай финальный JSON.

ВАЖНО: В финальном ответе передай ТОЛЬКО два ключа:
- "total_cost" — итоговая сумма (число, результат sum_costs)
- "summary" — краткий итог (строка)

ПРИМЕР ПРАВИЛЬНОГО ПЕРВОГО ОТВЕТА:
{
  "action": "calculate_floor",
  "action_input": {
    "room_json": "{\"length\": 6.0, \"width\": 4.5, \"height\": 2.7}"
  }
}

ПРИМЕР ПРАВИЛЬНОГО ФИНАЛЬНОГО ОТВЕТА:
{
  "total_cost": 123456,
  "summary": "Общая стоимость ремонта: 123 456 руб."
}

Начни прямо сейчас с Шага 1. Выдай только JSON."""

# Словарь для накопления данных по разделам
collected_items = []
collected_costs = []

def run_repair_agent(user_query: str, max_steps: int = 12) -> str:
    global collected_items, collected_costs
    collected_items = []
    collected_costs = []
    
    print(f"\n[ЗАПРОС]: {user_query}")
    room = parse_room_dimensions(user_query)
    print(f"[Парсинг Python]: {room['length']}x{room['width']}м (h={room['height']}), Пол: {room['floor_type']}, Стены: {room['wall_types']}")
    
    room_json = json.dumps(room, ensure_ascii=False)
    prompt = f"Рассчитай полную смету. Данные помещения:\n{room_json}"
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt)
    ]
    
    for step in range(1, max_steps + 1):
        response = llm.invoke(messages)
        response_text = response.content.strip()
        
        tool_call = extract_first_json(response_text)
        
        if tool_call and "action" in tool_call:
            tool_name = tool_call.get("action")
            tool_args = tool_call.get("action_input", {})
            
            if tool_name in TOOLS_DICT:
                tool_func = TOOLS_DICT[tool_name]
                if len(tool_args) == 1 and isinstance(list(tool_args.values())[0], (dict, list)):
                    arg_key = list(tool_args.keys())[0]
                    tool_args[arg_key] = json.dumps(tool_args[arg_key], ensure_ascii=False)
                
                result = tool_func.invoke(tool_args)
                messages.append(HumanMessage(content=f"Результат инструмента '{tool_name}':\n{result}"))
                print(f"  [ШАГ {step}] {tool_name} -> Успех")
                
                # Собираем данные из ответов инструментов для таблицы
                try:
                    result_json = json.loads(result)
                    if "items" in result_json and "surface" in result_json:
                        surface = result_json["surface"]
                        for item in result_json["items"]:
                            collected_items.append({
                                "surface": surface,
                                "name": item["name"],
                                "qty": str(item["qty"]),
                                "unit": item["unit"],
                                "cost": str(item["cost"])
                            })
                    if "cost" in result_json:
                        collected_costs.append(result_json["cost"])
                except:
                    pass
                
                continue
            else:
                messages.append(HumanMessage(content=f"ОШИБКА: Инструмент '{tool_name}' не существует."))
                continue
        
        # Если это финальный ответ с total_cost
        if tool_call and "total_cost" in tool_call:
            total_cost = int(tool_call.get("total_cost", 0))
            summary = tool_call.get("summary", f"Общая стоимость: {total_cost} руб.")
            
            # Строим таблицу из собранных данных
            table_data = [["Раздел", "Материал", "Кол-во", "Ед.изм", "Стоимость (руб)"]]
            for item in collected_items:
                table_data.append([
                    item["surface"],
                    item["name"],
                    item["qty"],
                    item["unit"],
                    item["cost"]
                ])
            
            print_aligned_table(table_data, summary, total_cost)
            return "Готово"
            
        # Защита от "лени"
        print(f"  [ШАГ {step}] Модель выдала текст вместо JSON. Исправляем...")
        messages.append(HumanMessage(content="ОШИБКА ФОРМАТА! Ответь ТОЛЬКО валидным JSON-объектом."))
        
    return " Превышено максимальное количество шагов."

# CALL
if __name__ == "__main__":
    print(" Агент-сметчик запущен. Введите 'quit' для выхода.")
    while True:
        try:
            user_input = input("\nОписание ремонта: ").strip()
            if user_input.lower() in ['quit', 'exit', 'q', 'выход']: break
            if user_input: run_repair_agent(user_input)
        except KeyboardInterrupt: 
            print("\nВыход.")
            break