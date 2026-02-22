#pdfplumber 텍스트 추출

from io import BytesIO
import pdfplumber

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    texts: list[str] = []
    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                texts.append(t)
    return "\n\n".join(texts).strip()