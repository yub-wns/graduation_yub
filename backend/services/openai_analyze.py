import json
import re
from openai import OpenAI
from backend.core.config import settings

client = OpenAI(api_key=settings.OPENAI_API_KEY)

def analyze(resume_text, cover_text, has_resume, has_cover, job_title):
    prompt = f"""
    당신은 NCS 기반 전문 채용 컨설턴트입니다. 사용자의 희망 직무인 '{job_title}'의 역량 기준을 바탕으로 분석하세요.
    응답 JSON 구조:
    {{
        "resume": {{ "summary": "요약", "strengths": [], "missing_skills": [], "score": 0 }},
        "cover_letter": {{
            "rewrite_suggestions": [{{ "before": "", "after": "", "reason": "전문 근거", "tip": "{job_title} 팁" }}],
            "professional_tips": "{job_title} 직무 역량 강화를 위한 전문 조언 및 데이터 소스 추천",
            "score": 0
        }},
        "total_score": 0,
        "job_specific_feedback": "{job_title} 직무 적합성 총평"
    }}
    """
    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_MODEL, messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"}
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        print(f"❌ 분석 AI 에러: {e}")
        return {"total_score": 0, "job_specific_feedback": "분석 중 오류가 발생했습니다."}

def generate_questions(analysis_result: dict, job_title: str) -> list:
    prompt = f"희망 직무 '{job_title}' 분석 결과 {json.dumps(analysis_result)}를 바탕으로 면접 질문 5개를 만드세요."
    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_MODEL, messages=[{"role": "user", "content": prompt}]
        )
        content = response.choices[0].message.content.strip()
        return re.findall(r'\d+\.\s*(.*)', content)[:5]
    except Exception as e:
        print(f"❌ 질문 생성 에러: {e}")
        return [f"{job_title} 실무 역량에 대해 설명해주세요."] * 5

def evaluate_answer(question: str, answer: str, job_title: str, history: list = None) -> dict:
    history_str = "\n".join([f"Q: {h['q']}, A: {h['a']}" for h in history]) if history else ""
    prompt = f"직무: {job_title} / 이전 맥락: {history_str} / 질문: {question} / 답변: {answer}. 평가 및 다음 꼬리 질문(next_question) JSON 응답."
    try:
        response = client.chat.completions.create(
            model=settings.OPENAI_MODEL, messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"}
        )
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        print(f"❌ 평가 AI 에러: {e}")
        return {"evaluation": "평가 오류", "next_question": "면접을 종료합니다."}