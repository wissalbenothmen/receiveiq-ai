"""Phase B — voice receiving-clerk inspection ↔ PO + Receipt + Discrepancy + Damage + ColdChain.

Per the PDF spec for project_08 (ReceiveIQ AI):
    "Cross-references the clerk's verbal inspection note against the existing
     ShipmentReceipt + PO line quantities + recorded Discrepancies +
     DamageAssessments + ColdChain temperature log. Flags qty drift between
     voice and PO/receipt, missing damage call-outs, unrecorded cold-chain
     breaches, missing GTIN/barcode verification, voice-stated decision."
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional


_QTY_RE = re.compile(
    r"\b(\d{1,5}(?:[,\s]\d{3})*(?:\.\d+)?)\s*"
    r"(?:cartons?|boxes?|cases?|pallets?|units?|each|EA|skids?|pieces?|pcs?)\b",
    re.IGNORECASE,
)
_PO_RE = re.compile(r"\bPO\s+(\w+)\b|\bpurchase\s+order\s+(\w+)\b", re.IGNORECASE)
_TEMP_RE = re.compile(
    r"\b(-?\d{1,2}(?:\.\d+)?)\s*(?:°|degrees?)\s*(C|Celsius|F|Fahrenheit)?\b",
    re.IGNORECASE,
)

_RISK_PATTERNS: Dict[str, List[str]] = {
    "damage_call": [
        r"\b(crushed|dented|broken|shattered|leaking|punctured|water[-\s]?damaged|wet)\b",
        r"\b(damaged?\s+in\s+transit|tampered|seal\s+broken)\b",
    ],
    "cold_chain_breach": [
        r"\b(cold\s+chain\s+breach|temp(erature)?\s+excursion|reefer\s+(failure|breach|warm))\b",
        r"\b(out\s+of\s+temp\s+range|above\s+(threshold|limit))\b",
        r"\bperishable\s+(risk|damage|loss)\b",
    ],
    "barcode_gtin_issue": [
        r"\b(barcode\s+(mismatch|unreadable|missing|wrong))\b",
        r"\b(gtin\s+(mismatch|invalid|missing|doesn'?t\s+match))\b",
        r"\b(sscc\s+(missing|invalid))\b",
    ],
    "barcode_gtin_ok": [
        r"\b(gtin\s+(barcode\s+)?(on\s+the\s+labels\s+)?(matches?|verified)|barcode\s+(matches|scans|verified))\b",
    ],
    "missing_paperwork": [
        r"\b(no\s+(bol|packing\s+list|invoice)|missing\s+(bol|packing\s+list|invoice|documents))\b",
    ],
    "vendor_mismatch": [
        r"\b(wrong\s+vendor|vendor\s+(name\s+)?(doesn'?t\s+match|mismatch))\b",
    ],
    "decision_accept": [
        r"\b(accept(ing|ed)?|cleared|good\s+to\s+receive)\b",
    ],
    "decision_accept_with_reserve": [
        r"\baccept(?:ing|ed|s)?\s+with\s+reserve\b",
        r"\bconditional\s+acceptance\b",
    ],
    "decision_reject": [
        r"\b(reject(ing|ed)?\s+this\s+shipment|do\s+not\s+receive|refuse(d)?\s+receipt)\b",
    ],
}


def _find(text: str, patterns: List[str]) -> List[str]:
    if not text:
        return []
    out: list[str] = []
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            start = max(0, m.start() - 20)
            end = min(len(text), m.end() + 50)
            span = text[start:end].strip()
            if span and span not in out:
                out.append(span)
    return out[:3]


def detect_voice_signals(transcript: str) -> Dict[str, List[str]]:
    return {k: ev for k, p in _RISK_PATTERNS.items() if (ev := _find(transcript, p))}


def extract_voice_quantities(transcript: str) -> List[Dict[str, Any]]:
    """Extract every '<n> cartons/boxes/units/...' mentioned in voice."""
    out: list[dict] = []
    if not transcript:
        return out
    for m in _QTY_RE.finditer(transcript):
        try:
            qty = float(m.group(1).replace(",", "").replace(" ", ""))
        except ValueError:
            continue
        out.append({"qty": qty, "context": m.group(0).lower()})
    return out


def extract_voice_temperatures(transcript: str) -> List[Dict[str, Any]]:
    out: list[dict] = []
    if not transcript:
        return out
    for m in _TEMP_RE.finditer(transcript):
        try:
            value = float(m.group(1))
        except ValueError:
            continue
        unit = (m.group(2) or "C").upper()[0]  # default C
        out.append({"value": value, "unit": unit})
    return out


def detect_qty_drift(
    voice_quantities: List[Dict[str, Any]],
    receipt_lines: List[Dict[str, Any]],
    po_lines: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """If voice cites N cartons and PO total or receipt total disagrees by more than 1, flag."""
    if not voice_quantities:
        return None
    voice_total = sum(v["qty"] for v in voice_quantities if v["qty"] >= 1)
    if voice_total <= 0:
        return None
    receipt_total = sum((r.get("received_quantity") or 0) for r in receipt_lines)
    po_total = sum((p.get("quantity") or p.get("ordered_quantity") or 0) for p in po_lines)
    if receipt_total <= 0 and po_total <= 0:
        return None
    # Compare voice to whichever side has data
    if po_total > 0 and abs(voice_total - po_total) >= 1:
        return {
            "type": "qty_drift_voice_vs_po",
            "voice_total": voice_total,
            "po_total": po_total,
            "delta": round(voice_total - po_total, 2),
            "severity": "high" if abs(voice_total - po_total) / po_total > 0.05 else "medium",
            "note": (
                f"Voice cites {voice_total:g} units; PO total is {po_total:g}. "
                "Open a Discrepancy row for the variance + flag the carrier."
            ),
        }
    if receipt_total > 0 and abs(voice_total - receipt_total) >= 1:
        return {
            "type": "qty_drift_voice_vs_receipt",
            "voice_total": voice_total,
            "receipt_total": receipt_total,
            "delta": round(voice_total - receipt_total, 2),
            "severity": "medium",
            "note": (
                f"Voice cites {voice_total:g} units; receipt total is {receipt_total:g}. "
                "Re-scan + reconcile before WMS sync."
            ),
        }
    return None


def detect_missing_damage_record(
    voice_signals: Dict[str, List[str]],
    damage_assessments: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Voice flagged damage but no DamageAssessment row exists."""
    if "damage_call" not in voice_signals:
        return None
    if damage_assessments:
        return None
    return {
        "type": "missing_damage_record",
        "evidence": voice_signals["damage_call"][:2],
        "severity": "high",
        "note": (
            "Voice flagged damaged units but no DamageAssessment row is on file. "
            "Open one + capture photos before WMS putaway."
        ),
    }


def detect_unrecorded_cold_chain_breach(
    voice_signals: Dict[str, List[str]],
    cold_chain_records: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    if "cold_chain_breach" not in voice_signals:
        return None
    breached = [
        c for c in cold_chain_records
        if (c.get("status") or "").lower() in {"breach", "breached", "excursion"}
    ]
    if breached:
        return None
    return {
        "type": "unrecorded_cold_chain_breach",
        "evidence": voice_signals["cold_chain_breach"][:2],
        "severity": "critical",
        "note": (
            "Voice flagged a cold-chain temperature excursion but no ColdChainRecord "
            "has BREACH status. Log breach + flag perishable lot for quarantine."
        ),
    }


def detect_decision(signals: Dict[str, List[str]]) -> str:
    if "decision_reject" in signals:
        return "reject"
    if "decision_accept_with_reserve" in signals:
        return "accept_with_reserve"
    if "decision_accept" in signals:
        return "accept"
    return "unspecified"


class ReceivingVoiceAnalyzer:
    def __init__(self) -> None:
        self.mock_mode = (
            os.environ.get("MOCK_FRAUD_GPT", "").lower() in {"1", "true", "yes"}
            or not os.environ.get("OPENAI_API_KEY")
        )

    async def analyze(
        self,
        transcript: str,
        receipt: Dict[str, Any],
        receipt_lines: List[Dict[str, Any]],
        po_lines: List[Dict[str, Any]],
        damage_assessments: List[Dict[str, Any]],
        cold_chain_records: List[Dict[str, Any]],
        discrepancies: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if not (transcript or "").strip():
            return {
                "mode": "no_transcript",
                "voice_signals": {},
                "voice_quantities": [],
                "voice_temperatures": [],
                "qty_drift": None,
                "missing_damage_record": None,
                "unrecorded_cold_chain_breach": None,
                "decision": "unspecified",
                "talking_points": [],
            }

        signals = detect_voice_signals(transcript)
        v_qtys = extract_voice_quantities(transcript)
        v_temps = extract_voice_temperatures(transcript)
        qty_drift = detect_qty_drift(v_qtys, receipt_lines, po_lines)
        missing_damage = detect_missing_damage_record(signals, damage_assessments or [])
        missing_cold = detect_unrecorded_cold_chain_breach(signals, cold_chain_records or [])
        decision = detect_decision(signals)

        talking_points: list[dict] = []
        if missing_cold:
            talking_points.append({
                "topic": "cold_chain",
                "severity": "critical",
                "point": missing_cold["note"],
            })
        if missing_damage:
            talking_points.append({
                "topic": "damage_record",
                "severity": "high",
                "point": missing_damage["note"],
            })
        if qty_drift:
            talking_points.append({
                "topic": "qty_drift",
                "severity": qty_drift.get("severity", "medium"),
                "point": qty_drift["note"],
            })
        if "barcode_gtin_issue" in signals:
            talking_points.append({
                "topic": "barcode_gtin_issue",
                "severity": "high",
                "point": (
                    "Voice flagged barcode/GTIN issue — block putaway until labels are "
                    "verified + a Discrepancy row is opened."
                ),
            })
        if "missing_paperwork" in signals:
            talking_points.append({
                "topic": "missing_paperwork",
                "severity": "medium",
                "point": (
                    "Voice flagged missing documents (BOL / packing list / invoice) — "
                    "request from carrier before WMS sync."
                ),
            })
        if "vendor_mismatch" in signals:
            talking_points.append({
                "topic": "vendor_mismatch",
                "severity": "high",
                "point": "Voice flagged vendor mismatch — verify against PO before acceptance.",
            })
        if decision == "reject":
            talking_points.append({
                "topic": "decision_reject",
                "severity": "critical",
                "point": "Clerk REJECTED shipment — set receipt.status=REJECTED and notify vendor.",
            })
        elif decision == "accept_with_reserve":
            talking_points.append({
                "topic": "decision_accept_with_reserve",
                "severity": "medium",
                "point": "Clerk accepted WITH RESERVE — Discrepancy + holdback expected before WMS sync.",
            })
        elif decision == "accept":
            talking_points.append({
                "topic": "decision_accept",
                "severity": "info",
                "point": "Clerk accepted shipment — proceed to putaway.",
            })
        if not talking_points:
            talking_points.append({
                "topic": "summary",
                "severity": "info",
                "point": "Voice inspection consistent with receipt + PO + cold chain state.",
            })

        return {
            "mode": "deterministic",
            "voice_signals": signals,
            "voice_quantities": v_qtys,
            "voice_temperatures": v_temps,
            "qty_drift": qty_drift,
            "missing_damage_record": missing_damage,
            "unrecorded_cold_chain_breach": missing_cold,
            "decision": decision,
            "talking_points": talking_points,
        }
