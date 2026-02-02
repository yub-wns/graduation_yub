from pdf_manager import extract_text_from_pdf
from ai_editor import ResumeEditor
import os

def main():
    # 1. 분석할 파일 경로 설정 (폴더 내 실제 파일명과 100% 일치해야 함)
    # image_98c575.png에서 확인된 '이력서 샘플 1.pdf'를 기본으로 설정했습니다.
    pdf_file_path = "이력서 샘플 1.pdf" 
    
    # 2. 파일 존재 여부 확인 (FileNotFoundError 방지)
    if not os.path.exists(pdf_file_path):
        print(f"❌ 에러: '{pdf_file_path}' 파일을 찾을 수 없습니다.")
        print("graduation_yub 폴더 안에 PDF 파일이 있는지, 이름에 공백이 포함되었는지 확인하세요.")
        return

    # 3. 엔진 및 모듈 초기화
    editor = ResumeEditor()
    
    # 4. 데이터 분석 파이프라인 실행
    print(f"🚀 '{pdf_file_path}' 기반 AI 분석 파이프라인을 가동합니다...")
    print("-" * 50)
    
    # [1단계] PDF에서 데이터 추출 (pdf_manager.py 활용)
    # UI 개발자로서의 핵심 경험(카페 앱 등)을 텍스트로 읽어옵니다.
    extracted_text = extract_text_from_pdf(pdf_file_path)
    
    # [2단계] AI 전문 첨삭 (ai_editor.py - gpt-4o 연동)
    # 성과 중심의 문체로 다듬어진 텍스트를 생성합니다.
    print("🧠 GPT-4o가 문장을 전문적으로 다듬는 중입니다...")
    refined_text = editor.refine_resume(extracted_text)
    
    # [3단계] AI 역량 추천 (ai_editor.py - 중복 제거 프롬프트 적용)
    # 부족한 스킬셋(Figma, Framer 등)을 분석하여 리포트를 생성합니다.
    print("🔍 취약점 분석 및 맞춤형 역량 추천 리포트를 생성합니다...")
    recommendations = editor.get_recommendations(extracted_text)
    
    # 5. 최종 결과 출력 (시연 시 가독성을 위해 별표 구분선을 사용했습니다)
    print("\n" + " ★" * 55)
    print(" 1. AI 전문 첨삭 결과 (직무 최적화)")
    print(" ★" * 55)
    print(refined_text)
    
    print("\n" + " ★" * 55)
    print(" 2. AI 역량 추천 리포트)")
    print(" ★" * 55)
    print(recommendations)
    print(" ★" * 55)
    
    print("\n✅ 모든 프로세스가 성공적으로 완료되었습니다.")

if __name__ == "__main__":
    main()