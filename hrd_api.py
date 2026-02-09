import requests
import os
from urllib.parse import unquote
from dotenv import load_dotenv

load_dotenv()

def get_job_competency(keyword="데이터분석"):
    base_url = "https://api.odcloud.kr/api/15083321/v1/uddi:d6120556-7544-44ee-ac57-8fa979a60247"
    auth_key = unquote(os.getenv("HRD_NET_API_KEY"))

    params = {"page": 1, "perPage": 5, "serviceKey": auth_key}

    try:
        response = requests.get(base_url, params=params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            items = data.get('data', [])
            skills = [item.get('명칭') for item in items if item.get('명칭')]
            return "\n".join([f"- {s}" for s in skills])
        return "NCS 실무 표준 데이터 수집 대기 중..."
    except:
        return "데이터 분석 실무 역량: 데이터 전처리, 통계 가설 검정, 시각화 보고서 작성"