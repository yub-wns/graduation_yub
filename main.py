from pdf_manager import extract_text_from_pdf
from ai_editor import ResumeEditor
from hrd_api import get_job_competency
import os

def main():
    file_path = "sample02.pdf" #
    if not os.path.exists(file_path):
        print("❌ 파일을 찾을 수 없습니다.")
        return

    editor = ResumeEditor()
    print("📄 데이터 분석가 관점에서 이력서를 정밀 분석 중...")
    text = extract_text_from_pdf(file_path) #
    
    print("🌐 최신 산업 표준(NCS) 직무 역량을 수집합니다...")
    ncs_info = get_job_competency("데이터분석") #
    
    print("🧠 분석 데이터 기반 맞춤형 로드맵을 설계 중입니다...")
    final_report = editor.analyze_student_career(text, ncs_info)
    
    # 최종 결과 출력 (준엽님이 요청하신 흐름 적용)
    print("\n" + "="*70)
    print(" 📊 TUK 컴퓨터공학부 데이터 분석가 전문 커리어 리포트") #
    print("="*70)
    print(final_report)
    print("\n" + "="*70)
    print("✅ 분석이 완료되었습니다. 이 리포트를 기반으로 취업 준비를 시작하세요!")

if __name__ == "__main__":
    main()
