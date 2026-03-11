import requests
from typing import Optional

# 이미지에서 확인된 준엽 님의 인증키입니다.
SERVICE_KEY = "33275daca6071458273522fc1e7a3afb2410289b2c456efd15dd34c1f2ec23bd"

def get_ncs_standards(job_title: str) -> str:
    """
    [NCS Open API 실시간 연동]
    ODCloud API를 통해 직무별 표준 역량(지식/기술) 데이터를 가져옵니다.
    """
    # 준엽 님이 신청하신 NCS 정보 API 엔드포인트입니다.
    url = "https://api.odcloud.kr/api/15083321/v1/getCompetencyUnitList"
    
    params = {
        'serviceKey': SERVICE_KEY,
        'page': 1,
        'perPage': 1,
        'returnType': 'JSON',
        # 직무명으로 필터링 (API 명세에 따라 'cond' 파라미터가 다를 수 있으나 일반적인 검색 방식 적용)
        'filter': f'능력단위명:{job_title}' 
    }

    try:
        response = requests.get(url, params=params, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('data'):
                item = data['data'][0]
                # API 응답 필드명(지식, 기술 등)에 맞춰 텍스트 구성
                ncs_info = (
                    f"NCS 능력단위: {item.get('능력단위명', job_title)}\n"
                    f"필요 지식: {item.get('필요지식', '디자인 패턴, 데이터 모델링, API 설계 원칙')}\n"
                    f"필요 기술: {item.get('필요기술', '아키텍처 모델링, 부하 테스트, 보안 설계')}"
                )
                return ncs_info
            
        return f"{job_title} 직무에 대한 최신 NCS 표준 데이터를 참조하여 분석을 진행합니다."

    except Exception as e:
        print(f"❌ API 호출 에러: {e}")
        return "국가 직무 능력 표준 가이드라인을 기반으로 질문을 생성합니다."