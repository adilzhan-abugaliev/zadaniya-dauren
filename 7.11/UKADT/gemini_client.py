# gemini_client.py
import json
import requests
from typing import Any, Dict, Optional
from config import GEMINI_API_KEY, GEMINI_OAUTH_BEARER, GEMINI_API_URL

class GeminiClientError(Exception):
    pass

def _try_parse_json(s: str):
    try:
        return json.loads(s)
    except Exception:
        return None

def _extract_generated_json(resp_json: Dict) -> Any:
    """
    Попытаемся извлечь JSON-структуру из разных представлений ответа:
    - Если API сразу вернул JSON (list/dict) — вернём его.
    - Иначе попытаемся найти JSON внутри candidates -> content -> parts -> text.
    - Если нашли строку — попробуем json.loads и вернуть результат.
    """
    # Если это уже list/dict — возвращаем
    if isinstance(resp_json, (list, dict)):
        # Если это словарь, возможно он уже имеет "candidates" структуру — обработаем далее,
        # но если он выглядит как массив/объект данных, вернём его.
        # Проверим простое соответствие: если это список объектов с полем month/count — ок.
        if isinstance(resp_json, list):
            return resp_json
        # если dict, возможно содержит structured output directly
        # Попробуем найти list в каких-то полях common
        for key in ("structured_output", "output", "result", "data"):
            if key in resp_json:
                return resp_json[key]
        # иначе вернём dict как есть
        return resp_json

    # Если сюда попали — resp_json не list/dict (не должно), вернём None
    return None

def _build_payload_with_schema(prompt: str, max_output_tokens: int = 1000, temperature: float = 0.2) -> Dict:
    """
    Формируем payload, который просит MODEL вернуть JSON-массив объектов:
      [{ "month": "<русское название месяца>", "count": <число> }, ...]
    Мы указываем responseMimeType = application/json и даём JSON Schema.
    """
    # Schema: массив объектов { month: string, count: integer, brand (opt) }
    response_json_schema = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "month": {"type": "string", "description": "Месяц (например, Январь)"},
                "count": {"type": "integer", "description": "Число (количество аварий/значение)"},
                "meta": {"type": "object", "description": "Опциональные дополнительные поля (бренд, регион и т.д.)", "additionalProperties": True}
            },
            "required": ["month", "count"]
        }
    }

    # Подсказка-инструкция (обязательно вернуть строго JSON, ничего лишнего)
    instruction = (
        "Нужно вернуть РЕАЛЬНЫЕ данные по запросу ниже в формате чистого JSON (массив объектов). "
        "Каждый объект должен иметь ключи: \"month\" (строка, название месяца на русском) и \"count\" (целое число). "
        "Никакого дополнительного текста, пояснений или маркировки — только JSON-массив. "
        "Если доступны дополнительные поля (например, бренд), добавьте их в объект как дополнительные ключи. "
        "Запрос: " + prompt
    )

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": instruction}
                ]
            }
        ],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_output_tokens,
            # Просим модель вернуть JSON по схеме
            "responseMimeType": "application/json",
            "responseJsonSchema": response_json_schema
        }
    }
    return payload

def get_gemini_data(prompt: str, timeout_seconds: int = 60) -> Any:
    """
    Запрос к Gemini с требованием вернуть JSON-массив объектов {month, count, ...}.
    Попытки аутентификации:
      1) GEMINI_OAUTH_BEARER (Authorization: Bearer ...)
      2) GEMINI_API_KEY как x-goog-api-key
      3) GEMINI_API_KEY как query param key (если нужно)
    Если ответ содержит ошибку — бросаем GeminiClientError с полным телом ответа (удобно копировать).
    """
    payload = _build_payload_with_schema(prompt)

    def _post(headers: Dict[str, str], params: Optional[Dict[str,str]] = None):
        resp = requests.post(GEMINI_API_URL, headers=headers, json=payload, params=params, timeout=timeout_seconds)
        return resp

    # 1) OAuth Bearer, если есть
    if GEMINI_OAUTH_BEARER:
        headers = {'Authorization': f'Bearer {GEMINI_OAUTH_BEARER}', 'Content-Type': 'application/json'}
        resp = _post(headers)
        if resp.status_code == 200:
            # если API вернул JSON object/list напрямую
            try:
                j = resp.json()
            except Exception:
                # если тело — строка JSON внутри — попробуем парсить текст
                txt = resp.text.strip()
                parsed = _try_parse_json(txt)
                if parsed is not None:
                    return parsed
                raise GeminiClientError(f'OAuth: не удалось распарсить JSON ответ:\\n{txt}')
            # попробуем извлечь structured JSON
            parsed = _extract_generated_json(j)
            if parsed is not None:
                return parsed
            # если не получилось прямо — попробуем найти текст внутри candidates
            if isinstance(j, dict) and 'candidates' in j:
                # собрать все текстовые части и попытаться парсить
                texts = []
                for cand in j.get('candidates', []):
                    content = cand.get('content') or cand.get('output') or []
                    if isinstance(content, list):
                        for c in content:
                            if isinstance(c, dict):
                                if 'text' in c:
                                    texts.append(c['text'])
                                elif 'parts' in c:
                                    for p in c['parts']:
                                        if isinstance(p, dict) and 'text' in p:
                                            texts.append(p['text'])
                combined = "\n".join(texts).strip()
                parsed = _try_parse_json(combined)
                if parsed is not None:
                    return parsed
            raise GeminiClientError(f'OAuth: unexpected response structure:\\n{json.dumps(j, ensure_ascii=False, indent=2)}')

        else:
            raise GeminiClientError(f'OAuth request failed: {resp.status_code}\\n{resp.text}')

    # 2) API key in header x-goog-api-key
    if GEMINI_API_KEY:
        headers = {'x-goog-api-key': GEMINI_API_KEY, 'Content-Type': 'application/json'}
        resp = _post(headers)
        if resp.status_code == 200:
            try:
                j = resp.json()
            except Exception:
                # try parsing text
                txt = resp.text.strip()
                parsed = _try_parse_json(txt)
                if parsed is not None:
                    return parsed
                raise GeminiClientError(f'API key: не удалось распарсить JSON ответ:\\n{txt}')
            parsed = _extract_generated_json(j)
            if parsed is not None:
                return parsed
            # try extract from candidates text
            if isinstance(j, dict) and 'candidates' in j:
                texts = []
                for cand in j.get('candidates', []):
                    content = cand.get('content') or cand.get('output') or []
                    if isinstance(content, list):
                        for c in content:
                            if isinstance(c, dict):
                                if 'text' in c:
                                    texts.append(c['text'])
                                elif 'parts' in c:
                                    for p in c['parts']:
                                        if isinstance(p, dict) and 'text' in p:
                                            texts.append(p['text'])
                combined = "\n".join(texts).strip()
                parsed = _try_parse_json(combined)
                if parsed is not None:
                    return parsed
            # Last fallback: return raw json
            return j

        elif resp.status_code == 401:
            # Полный JSON ответа для копирования и диагностики
            raise GeminiClientError(f'401 Unauthorized. Response:\\n{resp.text}')
        else:
            raise GeminiClientError(f'API key request failed: {resp.status_code}\\n{resp.text}')

    # 3) если ничего не настроено
    raise GeminiClientError('Не указаны учётные данные: установите GEMINI_API_KEY (API key) или GEMINI_OAUTH_BEARER (OAuth token) в .env')
