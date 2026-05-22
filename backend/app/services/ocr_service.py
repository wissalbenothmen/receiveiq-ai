from __future__ import annotations
from typing import Any
from app.config import get_settings

settings = get_settings()

OCR_CONFIDENCE_THRESHOLD = 0.85


def _empty_bol() -> dict[str, Any]:
    return {
        "shipper": None, "consignee": None, "pro_number": None, "carrier": None,
        "commodity_codes": [], "weights": None, "piece_count": None,
        "bol_number": None, "confidence": 0.0, "low_confidence_fields": [],
    }


def _empty_packing_list() -> dict[str, Any]:
    return {"line_items": [], "total_lines": 0, "confidence": 0.0, "low_confidence_fields": []}


async def extract_bill_of_lading(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Extract BOL fields via Azure Document Intelligence."""
    if not settings.AZURE_DI_ENDPOINT or not settings.AZURE_DI_KEY:
        return _empty_bol()
    try:
        from azure.ai.formrecognizer import DocumentAnalysisClient
        from azure.core.credentials import AzureKeyCredential

        client = DocumentAnalysisClient(
            endpoint=settings.AZURE_DI_ENDPOINT,
            credential=AzureKeyCredential(settings.AZURE_DI_KEY),
        )
        poller = client.begin_analyze_document("prebuilt-document", file_bytes)
        result = poller.result()

        extracted: dict[str, Any] = {}
        low_conf = []
        for doc in (result.documents or []):
            for field_name, field in (doc.fields or {}).items():
                if field.confidence and field.confidence < OCR_CONFIDENCE_THRESHOLD:
                    low_conf.append(field_name)
                extracted[field_name.lower()] = field.content

        return {
            "shipper": extracted.get("shipperinformation") or extracted.get("shipper"),
            "consignee": extracted.get("consigneeinformation") or extracted.get("consignee"),
            "pro_number": extracted.get("pronumber") or extracted.get("pro_number"),
            "carrier": extracted.get("carrier"),
            "commodity_codes": [],
            "weights": extracted.get("weight"),
            "piece_count": extracted.get("pieces"),
            "bol_number": extracted.get("bolnumber") or extracted.get("bol_number"),
            "confidence": getattr(result, "confidence", 0.9),
            "low_confidence_fields": low_conf,
        }
    except Exception as exc:
        return {**_empty_bol(), "error": str(exc)}


async def extract_packing_list(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Extract packing list line items via Azure Document Intelligence."""
    if not settings.AZURE_DI_ENDPOINT or not settings.AZURE_DI_KEY:
        return _empty_packing_list()
    try:
        from azure.ai.formrecognizer import DocumentAnalysisClient
        from azure.core.credentials import AzureKeyCredential

        client = DocumentAnalysisClient(
            endpoint=settings.AZURE_DI_ENDPOINT,
            credential=AzureKeyCredential(settings.AZURE_DI_KEY),
        )
        poller = client.begin_analyze_document("prebuilt-invoice", file_bytes)
        result = poller.result()

        line_items = []
        low_conf = []
        for doc in (result.documents or []):
            items_field = (doc.fields or {}).get("Items")
            if not items_field:
                continue
            for item in (items_field.value or []):
                fields = item.value or {}
                line_items.append({
                    "description": fields.get("Description", {}).content if hasattr(fields.get("Description", {}), "content") else None,
                    "sku": fields.get("ProductCode", {}).content if hasattr(fields.get("ProductCode", {}), "content") else None,
                    "quantity": fields.get("Quantity", {}).value if hasattr(fields.get("Quantity", {}), "value") else None,
                    "uom": "EA",
                    "unit_price": fields.get("UnitPrice", {}).value_currency.amount if hasattr(fields.get("UnitPrice", {}), "value_currency") else None,
                })

        return {
            "line_items": line_items,
            "total_lines": len(line_items),
            "confidence": 0.9,
            "low_confidence_fields": low_conf,
        }
    except Exception as exc:
        return {**_empty_packing_list(), "error": str(exc)}


async def transcribe_voice_note(audio_bytes: bytes, filename: str) -> str:
    """Transcribe voice SKU entry using OpenAI Whisper."""
    if not settings.OPENAI_API_KEY:
        return ""
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        import io
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = filename
        result = await client.audio.transcriptions.create(
            model=settings.WHISPER_MODEL,
            file=audio_file,
            language="en",
        )
        return result.text
    except Exception:
        return ""
