import json
from openai import OpenAI
from backend.core.config import settings

client = OpenAI(api_key=settings.OPENAI_API_KEY)

def analyze(resume_text, cover_text, has_resume, has_cover):
    prompt = f"""
    당신은 NCS 기반 데이터 분석 직무 전문가입니다. 아래 문서를 분석하여 JSON으로 응답하세요.
    이력서: {resume_text} / 자소서: {cover_text}
    응답 형식: {{"resume": {{...}}, "cover_letter": {{ "rewrite_suggestions": [...] }}, "total_score": 0}}
    """
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)

def generate_questions(analysis_result: dict) -> list:
    """분석 데이터를 바탕으로 질문 5개 생성"""
    prompt = f"아래 분석 결과를 바탕으로 데이터 분석가 면접 질문 5개를 만드세요: {json.dumps(analysis_result)}"
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}]
    )
    content = response.choices[0].message.content.strip()
    # 숫자나 대시로 시작하는 줄만 추출
    return [q.strip() for q in content.split('\n') if q.strip()][:5]

def evaluate_and_followup(question: str, answer: str, history: list = None) -> dict:
    history_str = "\n".join([f"Q: {h['q']}, A: {h['a']}" for h in history]) if history else ""
    prompt = f"""
    이전 대화: {history_str}
    질문: {question} / 답변: {answer}
    평가와 다음 꼬리 질문을 JSON으로 응답하세요. 필드: evaluation, score, next_question, improvement
    """
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )
    return json.loads(response.choices[0].message.content)