# scripts/patch_anti_hallucination.py
import re
from pathlib import Path

rag_dir = Path(r"C:\Users\Sivanesh\Downloads\RAG")

# 1. Check if generator.py is already patched
gen_path = rag_dir / "app" / "retrieval" / "generator.py"
gen_code = gen_path.read_text(encoding="utf-8")

if "Drop hallucinated citation ID" in gen_code:
    print("[generator.py] Already patched!")
else:
    # In format_citations: Skip missing chunks
    old_format = """    result = []
    for cid in citations:
        chunk = chunk_map.get(cid, {})
        meta  = chunk.get("metadata", {})
        file_id = chunk.get("file_id")"""

    new_format = """    result = []
    for cid in citations:
        chunk = chunk_map.get(cid)
        if not chunk:
            # Anti-hallucination: Drop citation IDs not in retrieved chunks
            logger.warning(f"[Generator] Dropping hallucinated citation ID: '{cid}' (not in retrieved chunks)")
            continue
        meta  = chunk.get("metadata", {})
        file_id = chunk.get("file_id")"""

    old_result_cit = """        answer    = result.get("answer", "").strip()
        answered  = bool(result.get("answered", False))
        citations = result.get("citations", [])"""

    new_result_cit = """        answer    = result.get("answer", "").strip()
        answered  = bool(result.get("answered", False))
        citations = result.get("citations", [])

        # Anti-hallucination citation enforcement
        if using_mentor_fallback or not chunks:
            citations = []
        else:
            valid_chunk_ids = {c.get("chunk_id") for c in chunks if c.get("chunk_id")}
            citations = [cid for cid in citations if cid in valid_chunk_ids]"""

    old_ctx_block = """    if using_mentor_fallback or not chunks:
        context_block = (
            "[NO DIRECT PDF CHUNKS MATCHED IN LOCAL REPOSITORY]\\n"
            "Note for Generator: Answer thoroughly as an expert UPSC Mentor using standard "
            "UPSC syllabus references (NCERT / Laxmikanth / Spectrum / PIB standards)."
        )"""

    new_ctx_block = """    if using_mentor_fallback or not chunks:
        context_block = (
            "[NO DIRECT PDF CHUNKS MATCHED IN LOCAL REPOSITORY]\\n"
            "Note for Generator: Answer thoroughly as an expert UPSC Mentor using standard "
            "UPSC syllabus references (NCERT / Laxmikanth / Spectrum / PIB standards).\\n"
            "STRICT ANTI-HALLUCINATION RULE: Since no local repository chunks are provided, "
            "you MUST return empty citations: \\\"citations\\\": []. Do NOT invent chunk IDs."
        )"""

    gen_code = gen_code.replace(old_format, new_format)
    gen_code = gen_code.replace(old_result_cit, new_result_cit)
    gen_code = gen_code.replace(old_ctx_block, new_ctx_block)
    gen_path.write_text(gen_code, encoding="utf-8")
    print("[generator.py] Successfully patched!")

# 2. Patch app/retrieval/prompts.py
prompt_path = rag_dir / "app" / "retrieval" / "prompts.py"
prompt_code = prompt_path.read_text(encoding="utf-8")

if "STRICT ZERO-HALLUCINATION GUARD" in prompt_code:
    print("[prompts.py] Already patched!")
else:
    old_persona_facts = """8. Every single fact you state must be directly traceable to the provided CONTEXT PASSAGES.
9. You never fabricate scheme names, article numbers, dates, statistics, or committee names."""

    new_persona_facts = """8. Every single fact you state must be directly traceable to the provided CONTEXT PASSAGES.
9. You NEVER fabricate scheme names, article numbers, dates, statistics, judicial benches, or committee names.
10. STRICT ZERO-HALLUCINATION GUARD: If context is provided, never state facts outside the context. If context is empty, strictly adhere to NCERT/Laxmikanth facts without inventing details.
11. CITATION INTEGRITY: In "citations", output ONLY chunk IDs (e.g. "chk_001") that appear word-for-word in CONTEXT PASSAGES. Never invent chunk IDs."""

    assert old_persona_facts in prompt_code, "old_persona_facts not found in prompts.py"
    prompt_code = prompt_code.replace(old_persona_facts, new_persona_facts)

    # In Prelims and Mains prompts: replace raw ["chk_001"] template to prevent blind imitation
    old_answer_json = 'answer_json = \'{{"answer": "<answer>", "answered": true, "citations": ["chk_001"]}}\''
    new_answer_json = 'answer_json = \'{{"answer": "<answer>", "answered": true, "citations": ["<exact_chunk_id_from_context>"]}}\''
    prompt_code = prompt_code.replace(old_answer_json, new_answer_json)

    prompt_path.write_text(prompt_code, encoding="utf-8")
    print("[prompts.py] Successfully patched!")
