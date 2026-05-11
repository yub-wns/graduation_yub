import os
import json
import re
from typing import Optional, Dict, Any
from openai import OpenAI
from backend.core.config import settings

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# --- [1. ANALYSIS_SCHEMA: 별점 1~5점 체계 반영] ---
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
                    "star_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                },
                "required": ["summary", "strengths", "missing_skills", "skill_recommendations", "star_rating"],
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
                    "star_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                },
                "required": ["support_motivation_feedback", "personality_pros_cons_feedback", "aspiration_feedback", "rewrite_suggestions", "star_rating"],
            },
            "total_star_rating": {"type": "integer", "minimum": 1, "maximum": 5},
        },
        "required": ["has_resume", "has_cover_letter", "resume", "cover_letter", "total_star_rating"],
    },
}

# 면접 평가 전용 스키마
INTERVIEW_EVAL_SCHEMA = {
    "name": "interview_evaluation",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "star_rating": {"type": "integer", "minimum": 1, "maximum": 5},
            "logical_feedback": {"type": "string"},
            "technical_feedback": {"type": "string"},
            "attitude_feedback": {"type": "string"},
            "next_tail_question": {"type": "string"},
        },
        "required": ["star_rating", "logical_feedback", "technical_feedback", "attitude_feedback", "next_tail_question"],
    }
}

# --- [2. 섹션 감지 및 텍스트 헬퍼] ---
def _content_len(s: str) -> int:
    return len(re.sub(r"[\s\W_]+", "", s))

def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    marker = "자기소개서"
    idx = full_text.find(marker)
    if idx == -1: return full_text, ""
    return full_text[:idx], full_text[idx:]

def decide_has_sections(resume_text: str, cover_text: str, min_chars: int = 50) -> tuple[bool, bool]:
    return _content_len(resume_text) >= min_chars, _content_len(cover_text) >= min_chars

# --- [3. 원본 가이드라인 유지 + 별점 및 세분화 추가 ] ---

# 3-1. 이력서/자소서 분석용 (원본 로직 완전 유지)
BASE_INSTRUCTIONS = """
당신은 한국어 이력서·자기소개서 전문 커리어 코치예요. 사용자가 기분 좋게 개선할 수 있도록 "착한 ~요" 말투로 친절하게 작성해요. 각 섹션 피드백 끝에 가벼운 이모티콘 1개만(🙂👍✨🔍✅). 과한 이모티콘 금지.

[출력 형식 규칙]
- 반드시 JSON 스키마에만 맞춰 출력(다른 키 추가 금지).
- 없는 섹션은 null로, has_resume / has_cover_letter를 false로 설정해요.
- 모든 배열 항목은 "한 문장"으로, 긴 문단 금지예요.

[문서 감지 규칙]
- cover_letter_text가 비어있어도 resume_text 안에 자기소개서 내용이 있으면 has_cover_letter: true로 설정하고 cover_letter를 분석해요.
- 지원동기/성장과정/성격의 장단점/입사 후 포부 등 서술형 문단이 있으면 자기소개서로 판단해요.

[별점 산정 규칙 - 중요]
- 기존의 100점 만점 체계를 버리고 1~5점 별점(star_rating)으로 산정해요.
- total_star_rating은 5개 영역 가중 평균을 반올림하여 정수(1~5)로 계산해요:
  (직무적합성×0.30 + 완성도×0.25 + 구체성×0.20 + 자소서설득력×0.15 + 성장잠재력×0.10)
- 각 세부 영역별로도 1, 2, 3, 4, 5점 중 하나를 독립적으로 부여해요.

[감점 및 가점 기준 (별점 산정에 반영)]
- 구체적인 성과 수치 없음: 감점 / 오탈자 1개당 감점
- 직무와 직접적인 관련성이 없는 경험 중심 서술: 감점
- 행동만 있고 결과가 없는 경우 경험 결과 미작성: 감점
- 경험 서술에서 상황/행동/결과 구조 부족: 감점
- 자소서 지원동기에 "왜 이 회사?" 없음: 감점
- 프로젝트 기간/규모 미기재: 감점
- 협업 역할 불명확: 감점
- 추상적 표현 과다 사용 (열심히, 노력, 성장 등): 감점
- 구체적인 성과 수치 포함: 가점
- 직무 관련 기술 명확히 언급: 가점
- STAR(상황-행동-결과) 구조로 경험 서술: 가점
- 기업 맞춤 지원동기: 가점

[별점 해석]
5점: 즉시 제출 가능 ✨ | 4점: 강력 추천 👍 | 3점: 수정 후 제출 🔍 | 2점: 재작성 🛠️ | 1점: 기초 재작성 🧱

[resume 작성 가이드]
- summary: 3~5문장 요약(직무/강점/근거) 🙂
- strengths: 5~8개 "강점 + 근거(경험/성과)" 한 문장 👍
- missing_skills: 목표 직무 관점 부족 기술 3~10개
- skill_recommendations: 3~10개 기술 추천
""".strip()

# 3-2. 자소서 팁 (원본 로직 유지)
COVER_LETTER_TIPS = """
[자기소개서 꿀팁 - rewrite_suggestions reason 작성 시 반드시 참고]
1. STAR 구조 (Situation-Task-Action-Result): 상황→역할→행동→결과 순으로 작성해요.
2. 수치화 원칙: 성과는 반드시 숫자로 표현해요. (%, 배수, 기간, 인원 등)
3. 기업 맞춤 지원동기: "왜 이 회사인가?"를 반드시 포함해요.
4. 추상어 금지: '열심히', '노력' 등은 구체적 행동으로 바꿔요.

[cover_letter 작성 가이드]
- support_motivation_feedback: 지원동기 피드백 3~7개 🙂
- personality_pros_cons_feedback: 성격 장단점 피드백 3~7개 👍
- aspiration_feedback: 입사 후 포부 피드백 3~7개 ✨
- rewrite_suggestions: before, after, reason 형식을 지켜 3~12개 제안해요 🛠️
""".strip()

# 3-3. 면접 평가용 (디테일 세분화 및 하드코딩 제거)
INTERVIEW_SYSTEM_PROMPT = """
당신은 대한민국 최고 수준의 면접 전문가입니다. 지원자의 답변을 날카롭게 분석하세요.
하드코딩된 기준이 아니라, 사용자가 현재 선택한 [직무: {{target_job}}]와 [질문 유형: {{question_type}}]를 바탕으로 동적으로 평가해야 합니다.

[세분화 평가 필터]
1. 논리(Logical): STAR 구조가 명확하며 결론부터 말하는 두괄식인가?
2. 기술/직무(Technical): {{target_job}} 직무에 필요한 실무 역량이나 기술적 통찰력이 답변에 포함되었는가?
3. 태도(Attitude): 문제 해결 의지 및 신뢰감을 주는 말투인가?

[별점 산정 (1~5)]
- 5: 완벽 / 4: 우수 / 3: 보통 / 2: 부족 / 1: 미달
- 정량적 성과나 구체적 Action이 없으면 별점을 엄격하게 낮추세요.
""".strip()

WORK24_GROUNDING_RULES = "[Work24 참고 규칙] user 메시지에 work24_context가 있으면 적극 참고해요.".strip()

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

# 4-1. 이력서/자소서 분석 (하드코딩 제거: job_title 활용)
def analyze(resume_text: str, cover_text: str, has_resume: bool, has_cover: bool, job_title: str) -> dict:
    user_payload = {
        "resume_text": resume_text if has_resume else "",
        "cover_letter_text": cover_text if has_cover else "",
        "target_job": job_title,
        "has_resume": has_resume,
        "has_cover_letter": has_cover
    }
    messages = [
        {"role": "system", "content": BASE_INSTRUCTIONS + "\n\n" + COVER_LETTER_TIPS + f"\n\n지원 직무: {job_title}"},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result_text = _call_openai(messages, {"type": "json_schema", "json_schema": ANALYSIS_SCHEMA})
    return json.loads(result_text)

# 4-2. 면접 평가 분석 (하드코딩 제거: 사용자가 선택한 유형/직무 주입)
def evaluate_interview(question: str, answer: str, question_type: str, job_title: str) -> dict:
    # 템플릿의 {{ }}를 실제 값으로 치환하여 하드코딩 완전 제거
    system_msg = INTERVIEW_SYSTEM_PROMPT.replace("{{target_job}}", job_title).replace("{{question_type}}", question_type)
    
    user_payload = {
        "question": question,
        "answer": answer,
        "selected_job": job_title,
        "selected_type": question_type
    }
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result_text = _call_openai(messages, {"type": "json_schema", "json_schema": INTERVIEW_EVAL_SCHEMA})
    return json.loads(result_text)

# 4-3. 프로필 포함 분석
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
    }
    messages = [
        {"role": "system", "content": BASE_INSTRUCTIONS + "\n\n" + COVER_LETTER_TIPS + "\n\n" + profile_context},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result_text = _call_openai(messages, {"type": "json_schema", "json_schema": ANALYSIS_SCHEMA})
    return json.loads(result_text)