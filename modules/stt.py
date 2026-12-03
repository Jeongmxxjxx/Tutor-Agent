"""음성 인식

교안 기준
- 05주차: Whisper API (client.audio.transcriptions.create)
"""

from modules.client import get_client, MODELS
from prompts import STT_PROMPT


def transcribe(audio: bytes, audio_name: str) -> str:
    """녹음 파일을 받아 인식한 텍스트를 돌려준다.

    audio:      녹음 파일 내용 (bytes)
    audio_name: 파일명 (예: "recording.wav") - 확장자로 오디오 형식을 판단
    """
    if not audio:
        raise ValueError("녹음된 음성이 없습니다. 다시 녹음해 주세요.")

    client = get_client()
    # 교안은 open(파일, "rb")로 파일을 넘기지만, 화면에서 받은 녹음은 bytes이므로
    # (파일명, bytes) 형태로 넘긴다
    transcription = client.audio.transcriptions.create(
        model=MODELS["stt"],
        file=(audio_name or "recording.wav", audio),
        language="ko",       # 한국어 음성
        prompt=STT_PROMPT,   # 수학·과학 용어 인식 정확도 향상
    )

    text = transcription.text
    if not text or not text.strip():
        raise ValueError("음성을 알아듣지 못했습니다. 조금 더 크고 또렷하게 다시 말해 주세요.")
    return text.strip()
