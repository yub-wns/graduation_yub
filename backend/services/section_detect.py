#“이력서/자소서가 비었는지” 감지

import re

def _content_len(s: str) -> int:
    # 공백/기호 제외하고 글자 수 대충
    return len(re.sub(r"[\s\W_]+", "", s))

def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    # 매우 단순: "자기소개서" 헤더 기준으로 나눔 (양식에 맞춰 점점 개선)
    marker = "자기소개서"
    idx = full_text.find(marker)
    if idx == -1:
        return full_text, ""  # 전부 이력서로 취급
    return full_text[:idx], full_text[idx:]

def decide_has_sections(resume_text: str, cover_text: str, min_chars: int = 50) -> tuple[bool, bool]:
    return _content_len(resume_text) >= min_chars, _content_len(cover_text) >= min_chars