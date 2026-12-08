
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

        message = choices[0].get("message", {})
        content = message.get("content", "")

        if not content or not content.strip():
            raise LocalLLMError(
                "LLM trả về nội dung rỗng."
            )

        return content.strip()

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
