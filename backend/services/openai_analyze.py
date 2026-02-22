import json
from openai import OpenAI
from backend.core.config import settings

# OpenAI 클라이언트 초기화
client = OpenAI(api_key=settings.OPENAI_API_KEY)

def analyze(resume_text, cover_text, has_resume, has_cover):
    """기존 이력서/자기소개서 분석 로직 (기존 코드 유지)"""
    prompt = f"""
    당신은 전문 채용 컨설턴트입니다. 다음 데이터를 분석하여 JSON 형식으로 응답하세요.
    - 이력서: {resume_text if has_resume else "없음"}
    - 자기소개서: {cover_text if has_cover else "없음"}
    
    데이터 분석가 직무에 맞춰 역량 점수(score), 강점(strengths), 부족한 스킬(missing_skills), 
    로드맵(roadmap), 문장 수정 제안(rewrite_suggestions)을 포함하세요.
    """
    
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "system", "content": "You are a helpful career coach."},
                  {"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)


# --- [신규 추가] 면접 질문 생성 로직 ---

def generate_questions(analysis_result: dict) -> list:
    """분석 결과를 바탕으로 데이터 분석가 면접 질문 5개를 생성합니다."""
    prompt = f"""
    당신은 데이터 분석가 채용 면접관입니다. 아래 분석 결과를 바탕으로 지원자에게 던질 '날카로운' 면접 질문 5개를 만드세요.
    
    분석 결과 요약: {json.dumps(analysis_result, ensure_ascii=False)}
    
    지침:
    1. 지원자가 가진 '강점'을 검증할 수 있는 질문 2개.
    2. 지원자에게 부족한 'Missing Skills'를 어떻게 보완할지 묻는 질문 2개.
    3. 데이터 분석가로서의 가치관을 묻는 인성 질문 1개.
    4. 한국어로 응답하며, 질문만 리스트 형태로 반환하세요.
    """
    
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "system", "content": "You are a professional interviewer."},
                  {"role": "user", "content": prompt}]
    )
    
    # 응답 텍스트를 줄 단위로 분리하여 리스트로 만듭니다.
    questions = [q.strip() for q in response.choices[0].message.content.strip().split('\n') if q.strip()]
    return questions[:5]


# --- [신규 추가] 답변 평가 로직 ---

def evaluate_answer(question: str, answer: str) -> dict:
    """사용자의 답변을 평가하여 피드백과 점수를 제공합니다."""
    prompt = f"""
    면접 질문: {question}
    지원자 답변: {answer}
    
    위 답변을 데이터 분석 전문가 관점에서 평가하여 JSON 형식으로 응답하세요.
    필드:
    - evaluation: 답변의 논리성과 직무 적합성 피드백
    - score: 0~100점 사이의 점수
    - logic_score: 논리력 점수
    - job_score: 직무 이해도 점수
    - improvement: 더 나은 답변을 위한 구체적인 수정 방향
    """
    
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "system", "content": "You are a senior data analyst evaluator."},
                  {"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)