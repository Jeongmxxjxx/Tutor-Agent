"""이미지 분석

교안 기준
- 06주차: Multimodal Image Processing (gpt-4o, base64 인코딩 이미지 분석)
"""

import base64

from modules.client import get_client, MODELS
from prompts import VISION_SYSTEM_PROMPT, VISION_USER_PROMPT

# VISION_USER_PROMPT에서 문제가 없을 때 답하도록 정한 문장
NO_PROBLEM_TEXT = "문제를 찾을 수 없습니다"


def encode_image(image: bytes) -> str:
    """이미지 bytes를 base64 문자열로 인코딩한다. (06주차)"""
    return base64.b64encode(image).decode("utf-8")


def extract_problem(image: bytes, image_mime: str) -> str:
    """문제 사진을 받아 추출한 문제 텍스트를 돌려준다.

    image:      이미지 파일 내용 (bytes)
    image_mime: MIME 타입 (예: "image/png")
    """
    if not image:
        raise ValueError("이미지가 비어 있습니다. 사진을 다시 올려 주세요.")
    if not image_mime or not image_mime.startswith("image/"):
        raise ValueError("이미지 파일만 올릴 수 있습니다.")

    base64_image = encode_image(image)

    messages = [
        {"role": "system", "content": VISION_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": VISION_USER_PROMPT},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{image_mime};base64,{base64_image}"},
                },
            ],
        },
    ]

    client = get_client()
    response = client.chat.completions.create(
        model=MODELS["vision"],
        temperature=0,   # 보이는 내용을 그대로 옮기는 작업이므로 0
        messages=messages,
    )

    text = response.choices[0].message.content
    if not text or not text.strip() or NO_PROBLEM_TEXT in text:
        raise ValueError("사진에서 문제를 찾을 수 없습니다. 문제가 잘 보이도록 다시 찍어 주세요.")
    return text.strip()
