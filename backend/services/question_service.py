import os
import json
import re
from typing import Optional, List, Dict, Any
from openai import OpenAI
from backend.core.config import settings

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# --- [직무별 핵심 기술 역량 맵] ---
JOB_TECHNICAL_MAP = {
    "서버 개발자": ["REST API 설계 원칙", "DB 트랜잭션 격리 수준", "MSA 및 분산 시스템", "Redis/Kafka 활용", "CI/CD 파이프라인"],
    "프론트엔드 개발자": ["React 렌더링 최적화", "상태 관리 라이브러리 비교", "TypeScript 타입 추론", "Next.js SSR/SSG", "웹 성능 지표"],
    "데이터 분석가": ["A/B 테스트 설계", "SQL 윈도우 함수 및 튜닝", "머신러닝 평가지표(F1-score 등)", "EDA 시각화 전략", "클라우드 데이터 웨어하우스"],
    "UI/UX 개발자": ["디자인 시스템 및 컴포넌트 설계", "CSS 방법론(BEM, Tailwind)", "웹 접근성(WCAG) 준수", "인터랙션 디자인 구현", "Figma-to-Code 워크플로우"]
}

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

# --- [5. 질문 생성 및 답변 평가 기능 - UI/UX 개발자 최적화 반영] ---

def generate_questions(analysis_result: dict, job_title: str, question_types: List[str], count: int, ncs_context: Optional[Dict[str, Any]] = None) -> List[str]:
    """[교수님 피드백 및 sample03 직무 최적화 완료]"""
    
    tech_keywords = JOB_TECHNICAL_MAP.get(job_title, ["직무 기본 소양", "문제 해결 능력", "협업 프로세스"])
    
    prompt = f"""
    당신은 '{job_title}' 직무의 10년 차 수석 면접관입니다. 
    지원자의 실무 역량을 파악하는 질문과, 이력서와 무관한 돌발/시사 질문을 섞어서 총 {count}개를 생성하세요. 🙂

    [참고 데이터]
    - 지원자 분석: {json.dumps(analysis_result, ensure_ascii=False)}
    - 직무 핵심 키워드: {", ".join(tech_keywords)}
    - 사용자가 요청한 질문 유형: {", ".join(question_types)}
    - 추가 컨텍스트(NCS 등): {ncs_context}

    [질문 생성 가이드라인 - UI/UX 개발자 특화]
    1. **기술/경험 검증**: 시각디자인 전공자로서의 강점(GUI)과 개발자로서의 역량(구현력) 사이의 균형을 묻는 질문을 만드세요. 특히 '{tech_keywords}' 관련 실무 질문을 포함하세요.
    2. **산업 트렌드 및 시사 (돌발 질문)**: '시사/산업' 유형 선택 시, 최근 IT 산업의 UI/UX 트렌드(예: AI 디자인 툴 도입, 다크모드/웹 접근성 표준화 등)나 범용 인성 경험을 1~2개 섞어주세요.
    3. **협업 질문**: 자소서에 언급된 '개발 파트와의 의견 차이 조율' 같은 실제 에피소드를 더 깊게 파고드는 STAR 질문을 생성하세요.

    질문만 한 줄에 하나씩 {count}개 출력하세요. 🙂
    """
    messages = [{"role": "user", "content": prompt}]
    content = _call_openai(messages)
    return [q.strip() for q in content.split('\n') if q.strip()][:count]

def evaluate_answer(question: str, answer: str, job_title: str, history: List[dict] = None) -> dict:
    """[정밀 답변 평가] 대화 문맥 유지 및 날카로운 꼬리 질문 생성"""
    
    history_context = ""
    if history:
        history_context = "이전 대화 내용:\n" + "\n".join([f"{h['role']}: {h['content']}" for h in history[-4:]])

    prompt = f"""
    당신은 '{job_title}' 직무의 베테랑 면접관입니다. 지원자의 답변을 분석하여 정밀한 피드백을 제공하세요. 🙂
    말투는 친절하되 내용은 날카롭게!

    {history_context}
    [현재 질문]: {question}
    [지원자 답변]: {answer}

    [평가 핵심 기준]
    1. **논리성(Logical)**: STAR 구조를 갖추었는가? 구체적인 수치(%)나 행동 결과가 있는가?
    2. **기술성(Technical)**: {job_title} 전문가다운 전문 용어(예: 컴포넌트 화, 사용성 테스트, 그리드 등)를 사용했는가?
    3. **태도(Attitude)**: 협업 과정에서의 유연함과 문제 해결 의지가 느껴지는가?

    반드시 아래 JSON 구조로 응답하세요:
    {{
        "evaluation_score": 0~100 사이의 정수,
        "logical_feedback": "논리 구조 피드백 🙂",
        "technical_feedback": "기술적 전문성 보완점 🛠️",
        "attitude_feedback": "표현의 구체성 조언 ✨",
        "next_tail_question": "답변 내용 중 논리적 허점을 파고들거나 더 구체적인 기술 구현 방법을 묻는 날카로운 꼬리 질문"
    }}
    """
    messages = [{"role": "user", "content": prompt}]
    result = _call_openai(messages, {"type": "json_object"})
    return json.loads(result)

# --- [6. 4번 미션: 음성 피드백 분석 로직] ---
def analyze_speech_metrics(transcript: str, duration_seconds: float) -> dict:
    """말 속도 및 채움말 분석"""
    if duration_seconds <= 0: return {"speed_status": "측정 불가"}
    
    char_count = len(re.sub(r"\s+", "", transcript))
    cpm = (char_count / duration_seconds) * 60
    
    if cpm > 300:
        status = "매우 빠름"; feedback = "조금만 천천히 말씀해 보세요! 🐌"
    elif cpm < 150:
        status = "조금 느림"; feedback = "조금 더 탄력 있게 말씀하시면 좋을 것 같아요! ⚡"
    else:
        status = "적절함"; feedback = "말의 속도가 아주 적절해요! 👍"
        
    fillers = ["음", "어", "그", "저기", "막"]
    filler_count = sum(transcript.count(f) for f in fillers)
    filler_feedback = f"채움말을 {filler_count}회 사용하셨어요. 전문성을 위해 조금 더 줄여보세요."
    
    return {
        "chars_per_min": int(cpm),
        "speed_status": status,
        "speed_feedback": feedback,
        "filler_count": filler_count,
        "filler_feedback": filler_feedback
    }