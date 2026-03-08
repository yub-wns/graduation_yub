import openai
import os
from dotenv import load_dotenv

load_dotenv()

class ResumeEditor:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = openai.OpenAI(api_key=self.api_key)

    def analyze_student_career(self, text, ncs_data):
        """데이터 분석가 실무 역량 및 자격증 중심 로드맵 생성"""
        prompt = f"""
        너는 한국공학대학교(TUK) 컴퓨터공학 전공생을 위한 '데이터 과학 커리어 전문가'야.
        사용자의 이력서를 분석하여 데이터 분석가로 성공하기 위한 '실무형 전략'을 짜줘.
        
        [입력 데이터]
        - 이력서: {text}
        - NCS 직무 표준: {ncs_data}
        
        [출력 요구사항 ]
        1. **데이터 분석가의 필수 스킬셋**: 이 직무를 위해 준엽님이 반드시 갖춰야 할 하드스킬(Python 라이브러리, SQL 등)과 소프트스킬을 정의해줘.
        2. **실전 중심 학년별 로드맵**: 단순히 수업을 듣는 게 아니라, 어떤 도구(Pandas, Tableau 등)를 익히고 어떤 프로젝트(Kaggle 등)를 해야 하는지 학년별로 구체화해줘.
        3. **자격증 마일스톤**: ADsP, SQLD, 빅데이터분석기사 등 데이터 직무 필수 자격증을 언제 취득해야 할지 시기별로 배치해줘.
        4. **기존 프로젝트 재해석**: 사용자가 수행한 앱 개발 경험을 '데이터 수집 및 인사이트 도출' 관점에서 어떻게 포장할지 조언해줘.
        
        **주의**:  오직 '데이터 분석'에만 집중해.
        """
        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content
