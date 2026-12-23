import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b"
)

TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))
KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "30m")
RETRY_ATTEMPTS = int(os.getenv("OLLAMA_RETRY_ATTEMPTS", "2"))
RETRY_DELAY = float(os.getenv("OLLAMA_RETRY_DELAY", "0.25"))


def clean_response(content):

    if not isinstance(content, str):
        return ""

    if "</think>" in content:
        content = content.rsplit("</think>", 1)[-1]

    elif "<think>" in content:
        content = content.split("<think>", 1)[0]

    return content.strip()

def chat_with_llm(
    messages,
    response_format=None,
    tools=None,
    return_message=False
):

    # Step 1: Initialize payload
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": KEEP_ALIVE,
        "options": {
            "temperature": 0,
            "num_ctx": 4096,
            "num_predict": 512
        }
    }

    # Step 2: Add optional response format
    if response_format is not None:
        payload["format"] = response_format

    # Step 3: Add optional tool definitions
    if tools is not None:
        payload["tools"] = tools

    # Step 4: Send request to Ollama
    for attempt in range(RETRY_ATTEMPTS + 1):
        try:
            response = requests.post(
                f"{BASE_URL}/api/chat",
                json=payload,
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            result = response.json()
            message = result["message"].copy()
            message["content"] = clean_response(
                message.get("content", "")
            )
            message.pop("thinking", None)

            if return_message:
                return message
            return message["content"]

        except requests.exceptions.ConnectionError as error:
            if attempt >= RETRY_ATTEMPTS:
                raise RuntimeError(
                    "Cannot connect to Ollama. Ensure Ollama is running."
                ) from error

        except requests.exceptions.Timeout as error:
            if attempt >= RETRY_ATTEMPTS:
                raise RuntimeError(
                    "LLM response timed out."
                ) from error

        except requests.exceptions.RequestException as error:
            raise RuntimeError(
                f"Ollama API error: {error}"
            ) from error

        except (KeyError, TypeError, ValueError) as error:
            raise RuntimeError(
                "Ollama returned malformed response data."
            ) from error

        time.sleep(RETRY_DELAY)