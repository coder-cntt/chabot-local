
import json
import urllib.request
import urllib.error

from app.config import (
    LLM_CHAT_ENDPOINT,
    LLM_MODEL_NAME,
    LLM_TEMPERATURE,
    LLM_TOP_P,
    LLM_MAX_TOKENS,
    LLM_TIMEOUT_SECONDS,
)


class LocalLLMError(Exception):
    """Lỗi khi giao tiếp với Local LLM."""


def chat_completion(
    system_prompt,
    user_prompt,
):
    """
    Gửi yêu cầu chat đến llama.cpp server.
    """

    payload = {
        "model": LLM_MODEL_NAME,
        "messages": [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        "temperature": LLM_TEMPERATURE,
        "top_p": LLM_TOP_P,
        "max_tokens": LLM_MAX_TOKENS,
        "stream": False,
        "chat_template_kwargs": {
            "enable_thinking": False
        }
    }

    body = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        LLM_CHAT_ENDPOINT,
        data=body,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=LLM_TIMEOUT_SECONDS,
        ) as response:

            response_data = json.loads(
                response.read().decode("utf-8")
            )

        choices = response_data.get("choices", [])

        if not choices:
            raise LocalLLMError(
                "LLM không trả về choices."
            )

        message = choices[0].get("message") or {}

        content = message.get("content")
        finish_reason = choices[0].get("finish_reason")
        reasoning = message.get("reasoning_content")

        usage = response_data.get("usage", {})

        print("\n========== LOCAL LLM DEBUG ==========")
        print("Model:", response_data.get("model"))
        print("Finish reason:", finish_reason)
        print("Content type:", type(content).__name__)
        print("Content length:", len(content) if isinstance(content, str) else None)
        print(
            "Reasoning length:",
            len(reasoning) if isinstance(reasoning, str) else 0
        )
        print("Prompt tokens:", usage.get("prompt_tokens"))
        print("Completion tokens:", usage.get("completion_tokens"))
        print("=====================================\n")

        if isinstance(content, str) and content.strip():
            return content.strip()

        reasoning_length = (
            len(reasoning.strip())
            if isinstance(reasoning, str)
            else 0
        )

        usage = response_data.get("usage", {})

        raise LocalLLMError(
            "LLM không tạo nội dung trả lời. "
            f"finish_reason={finish_reason}, "
            f"reasoning_length={reasoning_length}, "
            f"completion_tokens={usage.get('completion_tokens')}, "
            f"max_tokens={LLM_MAX_TOKENS}. "
            "Kiểm tra giới hạn token và chế độ thinking của Qwen3."
        )

    except urllib.error.HTTPError as error:
        detail = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise LocalLLMError(
            f"LLM HTTP Error {error.code}: {detail}"
        ) from error

    except urllib.error.URLError as error:
        raise LocalLLMError(
            "Không thể kết nối llama-server. "
            "Hãy kiểm tra server tại "
            f"{LLM_CHAT_ENDPOINT}. Chi tiết: {error}"
        ) from error

    except TimeoutError as error:
        raise LocalLLMError(
            "LLM xử lý quá thời gian cho phép."
        ) from error
