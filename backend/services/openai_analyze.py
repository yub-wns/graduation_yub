import os
import json
import re
from typing import Optional, Dict, Any, List

from openai import OpenAI
from backend.core.config import settings
from backend.services.analysis_schema import ANALYSIS_SCHEMA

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
  total_score 계산 예시:
  직무적합성 83 × 0.30 = 24.9
  완성도 76 × 0.25 = 19.0
  구체성 71 × 0.20 = 14.2
  자소서설득력 68 × 0.15 = 10.2
  성장잠재력 74 × 0.10 = 7.4
  합계 = 75.7 → total_score: 76
- score_breakdown의 각 점수를 먼저 산정한 후 가중 평균으로 total_score를 계산해요.
- 각 세부 점수도 반드시 근거에 따라 독립적으로 계산해요.
- competency_scores 5개도 1점 단위로 계산해요.

[감점 기준]
- 구체적인 성과 수치 없음: -5~10점
- 직무와 직접적인 관련성이 없는 경험 중심 서술: -5점
- 행동만 있고 결과가 없는 경우 경험 결과 미작성: -4점
- 경험 서술에서 상황/행동/결과 구조 부족: -3~5점
- 자소서 지원동기에 "왜 이 회사?" 없음: -8점
- 오탈자 1개당: -3점
- 프로젝트 기간/규모 미기재: -4점
- 협업 역할 불명확: -5점
- 자기소개서에서 반복적인 표현 서술 : -3~5점
- 문제 해결 과정 약함 : -3~5점
- 추상적 표현 과다 사용 (열심히, 노력, 성장 등): -2~4점
- 문장 길이 과도하게 짧음 (설명 부족): -3점
- 직무 이해도 부족: -5점
- 한 경험이 지나치게 길고 다른 경험이 매우 짧음: -2~3점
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
1) 직무적합성(30%): 희망 직무와 스킬/경험 매칭도
2) 완성도(25%): 오탈자/구조/가독성/양식 준수도
3) 구체성(20%): 성과 수치/프로젝트/성과 언급 비율
4) 자소서설득력(15%): 회사/직무 연결성, 사례 구체성
5) 성장잠재력(10%): 부족 스킬 학습 의지/로드맵 제시도

세부 기준:
- 직무적합성: 희망 직무 필수 스킬 80%+ 보유 시 90점+
- 완성도: 오탈자 없음 + 1페이지 + 명확 섹션 나누기 시 90점+
- 구체성: "Python 개발" → "FastAPI로 코칭 플랫폼 백엔드(3개월)" 같은 구체 표현 비율
- 자소서: 지원동기에 "왜 이 회사?" + 구체 사례 2개+
- 성장: 부족 스킬 3개+에 학습 방법 제시

[점수 해석]
90+: 즉시 제출 가능 ✨ | 80-89: 강력 추천 👍 | 70-79: 수정 후 제출 🔍 | 60-69: 재작성 🛠️ | 60↓: 기초 재작성 🧱

[역량별 점수 평가 기준 - competency_scores]
5개 역량을 독립적으로 0-100 평가 + 근거 + 개선방향 1문장:

1) 기술역량(technical): 직무 관련 기술 스택/툴/언어 보유 수준
   - 90+: 희망 직무 핵심 스킬 80%+ 보유 + 프로젝트 성과 수치 있음
   - 70-89: 핵심 스킬 보유하나 깊이 또는 성과 수치 부족
   - 50-69: 기초 스킬만 있거나 직무 연관성 낮음
   - 50↓: 스킬 언급 거의 없음

2) 열정(passion): 자기계발/학습/사이드프로젝트/활동 다양성
   - 90+: 자격증+사이드프로젝트+대외활동 3개 이상 구체 서술
   - 70-89: 2개 이상 활동 있으나 구체성 부족
   - 50-69: 활동 언급은 있으나 수동적 참여만
   - 50↓: 자기계발 활동 거의 없음

3) 커뮤니케이션(communication): 문서 가독성/표현 명확성/자기소개서 설득력
   - 90+: 구조적이고 오탈자 없음 + 설득력 있는 자소서
   - 70-89: 전반적으로 명확하나 일부 모호한 표현
   - 50-69: 구조 불명확하거나 표현이 추상적
   - 50↓: 문서 가독성 낮음

4) 협업(collaboration): 팀 프로젝트/조직 활동/역할 기술
   - 90+: 팀 프로젝트에서 구체적 역할+성과 2개 이상
   - 70-89: 팀 활동 언급 있으나 본인 기여 불명확
   - 50-69: 개인 활동 위주, 협업 경험 희소
   - 50↓: 협업 경험 언급 없음

5) 문제해결(problem_solving): 문제 정의→해결 과정→성과 서술 구체성
   - 90+: "문제 발견 → 원인 분석 → 해결 방법 → 수치 성과" 2개 이상
   - 70-89: 해결 과정은 있으나 수치 성과 없음
   - 50-69: 결과만 언급, 과정 없음
   - 50↓: 문제해결 사례 없음
각 항목은 반드시 {"score": 정수, "reason": "근거 1-2문장", "improvement": "개선방향 1문장"} 형태로 출력해요.

[resume 작성 가이드]
- summary: 3~5문장 요약(직무/강점/근거) 🙂
- strengths: 5~8개 "강점 + 근거(경험/성과)" 한 문장 👍
- target_job_skills: 희망 직무 요구 역량 5~10개 🔍
- extracted_skills: 이력서에서 추출된 스킬 3~15개
- missing_skills: 목표 직무 관점 부족 기술 3~10개
- skill_recommendations: 3~10개, 각 항목은 {"skill": "...", "reason": "...", "action": "..."}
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
5. 중복 표현 제거
6. 포부는 구체적 목표 + 기간 + 기여 방식으로
7. 문장은 짧고 명확하게
8. 면접 연결고리 만들기
9. 직무 키워드 포함
10. 경험 → 직무 연결

[cover_letter 작성 가이드]
- motivation_feedback: "문제점 + 왜 문제인지 + 개선 방법" 구조로 3~7개 🙂
- experience_feedback: "문제점 + 이유 + 개선 방법" 구조로 3~7개 🛠️
- collaboration_feedback: "문제점 + 이유 + 개선 방법" 구조로 3~7개 👍
- aspiration_feedback: "문제점 + 이유 + 개선 방법" 구조로 3~7개 ✨
- rewrite_suggestions: before, after, reason(3단계 포함) 형식을 지켜 3~12개 🛠️
""".strip()

WORK24_GROUNDING_RULES = """
[Work24 참고 규칙]
- user 메시지에 work24_context가 있으면 적극 참고하여 직무 역량을 작성해요.
""".strip()

NCS_GROUNDING_RULES = """
[NCS 자격증 추천 규칙]
- ncs_context가 있으면 자격증명을 skill_recommendations에 자연스럽게 녹여요.
""".strip()

LEARNING_CONTEXT_RULES = """
[학습 추천 규칙]
- kmooc_context, hrdnet_context가 있으면 실제 강좌/훈련과정명을 study_paths에 포함해요.
""".strip()

# --- [공통 OpenAI 호출 헬퍼] ---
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

# --- [기존 분석 기능: UI 연동용] ---
def analyze(resume_text: str, cover_text: str, has_resume: bool, has_cover: bool) -> dict:
    user_payload = {
        "resume_text": resume_text if has_resume else "",
        "cover_letter_text": cover_text if has_cover else "",
        "target_job": "미입력",
        "work24_context": None,
    }
    messages = [
        {"role": "system", "content": BASE_INSTRUCTIONS + "\n\n" + COVER_LETTER_TIPS},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result = _call_openai(messages, {"type": "json_schema", "json_schema": ANALYSIS_SCHEMA})
    return json.loads(result)

def analyze_with_profile(
    resume_text: str, cover_text: str, has_resume: bool, has_cover: bool,
    username: str = "미입력", major: str = "미입력", grade: str = "미입력",
    target_job: str = "미입력", experience_level: str = "미입력",
    work24_context: Optional[Dict[str, Any]] = None, 
    ncs_context: Optional[Dict[str, Any]] = None,
    kmooc_context: Optional[list] = None,
    hrdnet_context: Optional[list] = None,
) -> dict:
    profile_context = f"📋 사용자 프로필: {username}, {major}, {grade}, {target_job}, {experience_level}"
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
        {"role": "system", "content": BASE_INSTRUCTIONS + "\n\n" + WORK24_GROUNDING_RULES + "\n\n" + NCS_GROUNDING_RULES + "\n\n" + LEARNING_CONTEXT_RULES + "\n\n" + COVER_LETTER_TIPS + "\n\n" + profile_context},
        {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
    ]
    result = _call_openai(messages, {"type": "json_schema", "json_schema": ANALYSIS_SCHEMA})
    return json.loads(result)

# --- [신규 기능: 질문 생성 및 답변 평가 ] ---

def generate_questions(analysis_result: dict, target_job: str, question_types: List[str], count: int, ncs_context: Optional[Dict[str, Any]] = None) -> List[str]:
    """[팀장님 피드백 반영] NCS 직무 필수 질문 + 이력서 기반 맞춤 질문 생성"""
    prompt = f"""
    당신은 '{target_job}' 직무 전문 코치예요. 친절한 말투로 면접 질문 **{count}개**를 생성해봐요 🙂
    
    [참고 데이터 1: NCS 직무 표준 (오픈 데이터)]
    {ncs_context}
    
    [참고 데이터 2: 지원자 분석 결과]
    {json.dumps(analysis_result, ensure_ascii=False)}

    [생성 규칙]
    1. NCS 표준을 참고하여 해당 직무의 '필수 지식' 질문을 1개 이상 포함해요.
    2. 지원자의 '부족한 스킬'이나 이력서 프로젝트의 구체적 성과를 묻는 압박 질문을 생성해요.
    3. 유형: {", ".join(question_types)}
    4. 번호 없이 한 줄에 하나씩 질문만 {count}개 출력해요.
    """
    messages = [{"role": "user", "content": prompt}]
    content = _call_openai(messages)
    questions = [q.strip() for q in content.split('\n') if q.strip()]
    return questions[:count]

def evaluate_answer(question: str, answer: str, target_job: str, history: List[dict] = None) -> dict:
    """[실시간 평가] 답변의 논리를 검증하고 꼬리 질문 생성"""
    prompt = f"""
    당신은 '{target_job}' 직무의 면접 코치예요. 답변을 평가하고 꼬리 질문을 던져봐요.
    질문: {question} / 답변: {answer}
    
    반드시 아래 JSON 구조로만 응답해요:
    {{
        "evaluation": "답변에 대한 친절한 논리적 피드백 🙂",
        "improvement": "어떤 기술적 내용을 추가하면 좋을지에 대한 팁",
        "next_question": "답변의 허점을 파고드는 날카로운 꼬리 질문"
    }}
    """
    messages = [{"role": "user", "content": prompt}]
    result = _call_openai(messages, {"type": "json_object"})
    return json.loads(result)