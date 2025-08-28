import re
from typing import Union
from google.cloud import documentai
from google.oauth2 import service_account
from dataclasses import dataclass
from src.detectors.base_detector import BaseDetector
from src.core.data_models import DocumentType, DetectionResult

class TripleInvoiceDetector(BaseDetector):
    """三聯式發票檢測器"""
    
    def __init__(self, confidence_threshold: float = 0.6, margin: float = 0.10):
        super().__init__(confidence_threshold)
        self.margin = margin
        self.kw_title = [r"三聯式", r"統一\s*發票\s*（?\s*三聯式\s*）?"]
        self.re_section = re.compile(r"第\s*([一二三四五六七八九十0-9]+)\s*聯")
    
    def detect(self, document: Union[documentai.Document, str]) -> DetectionResult:
        """檢測是否為三聯式發票"""
        if isinstance(document, str):
            # 如果傳入的是路徑，需要先處理文件
            doc = self._process_image(document)
        else:
            doc = document
            
        return self._detect_triplicate(doc)
    
    def _process_image(self, image_path: str) -> documentai.Document:
        """處理圖片並返回 Document 物件"""
        from config.settings import settings
        
        creds = service_account.Credentials.from_service_account_file(
            settings.document_ai.credentials_path
        )
        
        client = documentai.DocumentProcessorServiceClient(credentials=creds)
        name = client.processor_path(
            settings.document_ai.project_id, 
            settings.document_ai.location, 
            settings.document_ai.processor_id
        )
        
        with open(image_path, "rb") as f:
            mime_type = "application/pdf" if image_path.lower().endswith(".pdf") else "image/png"
            raw = documentai.RawDocument(content=f.read(), mime_type=mime_type)
        
        resp = client.process_document(
            request=documentai.ProcessRequest(name=name, raw_document=raw)
        )
        return resp.document
    
    def _which_corner_norm(self, poly, margin=0.10):
        """判斷文字在頁面的哪個角落"""
        xs = [v.x for v in poly.normalized_vertices]
        ys = [v.y for v in poly.normalized_vertices]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        
        left = x_min <= margin
        right = x_max >= 1 - margin
        top = y_min <= margin
        bottom = y_max >= 1 - margin
        
        if top and left: return "左上角"
        if top and right: return "右上角"
        if bottom and left: return "左下角"
        if bottom and right: return "右下角"
        if top or bottom or left or right: return "邊緣"
        return None
    
    def _layout_text(self, doc, layout):
        """提取 layout 中的文字"""
        s = []
        for seg in layout.text_anchor.text_segments:
            st = int(seg.start_index) if seg.start_index else 0
            en = int(seg.end_index)
            s.append(doc.text[st:en])
        return "".join(s)
    
    def _detect_triplicate(self, doc: documentai.Document) -> DetectionResult:
        """執行三聯式發票檢測邏輯"""
        title_score, corner_score = 0.0, 0.0
        evidence = []
        
        # A) 整頁全文關鍵字檢測
        full_text = doc.text or ""
        for kw in self.kw_title:
            if re.search(kw, full_text):
                title_score += 0.6
                evidence.append({
                    "text": "…（整頁命中）",
                    "rule": "TITLE:三聯式",
                    "corner": None
                })
        
        # B) 行層級尋找「第X聯」+ 角落檢測
        for page in doc.pages:
            for line in page.lines:
                t = self._layout_text(doc, line.layout).replace(" ", "")
                if self.re_section.search(t):
                    corner = self._which_corner_norm(
                        line.layout.bounding_poly, 
                        margin=self.margin
                    )
                    corner_score += 0.5
                    
                    if corner in {"左上角", "右上角", "左下角", "右下角"}:
                        corner_score += 0.3
                    elif corner == "邊緣":
                        corner_score += 0.15
                        
                    evidence.append({
                        "text": t,
                        "rule": "SECTION:第X聯",
                        "corner": corner
                    })
        
        score = min(1.0, title_score + corner_score)
        is_triplicate = score >= self.confidence_threshold
        
        document_type = DocumentType.TRIPLE_INVOICE if is_triplicate else DocumentType.UNKNOWN
        
        return DetectionResult(
            document_type=document_type,
            confidence_score=round(score, 2),
            evidence=evidence,
            metadata={"title_score": title_score, "corner_score": corner_score}
        )