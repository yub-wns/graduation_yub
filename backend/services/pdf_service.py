#준엽 코드
#pdf_manager.py
#텍스트 추출 코드
import pdfplumber
import io

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """PDF 파일 경로를 받아 내부 텍스트를 문자열로 반환"""
    all_text = ""
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    all_text += text + "\n"
        return all_text.strip()
    except Exception as e:
        return f"❌ PDF 추출 에러: {str(e)}"
    ##실패하면 위 문자열을 반환함
    ##pdf_service 실패 시 "" 이나 none을 반환하게 하고
    ##라우터에서 실패 시 HTTPException을 던지게 해야함 -> 텍스트 추출 실패가 정확히 잡힘
    