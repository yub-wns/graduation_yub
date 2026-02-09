import openai

class JobAI:
    def __init__(self, api_key):
        # 데모 버전에서는 실제 API를 호출하지 않으므로 키가 없어도 에러가 나지 않도록 설정합니다.
        self.client = None 

    # 1. 이력서 스킬 갭 분석 (실제 로직 - 무료)
    def check_skill_gap(self, user_skills, required_skills):
        user_set = set(user_skills)
        req_set = set(required_skills)
        missing = list(req_set - user_set)
        match_rate = (len(user_set & req_set) / len(req_set)) * 100
        return missing, round(match_rate, 2)

    # 2. 자기소개서 역량 분석 (데모용 가상 응답)
    def analyze_with_gpt(self, user_text, target_value):
        # 실제 API 호출 대신 GPT가 대답할 법한 내용을 리턴합니다.
        demo_response = f"""
[GPT 분석 결과]
- 적합도 점수: 88점
- 핵심 가치 부합도: '높음' ({target_value} 관련 키워드 검출됨)
- 피드백: 사용자의 협업 경험이 구체적으로 잘 기술되어 있습니다. 
  다만, 갈등 상황에서 본인이 수행한 구체적인 중재 방안을 한 문장 더 보완한다면 
  완벽한 자기소개서가 될 것입니다.
        """
        return demo_response.strip()