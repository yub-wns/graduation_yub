import os
import json
import re
from typing import Optional, Dict, Any, List

from openai import OpenAI
from backend.core.config import settings

# --- [신규: 직무별 핵심 기술 역량 맵] ---
# 질문의 전문성을 높이기 위해 AI가 참고할 핵심 키워드 사전입니다.
JOB_TECHNICAL_MAP = {
    "서버 개발자": ["REST API 설계 원칙", "DB 트랜잭션 격리 수준", "MSA 및 분산 시스템", "Redis/Kafka 활용", "CI/CD 파이프라인"],
    "프론트엔드 개발자": ["React 렌더링 최적화", "상태 관리 라이브러리 비교", "TypeScript 타입 추론", "Next.js SSR/SSG", "웹 성능 지표"],
    "데이터 분석가": ["A/B 테스트 설계", "SQL 윈도우 함수 및 튜닝", "머신러닝 평가지표(F1-score 등)", "EDA 시각화 전략", "클라우드 데이터 웨어하우스"],
}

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

# --- [2. 섹션 감지(section_detect) 로직 통합] ---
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
   - 나쁜 예: "팀 프로젝트에서 열심히 했습니다."
   - 좋은 예: "5인 팀 프로젝트에서 백엔드 개발을 담당해 API 응답속도를 30% 개선했습니다."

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
- support_motivation_feedback: 지원동기 피드백을 "문제점 + 왜 문제인지 + 개선 방법" 구조로 3~7개 작성해요 🙂
- personality_pros_cons_feedback: 성격 장단점 피드백을 3~7개 작성해요 👍
- aspiration_feedback: 입사 후 포부 피드백을 3~7개 작성해요 ✨
- rewrite_suggestions: before, after, reason 형식을 지켜 3~12개 제안해요 🛠️
""".strip()

WORK24_GROUNDING_RULES = "[Work24 참고 규칙] user 메시지에 work24_context가 있으면 적극 참고해요.".strip()
NCS_GROUNDING_RULES = "[NCS 자격증 추천 규칙] ncs_context가 있으면 자격증명을 반영해요.".strip()
LEARNING_CONTEXT_RULES = "[학습 추천 규칙] kmooc_context, hrdnet_context가 있으면 study_paths에 포함해요.".strip()

# --- [4. OpenAI 호출 및 분석 통합 ] ---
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
    """[최종 통합 분석] 섹션 감지 로직 적용 및 단일화 스키마 출력"""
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
        "cover_letter_text": cover_text if has_cover else "", # (수정) 변수명 오류 방지용 안전 장치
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

# --- [5. 질문 생성 및 답변 평가 기능 - 교수님 피드백 반영(시사/돌발 추가)] ---

def generate_questions(analysis_result: dict, job_title: str, question_types: List[str], count: int, ncs_context: Optional[Dict[str, Any]] = None) -> List[str]:
    """[교수님 피드백 완료] 직무 역량 + 시사/산업 트렌드 돌발 질문 통합"""
    
    # 해당 직무의 핵심 키워드 사전 추출
    tech_keywords = JOB_TECHNICAL_MAP.get(job_title, ["직무 기본 소양", "문제 해결 능력", "협업 프로세스"])
    
    prompt = f"""
    당신은 '{job_title}' 직무의 10년 차 수석 면접관입니다. 
    지원자의 실무 역량을 파악하는 질문과, 이력서와 무관한 돌발/시사 질문을 섞어서 총 {count}개를 생성하세요. 🙂

    [참고 데이터]
    - 지원자 분석: {json.dumps(analysis_result, ensure_ascii=False)}
    - 직무 핵심 키워드: {", ".join(tech_keywords)}
    - 사용자가 요청한 질문 유형: {", ".join(question_types)}
    - 추가 컨텍스트(NCS 등): {ncs_context}

    [질문 생성 가이드라인]
    1. **기술/경험 검증**: 분석 결과의 '부족한 기술'을 묻거나 강점을 검증하는 STAR 기법 질문을 만드세요.
    2. **산업 트렌드 및 시사 (돌발 질문)**: 요청된 질문 유형에 '시사', '산업', '트렌드' 등이 포함되어 있다면, 이력서 내용과 전혀 상관없이 최근 {job_title} 분야의 핫한 기술 트렌드(예: AI 도입 등)나 범용적인 인성 경험(예: 살면서 가장 크게 극복해본 어려움)을 묻는 질문을 반드시 1~2개 섞어주세요.
    3. **직무 밀착**: {job_title}라면 반드시 알아야 할 {tech_keywords} 중 하나를 선택해 실무 상황 가정 질문을 만드세요.

    질문만 한 줄에 하나씩 {count}개 출력하세요. 🙂
    """
    messages = [{"role": "user", "content": prompt}]
    content = _call_openai(messages)
    return [q.strip() for q in content.split('\n') if q.strip()][:count]

def evaluate_answer(question: str, answer: str, job_title: str, history: List[dict] = None) -> dict:
    """[2, 3번 미션 완료] 피드백 프롬프트 정교화 & 대화 형식(history) 지원"""
    
    # 3번: 대화 기록이 있으면 AI가 문맥을 알 수 있도록 프롬프트에 추가
    history_context = ""
    if history:
        history_context = "이전 대화 내용:\n" + "\n".join([f"{h['role']}: {h['content']}" for h in history[-4:]])

    prompt = f"""
    당신은 '{job_title}' 직무의 베테랑 면접관입니다. 지원자의 답변을 분석하여 정밀한 피드백을 제공하세요. 🙂
    말투는 친절한 "~요" 체를 유지하되, 내용은 매우 비판적이고 날카로워야 합니다.

    {history_context}
    [현재 질문]: {question}
    [지원자 답변]: {answer}

    [평가 핵심 기준]
    1. **논리성(Logical)**: 답변이 STAR(상황-역할-행동-결과) 구조를 갖추었는가? 두괄식인가?
    2. **기술성(Technical)**: {job_title} 직무에 맞는 전문 용어를 적재적소에 사용했는가? 기술적 원리를 이해하고 있는가?
    3. **태도 및 자신감(Attitude)**: '열심히 하겠다'는 추상적 표현 대신 '어떻게 하겠다'는 구체적 행동이 있는가?

    반드시 아래 JSON 구조로만 응답하세요:
    {{
        "evaluation_score": 0~100 사이의 정수 (예: 85),
        "logical_feedback": "논리 구조에 대한 상세 피드백 🙂",
        "technical_feedback": "기술적 내용에 대한 보완점과 올바른 키워드 가이드 🛠️",
        "attitude_feedback": "말투, 표현의 구체성 등에 대한 조언 ✨",
        "next_tail_question": "답변에서 의문이 생기거나 이전 대화 문맥을 파고드는 날카로운 꼬리 질문"
    }}
    """
    messages = [{"role": "user", "content": prompt}]
    result = _call_openai(messages, {"type": "json_object"})
    return json.loads(result)

# --- [6. 4번 미션: 음성 피드백 파이프라인 분석 로직 추가] ---
def analyze_speech_metrics(transcript: str, duration_seconds: float) -> dict:
    """[4번: 음성 분석] 말 속도 및 유창성 측정 (음성 파이프라인 연동용)"""
    if duration_seconds <= 0: return {"speed_status": "측정 불가"}
    
    char_count = len(re.sub(r"\s+", "", transcript))
    cpm = (char_count / duration_seconds) * 60
    
    if cpm > 300:
        status = "매우 빠름"
        feedback = "말의 속도가 너무 빨라 전달력이 떨어질 수 있어요. 조금만 천천히 말씀해 보세요! 🐌"
    elif cpm < 150:
        status = "조금 느림"
        feedback = "말의 속도가 조금 느린 편이에요. 조금 더 탄력 있게 말씀하시면 자신감이 느껴질 것 같아요! ⚡"
    else:
        status = "적절함"
        feedback = "말의 속도가 아주 적절해요! 안정적인 느낌을 줍니다. 👍"
        
    fillers = ["음", "어", "그", "저기", "막"]
    filler_count = sum(transcript.count(f) for f in fillers)
    filler_feedback = f"답변 중 채움말을 {filler_count}회 사용하셨어요. 조금만 더 줄이면 전문성이 높아 보입니다."
    
    return {
        "chars_per_min": int(cpm),
        "speed_status": status,
        "speed_feedback": feedback,
        "filler_count": filler_count,
        "filler_feedback": filler_feedback
    }