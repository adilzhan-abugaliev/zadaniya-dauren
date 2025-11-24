# data_processing.py
from typing import List, Dict, Any
import pandas as pd
from io import StringIO
import json

def normalize_to_table(data: Any) -> List[Dict[str, Any]]:
    """
    Приводит ответ модели к list[dict].
    Ожидается либо:
      - list[dict] уже (наилучший вариант),
      - либо строка JSON (тогда распарсим),
      - либо dict с вложенным массивом.
    """
    if data is None:
        return []
    # Если уже список словарей
    if isinstance(data, list):
        # Убедимся, что элементы – dict
        if all(isinstance(x, dict) for x in data):
            return data
        # Если это список строк — попытаемся распарсить каждую
        parsed = []
        for el in data:
            if isinstance(el, str):
                p = _try_parse_json(el)
                if isinstance(p, list):
                    parsed.extend(p)
                elif isinstance(p, dict):
                    parsed.append(p)
                else:
                    parsed.append({"text": el})
            elif isinstance(el, dict):
                parsed.append(el)
            else:
                parsed.append({"value": str(el)})
        return parsed

    # Если строка — возможно это JSON
    if isinstance(data, str):
        # Попробуем json.loads напрямую
        try:
            parsed = json.loads(data)
            return normalize_to_table(parsed)
        except Exception:
            # Иногда pandas.read_json warns when given literal JSON string; handle via StringIO
            try:
                df = pd.read_json(StringIO(data))
                return df.fillna('').to_dict(orient='records')
            except Exception:
                return [{"text": data}]

    # Если это dict, попробуем найти очевидные ключи
    if isinstance(data, dict):
        for k in ('rows', 'table', 'data', 'items', 'results'):
            if k in data and isinstance(data[k], list):
                return normalize_to_table(data[k])
        # Если это dict соответствующий схеме (month/count) — обернём в список
        if 'month' in data and 'count' in data:
            return [data]
        # Попробуем создать DataFrame
        try:
            df = pd.DataFrame([data])
            return df.fillna('').to_dict(orient='records')
        except Exception:
            return [data]

    # Попытка построить DataFrame
    try:
        df = pd.DataFrame(data)
        return df.fillna('').to_dict(orient='records')
    except Exception:
        return [{"raw": str(data)}]

def _try_parse_json(s: str):
    try:
        return json.loads(s)
    except Exception:
        return None

def summarize_numeric_columns(table: List[Dict[str, Any]]):
    if not table:
        return {}
    df = pd.DataFrame(table)
    numeric = df.select_dtypes(include=['number'])
    result = {}
    for col in numeric.columns:
        s = numeric[col]
        result[col] = {
            'sum': float(s.sum()),
            'mean': float(s.mean()),
            'max': float(s.max()),
            'min': float(s.min())
        }
    return result
