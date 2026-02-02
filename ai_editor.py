import openai
import os
from dotenv import load_dotenv

load_dotenv()

class ResumeEditor:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = openai.OpenAI(api_key=self.api_key)

    def refine_resume(self, original_text):
        """전문적인 첨삭 결과 생성"""
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "한국공학대학교(TUK) 학생 전문 IT 커리어 컨설턴트입니다."},
                    {"role": "user", "content": f"다음 내용을 UI 개발자 직무에 맞춰 전문적으로 다듬어줘. 군더더기 없이 깔끔하게 작성해: {original_text}"}
                ]
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"❌ 첨삭 에러: {str(e)}"

    def get_recommendations(self, original_text):
        """중복 없는 고퀄리티 역량 추천 리포트 생성"""
        try:
            # 프롬프트를 세분화하여 중복 발생을 차단했습니다.
            prompt = f"""
            너는 IT 채용 담당자야. 아래 이력서를 읽고 '보완/수정/추천' 항목에 대해 피드백을 줘.
            
            [핵심 규칙]:
            - 각 항목은 반드시 1개의 핵심 메시지만 담을 것.
            - 동일한 조언(예: 성과 구체화)을 여러 번 반복하지 말 것.
            - 전문적인 톤을 유지하고, 예시 문장을 하나씩만 포함할 것.
            
            [작성 가이드]:
            1. [보완할 부분]: 내용상 가장 크게 누락된 부분 하나를 지적.
            2. [수정할 부분]: 가장 어색한 표현 하나를 골라 '수정 전 -> 수정 후'로 제시.
            3. [추천 역량]: UI 개발 직군에서 준엽님에게 지금 가장 필요한 기술 스택 3가지만 추천.
            
            [이력서 내용]:
            {original_text}
            """
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "system", "content": "핵심만 짚어주는 채용 전문가입니다."},
                          {"role": "user", "content": prompt}]
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"❌ 추천 에러: {str(e)}"