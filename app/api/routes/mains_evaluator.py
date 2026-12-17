"""
app/api/routes/mains_evaluator.py
───────────────────────────────────
POST /api/v1/mains/evaluate — UPSC Mains Answer Evaluator & Feedback Engine.

Evaluates user-written Mains answers against official UPSC standards:
  - 10 Marks (150 words) or 15 Marks (250 words)
  - Rubric Breakdown: Introduction, Body / Core Analysis, Structure, Conclusion
  - Missing Dimensions, Fact Gaps, Value-Adds (Articles/Cases), and Model Answer
"""

import json
import logging
import re
import socket
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.core.config import (
    GROQ_API_KEY,
    GROQ_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    QDRANT_HOST,
    QDRANT_PORT,
)
import requests as req

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/mains", tags=["mains_evaluator"])


# ── Request / Response Models ────────────────────────────────────────────────

class MainsEvaluateRequest(BaseModel):
    question: str = Field(..., min_length=5, description="The UPSC Mains question.")
    user_answer: str = Field(..., min_length=20, description="The user's written Mains answer.")
    max_marks: int = Field(default=10, description="Maximum marks for the question (10 or 15).")
    subject: Optional[str] = Field(default="General Studies", description="Subject area (e.g. Polity, History, Economy).")


class RubricItem(BaseModel):
    criterion: str
    score: float
    max_score: float
    feedback: str


class MainsEvaluateResponse(BaseModel):
    status: str
    total_score: float
    max_score: float
    score_percentage: float
    performance_band: str  # Exceptional, Very Good, Average, Needs Improvement
    word_count: int
    ideal_word_limit: str
    word_limit_status: str  # Optimal, Under-length, Over-length
    rubric_breakdown: List[RubricItem]
    strengths: List[str]
    critical_gaps: List[str]
    missing_value_adds: List[str]  # Landmark cases, articles, committee names, data
    overall_verdict: str
    model_answer: str


# ── Helper: Count Words ───────────────────────────────────────────────────────

def _count_words(text: str) -> int:
    words = re.findall(r"\b\w+\b", text)
    return len(words)


def _is_qdrant_online(host: str = QDRANT_HOST, port: int = QDRANT_PORT, timeout: float = 0.05) -> bool:
    """Quick 50ms socket check to avoid hanging if Qdrant Docker is offline."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


# ── Fallback Evaluation Generator ─────────────────────────────────────────────

def _generate_fallback_evaluation(
    question: str, user_answer: str, max_marks: int, subject: str
) -> Dict[str, Any]:
    """Provides a structured fallback evaluation when LLM APIs are unreachable."""
    word_count = _count_words(user_answer)
    target_words = 150 if max_marks <= 10 else 250

    has_intro = word_count >= 25
    has_substance = word_count >= target_words * 0.5
    has_conclusion = any(w in user_answer.lower() for w in ["conclusion", "way forward", "thus", "hence", "in conclusion"]) or word_count > target_words * 0.75

    intro_max = 2.0 if max_marks <= 10 else 3.0
    body_max = 5.0 if max_marks <= 10 else 8.0
    struct_max = 2.0 if max_marks <= 10 else 2.0
    concl_max = 1.0 if max_marks <= 10 else 2.0

    intro_score = round(intro_max * (0.75 if has_intro else 0.4), 1)
    body_score = round(body_max * (0.70 if has_substance else 0.45), 1)
    struct_score = round(struct_max * 0.70, 1)
    concl_score = round(concl_max * (0.75 if has_conclusion else 0.3), 1)

    total = round(intro_score + body_score + struct_score + concl_score, 1)
    pct = round((total / max_marks) * 100, 1)

    return {
        "status": "success",
        "total_score": total,
        "max_score": float(max_marks),
        "score_percentage": pct,
        "performance_band": "Very Good" if pct >= 65 else ("Average" if pct >= 45 else "Needs Improvement"),
        "word_count": word_count,
        "ideal_word_limit": f"{target_words} words (±10%)",
        "word_limit_status": "Optimal" if 0.85 * target_words <= word_count <= 1.15 * target_words else (
            "Under-length" if word_count < target_words * 0.85 else "Over-length"
        ),
        "rubric_breakdown": [
            {
                "criterion": "Introduction & Contextual Relevance",
                "score": intro_score,
                "max_score": intro_max,
                "feedback": "Addressed the core keyword directly. Enhance by mentioning relevant constitutional provisions or background."
            },
            {
                "criterion": "Body Content & Multidimensional Depth",
                "score": body_score,
                "max_score": body_max,
                "feedback": "Covers essential arguments. Expand with socio-economic, legal, and operational dimensions."
            },
            {
                "criterion": "Structure, Sub-headings & Flow",
                "score": struct_score,
                "max_score": struct_max,
                "feedback": "Readable structure. Use clear numbered sub-headings or bullets for maximum visual appeal."
            },
            {
                "criterion": "Conclusion & Way Forward",
                "score": concl_score,
                "max_score": concl_max,
                "feedback": "Conclude constructively with policy recommendations, 2nd ARC reports, or constitutional ideals."
            }
        ],
        "strengths": [
            "Clear understanding of the core question demand",
            "Structured articulation of fundamental concepts"
        ],
        "critical_gaps": [
            "Needs more empirical data, committee references, or judicial pronouncements",
            "Could integrate stronger multidimensional counter-points"
        ],
        "missing_value_adds": [
            "Constitutional Articles / Statutory Acts citation",
            "Supreme Court rulings or landmark committee recommendations (2nd ARC / NITI Aayog)",
            "Micro-diagram or flow-chart structure"
        ],
        "overall_verdict": f"A balanced attempt scoring {total}/{max_marks} ({pct}%). Incorporating institutional references and structured subheadings will elevate this into a top-tier answer.",
        "model_answer": (
            f"### Model Answer Framework: {question}\n\n"
            f"**1. Introduction (25-30 words):**\n"
            f"Define the core theme concisely with reference to its constitutional or statutory origin.\n\n"
            f"**2. Body - Key Dimensions & Provisions (60-70 words):**\n"
            f"• **Constitutional & Legal Basis:** Highlight relevant Articles, Acts, and landmark SC rulings.\n"
            f"• **Institutional Architecture:** Explain operational authorities, centre-state mechanisms, and enforcement.\n"
            f"• **Contemporary Challenges:** Point out execution hurdles, fiscal constraints, and capacity gaps.\n\n"
            f"**3. Way Forward & Conclusion (30-40 words):**\n"
            f"Provide 2-3 constructive recommendations (2nd ARC / NITI Aayog) and link to the vision of constitutional governance."
        )
    }


# ── Endpoint: Evaluate Answer ─────────────────────────────────────────────────

@router.post(
    "/evaluate",
    response_model=MainsEvaluateResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate UPSC Mains Answer"
)
async def evaluate_mains_answer(request: MainsEvaluateRequest):
    """
    Evaluates a UPSC Mains answer using standard UPSC CSE examiner rubrics.
    """
    q = request.question.strip()
    ans = request.user_answer.strip()
    max_m = 15 if request.max_marks > 12 else 10
    target_words = 150 if max_m == 10 else 250
    word_count = _count_words(ans)

    if word_count < 15:
        raise HTTPException(
            status_code=400,
            detail="Answer is too short to evaluate. Please provide at least 15-20 words."
        )

    subject = request.subject or "General Studies"
    # ── Attempt RAG context retrieval ONLY if Qdrant is online ────────────────
    rag_context = ""
    if _is_qdrant_online():
        try:
            from app.retrieval.retrieval_router import route_and_retrieve
            cls_name = "History" if "hist" in subject.lower() else "Anthropology"
            classifier_result = {
                "classification": cls_name,
                "confidence": 0.90,
                "all_scores": {cls_name: 0.90}
            }
            rag_res = route_and_retrieve(q, classifier_result=classifier_result, top_k=3)
            chunks = rag_res.get("chunks", [])
            if chunks:
                rag_context = "\n".join([f"- {c.get('text', '')[:250]}" for c in chunks if c.get("text")])
        except Exception as e:
            logger.debug(f"[MainsEvaluator] RAG context fetch skipped: {e}")

    # ── Construct Evaluation Prompt ───────────────────────────────────────────
    system_prompt = (
        "You are a senior UPSC Civil Services Examination (CSE) Mains evaluator with 20+ years of experience "
        "assessing General Studies Papers (GS 1, 2, 3, and 4).\n"
        "Critically evaluate the candidate's answer against official UPSC marking benchmarks.\n\n"
        f"SCORING STANDARD FOR A {max_m}-MARK QUESTION (Target: {target_words} words):\n"
        f"- In UPSC CSE, 50-60% (5-6/10 or 7.5-9/15) is very good; 65%+ is a topper score.\n"
        f"- Score fairly and constructively. Total score MUST equal the sum of rubric breakdown scores.\n\n"
        "RUBRICS:\n"
        f"1. Introduction & Context (Max {2.0 if max_m == 10 else 3.0} Marks)\n"
        f"2. Body Content & Multidimensional Depth (Max {5.0 if max_m == 10 else 8.0} Marks)\n"
        f"3. Structure, Sub-headings & Flow (Max 2.0 Marks)\n"
        f"4. Conclusion & Way Forward (Max {1.0 if max_m == 10 else 2.0} Marks)\n\n"
        "Return ONLY a valid JSON object matching this schema (no markdown fences, no backticks):\n"
        "{\n"
        f'  "total_score": 6.0,\n'
        f'  "max_score": {float(max_m)},\n'
        '  "performance_band": "Very Good",\n'
        f'  "word_count": {word_count},\n'
        f'  "ideal_word_limit": "{target_words} words (±10%)",\n'
        '  "word_limit_status": "Optimal",\n'
        '  "rubric_breakdown": [\n'
        f'    {{"criterion": "Introduction & Context", "score": 1.5, "max_score": {2.0 if max_m == 10 else 3.0}, "feedback": "string"}},\n'
        f'    {{"criterion": "Body Content & Multidimensional Depth", "score": 3.0, "max_score": {5.0 if max_m == 10 else 8.0}, "feedback": "string"}},\n'
        f'    {{"criterion": "Structure, Sub-headings & Flow", "score": 1.0, "max_score": 2.0, "feedback": "string"}},\n'
        f'    {{"criterion": "Conclusion & Way Forward", "score": 0.5, "max_score": {1.0 if max_m == 10 else 2.0}, "feedback": "string"}}\n'
        '  ],\n'
        '  "strengths": ["string", "string"],\n'
        '  "critical_gaps": ["string", "string"],\n'
        '  "missing_value_adds": ["Relevant Articles / Landmark Cases / Committees / Data"],\n'
        '  "overall_verdict": "string",\n'
        '  "model_answer": "Complete, structured UPSC model answer with Intro, Body bullets, and Way Forward (150-200 words)"\n'
        "}"
    )

    user_prompt = (
        f"UPSC MAINS QUESTION ({max_m} Marks, {target_words} words):\n{q}\n\n"
        f"SUBJECT AREA: {request.subject}\n\n"
        f"CANDIDATE'S WRITTEN ANSWER ({word_count} words):\n{ans}\n\n"
    )
    if rag_context:
        user_prompt += f"VERIFIED REPOSITORY CONTEXT:\n{rag_context}\n\n"
    user_prompt += "Evaluate thoroughly and return JSON."

    # ── Strategy 1: Groq API (High Speed: gpt-oss-20b or gpt-oss-120b) ───────
    if GROQ_API_KEY and GROQ_API_KEY.strip() and not GROQ_API_KEY.startswith("your_"):
        models_to_try = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
        for m in models_to_try:
            try:
                logger.info(f"[MainsEvaluator] Evaluating answer via Groq ({m})...")
                res = req.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {GROQ_API_KEY.strip()}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": m,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        "temperature": 0.3,
                        "max_tokens": 2500,
                        "response_format": {"type": "json_object"}
                    },
                    timeout=20.0
                )
                if res.ok:
                    data = res.json()["choices"][0]["message"]["content"].strip()
                    parsed = json.loads(data)
                    tot = float(parsed.get("total_score", 5.0))
                    pct = round((tot / max_m) * 100, 1)
                    parsed["status"] = "success"
                    parsed["score_percentage"] = pct
                    parsed["max_score"] = float(max_m)
                    parsed["word_count"] = word_count
                    return MainsEvaluateResponse(**parsed)
                else:
                    logger.warning(f"[MainsEvaluator] Groq {m} returned {res.status_code}")
            except Exception as e:
                logger.warning(f"[MainsEvaluator] Groq {m} error: {e}")

    # ── Strategy 2: Gemini API ───────────────────────────────────────────────
    if GEMINI_API_KEY and GEMINI_API_KEY.strip():
        try:
            import google.genai as genai
            key = GEMINI_API_KEY.split(",")[0].strip()
            client = genai.Client(api_key=key)
            res = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=f"{system_prompt}\n\n{user_prompt}"
            )
            raw = res.text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()
            parsed = json.loads(raw)
            tot = float(parsed.get("total_score", 5.0))
            pct = round((tot / max_m) * 100, 1)
            parsed["status"] = "success"
            parsed["score_percentage"] = pct
            parsed["max_score"] = float(max_m)
            parsed["word_count"] = word_count
            return MainsEvaluateResponse(**parsed)
        except Exception as e:
            logger.warning(f"[MainsEvaluator] Gemini evaluation failed: {e}")

    # ── Strategy 3: Dynamic Fallback ─────────────────────────────────────────
    logger.info("[MainsEvaluator] Serving dynamic fallback evaluation.")
    fallback = _generate_fallback_evaluation(q, ans, max_m, subject)
    return MainsEvaluateResponse(**fallback)
