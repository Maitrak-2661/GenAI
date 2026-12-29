"""One client for Gemini, Groq and (optional) OpenAI, using the openai SDK."""
import base64, csv, json, os, re, time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI, AuthenticationError, RateLimitError
from pydantic import ValidationError

load_dotenv()
LOG_FILE = Path(__file__).with_name("calls_log.csv")
LOG_COLS = ["time", "provider", "model", "input_tokens", "output_tokens",
            "latency_s", "cost_usd", "success", "retries", "error"]

PROVIDERS = {
    "gemini": ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/"),
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1"),
    "openai": ("OPENAI_API_KEY", None),
}
# USD per 1M tokens (input, output). Paid-tier estimate: VERIFY on official pricing pages.
# Gemini Flash is announced to go from (0.75, 3.75) to (1.50, 7.50) on 1 Jan 2027.
PRICES = {
    "gemini-3.8-flash": (0.75, 3.75),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "qwen/qwen3.8-27b": (0.80, 4.00),
}
last_call = {}  # tokens / latency / cost of the latest call, shown in the app


def model_for(provider, vision=False):
    name = f"{provider.upper()}_{'VISION_' if vision else ''}MODEL"
    value = os.getenv(name)
    if not value:
        raise ValueError(f"Set {name} in your .env file")
    return value


def get_client(provider):
    key_name, base_url = PROVIDERS[provider]
    key = os.getenv(key_name)
    if not key:
        raise ValueError(f"{key_name} is missing in .env")
    return OpenAI(api_key=key, base_url=base_url, timeout=90)


def cost_of(model, tokens_in, tokens_out):
    if model not in PRICES:
        return None
    p_in, p_out = PRICES[model]
    return (tokens_in * p_in + tokens_out * p_out) / 1_000_000


def log_call(**row):
    row = {"time": datetime.now().isoformat(timespec="seconds"), **row}
    new = not LOG_FILE.exists()
    with LOG_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLS)
        if new:
            writer.writeheader()
        writer.writerow({c: row.get(c, "") for c in LOG_COLS})


def friendly_error(e):
    if isinstance(e, AuthenticationError):
        return "Bad API key. Check the key in your .env file."
    if isinstance(e, RateLimitError):
        return "Rate limit reached. Wait a minute or switch provider."
    if isinstance(e, ValidationError):
        return "The model's answer failed validation even after retries."
    return f"{type(e).__name__}: {e}"


def _record(provider, model, usage, start, success=True, retries=0, error=""):
    t_in = getattr(usage, "prompt_tokens", 0) or 0
    t_out = getattr(usage, "completion_tokens", 0) or 0
    last_call.clear()
    last_call.update(provider=provider, model=model, input_tokens=t_in, output_tokens=t_out,
                     latency_s=round(time.time() - start, 2), cost_usd=cost_of(model, t_in, t_out))
    log_call(**last_call, success=success, retries=retries, error=error[:200])


def chat(provider, messages, stream=False, model=None, **params):
    """Return the reply text, or a generator of text pieces when stream=True."""
    model = model or model_for(provider)
    client = get_client(provider)
    start = time.time()
    if stream:
        return _stream(client, provider, model, messages, start, params)
    try:
        r = client.chat.completions.create(model=model, messages=messages, **params)
    except Exception as e:
        _record(provider, model, None, start, success=False, error=str(e))
        raise
    _record(provider, model, r.usage, start)
    return r.choices[0].message.content or ""


def _stream(client, provider, model, messages, start, params):
    first, usage = None, None
    try:
        chunks = client.chat.completions.create(
            model=model, messages=messages, stream=True,
            stream_options={"include_usage": True}, **params)
        for chunk in chunks:
            usage = chunk.usage or usage
            if chunk.choices and chunk.choices[0].delta.content:
                first = first or time.time() - start
                yield chunk.choices[0].delta.content
    except Exception as e:
        _record(provider, model, usage, start, success=False, error=str(e))
        raise
    _record(provider, model, usage, start)
    last_call["first_token_s"] = round(first or 0, 2)


def strip_fences(text):
    text = text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return (match.group(1) if match else text).strip()


def image_part(data, mime="image/png"):
    url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
    return {"type": "image_url", "image_url": {"url": url}}


def get_structured(model, messages, max_retries=3, provider="gemini", model_id=None,
                   json_mode=True):
    """model = a Pydantic class. Returns (object, attempt_number)."""
    model_id = model_id or model_for(provider)
    schema = json.dumps(model.model_json_schema())
    history = [{"role": "system", "content":
                f"Reply with only a JSON object that follows this JSON schema: {schema}"}]
    history += messages
    params = {"response_format": {"type": "json_object"}} if json_mode else {}
    for attempt in range(1, max_retries + 1):
        client = get_client(provider)
        start = time.time()
        try:
            r = client.chat.completions.create(model=model_id, messages=history, **params)
        except Exception as e:
            _record(provider, model_id, None, start, False, attempt - 1, str(e))
            raise
        reply = r.choices[0].message.content or ""
        try:
            obj = model.model_validate(json.loads(strip_fences(reply)))
        except (json.JSONDecodeError, ValidationError) as e:
            _record(provider, model_id, r.usage, start, False, attempt - 1, str(e))
            if attempt == max_retries:
                raise
            history += [{"role": "assistant", "content": reply},
                        {"role": "user", "content":
                         f"That JSON was invalid: {e}\nSend the corrected JSON only."}]
            continue
        _record(provider, model_id, r.usage, start, True, attempt - 1)
        return obj, attempt
