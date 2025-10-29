# parse.py
import pdfplumber
import docx2txt
import io

def extract_text_from_pdffile(uploaded_file):
    """
    uploaded_file: Streamlit UploadedFile object or a file-like object
    Returns the extracted text as a string.
    """
    try:
        # pdfplumber needs bytes -> use BytesIO
        bytes_data = uploaded_file.read()
        with pdfplumber.open(io.BytesIO(bytes_data)) as pdf:
            text_chunks = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_chunks.append(page_text)
            return "\n".join(text_chunks)
    except Exception as e:
        raise RuntimeError(f"PDF extraction failed: {e}")

def extract_text_from_docxfile(uploaded_file):
    """
    Uses docx2txt, which needs a temp filename
    """
    try:
        data = uploaded_file.read()
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
            tmp.write(data)
            tmp.flush()
            txt = docx2txt.process(tmp.name)
        return txt
    except Exception as e:
        raise RuntimeError(f"DOCX extraction failed: {e}")

def extract_text_from_txtfile(uploaded_file):
    raw = uploaded_file.read()
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="ignore")
    return str(raw)

def extract_text(uploaded_file):
    name = uploaded_file.name.lower()
    if name.endswith(".pdf"):
        return extract_text_from_pdffile(uploaded_file)
    elif name.endswith(".docx"):
        return extract_text_from_docxfile(uploaded_file)
    elif name.endswith(".txt"):
        return extract_text_from_txtfile(uploaded_file)
    else:
        raise ValueError("Unsupported file type. Upload PDF, DOCX or TXT.")
