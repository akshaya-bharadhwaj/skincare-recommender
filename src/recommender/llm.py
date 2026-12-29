"""One small function that asks Gemini a question and gets JSON back."""
import json
import os
import time
import urllib.error
import urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRY_AFTER = (1, 3)  # seconds to wait before the second and third try
TIMEOUT = 8  # a normal reply takes 1 to 3 seconds; now and then one never comes, and asking again is faster


class LLMUnavailable(Exception):
    """No key, no quota left, or Gemini is down. The app falls back to plain search."""


def ask_json(instructions, content, schema, timeout=TIMEOUT):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise LLMUnavailable("GEMINI_API_KEY is not set")
    body = json.dumps({
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": content}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema},
    }).encode()
    request = urllib.request.Request(URL.format(model=MODEL), data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
    problem = ""
    for wait in (*RETRY_AFTER, None):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                reply = json.load(response)
            return json.loads(reply["candidates"][0]["content"]["parts"][-1]["text"])
        except urllib.error.HTTPError as error:
            problem = f"HTTP {error.code}: {error.read()[:300].decode(errors='replace')}"
            if error.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError) as error:
            problem = str(error)
        except (KeyError, IndexError, json.JSONDecodeError):
            problem = "the reply was empty or was not valid JSON"
        if wait:
            time.sleep(wait)
    raise LLMUnavailable(problem)
