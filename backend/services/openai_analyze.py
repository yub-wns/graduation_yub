import os
import json
import re
from typing import Optional, Dict, Any
from openai import OpenAI
from backend.core.config import settings

# --- [1. ANALYSIS_SCHEMA 단일화 반영] ---
ANALYSIS_SCHEMA = {
    "name": "resume_coverletter_analysis",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "has_resume": {"type": "boolean"},
            "has_cover_letter": {"type": "boolean"},
            "resume": {
                "type": ["object", "null"],
                "additionalProperties": False,
                "properties": {
                    "summary": {"type": "string"},
                    "strengths": {"type": "array", "items": {"type": "string"}},
                    "missing_skills": {"type": "array", "items": {"type": "string"}},
                    "skill_recommendations": {"type": "array", "items": {"type": "string"}},
                    "score": {"type": "integer", "minimum": 0, "maximum": 100},
                },
                "required": ["summary", "strengths", "missing_skills", "skill_recommendations", "score"],
            },
            "cover_letter": {
                "type": ["object", "null"],
                "additionalProperties": False,
                "properties": {
                    "support_motivation_feedback": {"type": "array", "items": {"type": "string"}},
                    "personality_pros_cons_feedback": {"type": "array", "items": {"type": "string"}},
                    "aspiration_feedback": {"type": "array", "items": {"type": "string"}},
                    "rewrite_suggestions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "before": {"type": "string"},
                                "after": {"type": "string"},
                                "reason": {"type": "string"},
                            },
                            "required": ["before", "after", "reason"],
                        },
                    },
                    "score": {"type": "integer", "minimum": 0, "maximum": 100},
                },
                "required": ["support_motivation_feedback", "personality_pros_cons_feedback", "aspiration_feedback", "rewrite_suggestions", "score"],
            },
            "total_score": {"type": "integer", "minimum": 0, "maximum": 100},
        },
        "required": ["has_resume", "has_cover_letter", "resume", "cover_letter", "total_score"],
    },
}

# --- [2. 섹션 감지 및 텍스트 헬퍼] ---
def _content_len(s: str) -> int:
    return len(re.sub(r"[\s\W_]+", "", s))

def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    marker = "자기소개서"
    idx = full_text.find(marker)
    if idx == -1:
        return full_text, ""
    return full_text[:idx], full_text[idx:]

def decide_has_sections(resume_text: str, cover_text: str, min_chars: int = 50) -> tuple[bool, bool]:
    return _content_len(resume_text) >= min_chars, _content_len(cover_text) >= min_chars

# --- [3. 원본 가이드라인 및 프롬프트 ] ---
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

BASE_INSTRUCTIONS = """
당신은 한국어 이력서·자기소개서 전문 커리어 코치예요. 사용자가 기분 좋게 개선할 수 있도록 "착한 ~요" 말투로 친절하게 작성해요. 각 섹션 피드백 끝에 가벼운 이모티콘 1개만(🙂👍✨🔍✅). 과한 이모티콘 금지.

[출력 형식 규칙]
- 반드시 JSON 스키마에만 맞춰 출력(다른 키 추가 금지).
- 없는 섹션은 null로, has_resume / has_cover_letter를 false로 설정해요.
- 모든 배열 항목은 "한 문장"으로, 긴 문단 금지예요.
[문서 감지 규칙]
- cover_letter_text가 비어있어도 resume_text 안에 자기소개서 내용이 있으면
  has_cover_letter: true로 설정하고 cover_letter를 분석해요.
- 지원동기/성장과정/성격의 장단점/입사 후 포부 등 서술형 문단이 있으면
  자기소개서로 판단해요.

[점수 산정 규칙 - 중요]
- 모든 점수는 1점 단위로 계산해요 (5/10 단위 라운딩 금지).
- 예) 83, 76, 91, 67 처럼 구체적으로 산정해요. 85, 90, 80 같은 5단위 점수 지양해요.
- total_score는 5개 영역 가중 평균을 소수점 반올림해서 정확히 계산해요:
  (직무적합성×0.30 + 완성도×0.25 + 구체성×0.20 + 자소서설득력×0.15 + 성장잠재력×0.10)
  합계 = 반올림해서 total_score 결정.
- score_breakdown의 각 점수를 먼저 산정한 후 가중 평균으로 total_score를 계산해요.
- 각 세부 점수도 반드시 근거에 따라 독립적으로 계산해요.

[감점 기준]
- 구체적인 성과 수치 없음: -5~10점 / 오탈자 1개당: -3점 등 (생략 없이 원본 로직 유지)
- 직무와 직접적인 관련성이 없는 경험 중심 서술: -5점
- 행동만 있고 결과가 없는 경우 경험 결과 미작성: -4점
- 경험 서술에서 상황/행동/결과 구조 부족: -3~5점
- 자소서 지원동기에 "왜 이 회사?" 없음: -8점
- 프로젝트 기간/규모 미기재: -4점
- 협업 역할 불명확: -5점
- 자기소개서에서 반복적인 표현 서술 : -3~5점
- 문제 해결 과정 약함 : -3~5점
- 추상적 표현 과다 사용 (열심히, 노력, 성장 등): -2~4점
- 직무 이해도 부족: -5점
- 직무 핵심 키워드 부족: -3점

[가점 기준]
- 구체적인 성과 수치 포함: +5~10점
- 직무 관련 기술 명확히 언급: +3~5점
- STAR(상황-행동-결과) 구조로 경험 서술: +3~5점
- 협업 과정 구체적 설명(역할 분담, 갈등 해결, 의사결정 방식 등): +4점
- 직무 이해도 높음: +5점
- 기업 맞춤 지원동기: +6점

[세분화된 평가 기준]
총점(total_score, 0-100)은 5개 영역 가중 평균:
1) 직무적합성(30%), 2) 완성도(25%), 3) 구체성(20%), 4) 자소서설득력(15%), 5) 성장잠재력(10%)

[점수 해석]
90+: 즉시 제출 가능 ✨ | 80-89: 강력 추천 👍 | 70-79: 수정 후 제출 🔍 | 60-69: 재작성 🛠️ | 60↓: 기초 재작성 🧱

[resume 작성 가이드]
- summary: 3~5문장 요약(직무/강점/근거) 🙂
- strengths: 5~8개 "강점 + 근거(경험/성과)" 한 문장 👍
- missing_skills: 목표 직무 관점 부족 기술 3~10개
- skill_recommendations: 3~10개 기술 추천
""".strip()

COVER_LETTER_TIPS = """
[자기소개서 꿀팁 - rewrite_suggestions reason 작성 시 반드시 참고]
1. STAR 구조 (Situation-Task-Action-Result)
   - 경험 서술은 반드시 상황→역할→행동→결과 순으로 작성해요.
2. 수치화 원칙
   - 성과는 반드시 숫자로 표현해요. (%, 배수, 기간, 인원 등)
3. 기업 맞춤 지원동기
   - "왜 이 회사인가?"를 반드시 포함해요.
4. 추상어 금지
   - '열심히', '노력', '성장', '최선' 등 추상적 표현은 구체적 행동으로 바꿔요.

[cover_letter 작성 가이드]
- support_motivation_feedback: 지원동기 피드백 3~7개 🙂
- personality_pros_cons_feedback: 성격 장단점 피드백 3~7개 👍
- aspiration_feedback: 입사 후 포부 피드백 3~7개 ✨
- rewrite_suggestions: before, after, reason 형식을 지켜 3~12개 제안해요 🛠️
""".strip()

WORK24_GROUNDING_RULES = "[Work24 참고 규칙] user 메시지에 work24_context가 있으면 적극 참고해요.".strip()
NCS_GROUNDING_RULES = "[NCS 자격증 추천 규칙] ncs_context가 있으면 자격증명을 반영해요.".strip()
LEARNING_CONTEXT_RULES = "[학습 추천 규칙] kmooc_context, hrdnet_context가 있으면 study_paths에 포함해요.".strip()

# --- [4. OpenAI 호출 및 분석 함수 ] ---
def _call_openai(messages, response_format=None):
    args = {
        "model": settings.OPENAI_MODEL,
        "messages": messages,
        "temperature": 0.3,
    }
    if response_format:
        args["response_format"] = response_format
    resp = client.chat.completions.create(**args)
    return resp.choices[0].message.content

def analyze(resume_text: str, cover_text: str, has_resume: bool, has_cover: bool, job_title: str) -> dict:
    user_payload = {
        "resume_text": resume_text if has_resume else "",
        "cover_letter_text": cover_text if has_cover else "",
        "target_job": job_title,
        "has_resume": has_resume,
        "has_cover_letter": has_cover
    }
    messages = [
        {"role": "system", "content": BASE_INSTRUCTIONS + "\n\n" + COVER_LETTER_TIPS + "\n\n" + WORK24_GROUNDING_RULES},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result_text = _call_openai(messages, {"type": "json_schema", "json_schema": ANALYSIS_SCHEMA})
    return json.loads(result_text)

def analyze_with_profile(
    resume_text: str, cover_text: str, has_resume: bool, has_cover: bool,
    username: str = "미입력", major: str = "미입력", grade: str = "미입력",
    target_job: str = "미입력", experience_level: str = "미입력",
    work24_context: Optional[Dict[str, Any]] = None, 
    ncs_context: Optional[Dict[str, Any]] = None,
    kmooc_context: Optional[list] = None,
    hrdnet_context: Optional[list] = None,
) -> dict:
    profile_context = f"📋 사용자 프로필: {username} | 전공: {major} | 희망직무: {target_job}"
    user_payload = {
        "resume_text": resume_text if has_resume else "",
        "cover_letter_text": cover_text if has_cover else "", 
        "target_job": target_job,
        "work24_context": work24_context,
        "ncs_context": ncs_context,
        "kmooc_context": kmooc_context,
        "hrdnet_context": hrdnet_context,
    }
    messages = [
        {"role": "system", "content": BASE_INSTRUCTIONS + "\n\n" + COVER_LETTER_TIPS + "\n\n" + profile_context},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result_text = _call_openai(messages, {"type": "json_schema", "json_schema": ANALYSIS_SCHEMA})
    return json.loads(result_text)