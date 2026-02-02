import pdfplumber

def extract_text_from_pdf(pdf_path):
    """PDF 파일 경로를 받아 내부 텍스트를 문자열로 반환"""
    all_text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    all_text += text + "\n"
        return all_text.strip()
    except Exception as e:
        return f"❌ PDF 추출 에러: {str(e)}"