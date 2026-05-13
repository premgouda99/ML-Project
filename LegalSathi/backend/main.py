from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq
import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="LegalSathi AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = Groq(api_key=os.getenv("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"))
KANOON_TOKEN = os.getenv("9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b")


# ── MODELS ──────────────────────────────────────────────────────────────────

class LegalQuery(BaseModel):
    problem: str
    language: str = "en"

class SummarizeRequest(BaseModel):
    document_text: str
    language: str = "en"

class ContractRequest(BaseModel):
    contract_text: str
    language: str = "en"

class TranslateRequest(BaseModel):
    text: str
    target_language: str


# ── HELPERS ──────────────────────────────────────────────────────────────────

LANG_MAP = {
    "en": "English", "hi": "Hindi", "bn": "Bengali", "te": "Telugu",
    "mr": "Marathi", "ta": "Tamil", "gu": "Gujarati", "kn": "Kannada",
    "ml": "Malayalam", "pa": "Punjabi", "or": "Odia", "ur": "Urdu"
}

def search_kanoon(query: str):
    try:
        url = "http://api.indiankanoon.org/search/"
        headers = {"Authorization": f"Token {KANOON_TOKEN}"}
        r = requests.post(url, headers=headers,
                          data={"formInput": query, "pagenum": 0}, timeout=10)
        return r.json() if r.status_code == 200 else {"docs": []}
    except:
        return {"docs": []}

def ask_claude(prompt: str, max_tokens: int = 1500) -> str:
    msg = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}]
    )
    return msg.choices[0].message.content

def clean_json(text: str):
    text = text.replace("```json", "").replace("```", "").strip()
    return json.loads(text)


# ── ROUTE 1: Health Check ────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "LegalSathi AI Running!", "version": "2.0"}


# ── ROUTE 2: Legal Problem Analyzer ─────────────────────────────────────────

@app.post("/analyze")
async def analyze(query: LegalQuery):
    if not query.problem.strip():
        raise HTTPException(400, "Problem is empty")

    lang = LANG_MAP.get(query.language, "English")
    lang_note = f"Respond entirely in {lang} language." if query.language != "en" else ""

    prompt = f"""You are an expert Indian legal assistant. {lang_note}
Analyze this legal problem and return ONLY valid JSON (no markdown, no backticks).

Problem: "{query.problem}"

JSON:
{{
  "crime_type": "short crime category",
  "severity": "Low or Medium or High",
  "severity_score": 55,
  "simple_explanation": "2-3 sentences plain language explanation",
  "ipc_sections": [
    {{"section": "IPC 323", "title": "Voluntarily causing hurt", "punishment": "Up to 1 year or fine or both"}}
  ],
  "bns_sections": [
    {{"section": "BNS 115", "title": "Voluntarily causing hurt"}}
  ],
  "your_rights": ["Right 1 in simple language", "Right 2", "Right 3"],
  "next_steps": [
    {{"step": "File an FIR", "detail": "Go to nearest police station. Carry Aadhar card."}},
    {{"step": "Get Medical Certificate", "detail": "Go to government hospital for medico-legal certificate."}}
  ],
  "helplines": [
    {{"name": "Police", "number": "100"}},
    {{"name": "Women Helpline", "number": "1091"}},
    {{"name": "Legal Aid", "number": "15100"}}
  ],
  "emergency": false,
  "kanoon_search_query": "relevant IPC legal search terms"
}}"""

    try:
        result = clean_json(ask_claude(prompt))

        # Indian Kanoon real cases
        kanoon = search_kanoon(result.get("kanoon_search_query", query.problem))
        cases = []
        for doc in kanoon.get("docs", [])[:4]:
            cases.append({
                "title": doc.get("title", "Legal Case"),
                "court": doc.get("docsource", "Indian Court"),
                "year": str(doc.get("publishdate", ""))[:4],
                "summary": doc.get("headline", "Click to read full judgment."),
                "doc_id": doc.get("tid", "")
            })
        if not cases:
            cases = [{"title": "Search on Indian Kanoon", "court": "indiankanoon.org",
                      "year": "2024", "summary": "Click View all to see real cases.", "doc_id": ""}]
        result["similar_cases"] = cases

        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(500, str(e))


# ── ROUTE 3: Legal Document Summarizer ──────────────────────────────────────

@app.post("/summarize")
async def summarize(req: SummarizeRequest):
    if not req.document_text.strip():
        raise HTTPException(400, "Document is empty")

    lang = LANG_MAP.get(req.language, "English")

    prompt = f"""You are an expert Indian legal document summarizer.
Summarize this legal document in {lang} for a common person with no legal background.

Document:
{req.document_text[:4000]}

Return ONLY valid JSON (no markdown):
{{
  "document_type": "FIR / Court Judgment / Contract / Legal Notice / Agreement etc",
  "brief_summary": "3-4 sentence simple summary of what this document says",
  "key_points": [
    "Important point 1 in simple language",
    "Important point 2",
    "Important point 3",
    "Important point 4"
  ],
  "parties_involved": ["Party 1 name or role", "Party 2 name or role"],
  "important_dates": ["Date — what happened"],
  "action_required": "What the reader must do after reading this",
  "urgency": "Low or Medium or High",
  "legal_sections_mentioned": ["IPC 420", "CPC 151"]
}}"""

    try:
        result = clean_json(ask_claude(prompt, 1200))
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(500, str(e))


# ── ROUTE 4: Contract Clause Risk Analyzer ───────────────────────────────────

@app.post("/analyze-contract")
async def analyze_contract(req: ContractRequest):
    if not req.contract_text.strip():
        raise HTTPException(400, "Contract is empty")

    lang = LANG_MAP.get(req.language, "English")

    prompt = f"""You are an expert Indian contract lawyer.
Analyze this contract for risky clauses in {lang} language for a common person.

Contract:
{req.contract_text[:4000]}

Return ONLY valid JSON (no markdown):
{{
  "contract_type": "Rental / Employment / Service / Sale / Other",
  "overall_risk": "Low or Medium or High",
  "overall_risk_score": 65,
  "summary": "2-3 sentence plain language overview",
  "risky_clauses": [
    {{
      "clause_title": "Clause name",
      "risk_level": "High or Medium or Low",
      "original_text": "Brief quote of risky part",
      "why_risky": "Simple explanation why this is risky",
      "suggestion": "What to ask to change or negotiate"
    }}
  ],
  "good_clauses": ["Good clause that protects you", "Another good clause"],
  "missing_clauses": ["Important missing protection", "Another missing clause"],
  "recommendation": "Should you sign this? Overall simple advice."
}}"""

    try:
        result = clean_json(ask_claude(prompt, 1500))
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(500, str(e))


# ── ROUTE 5: Translate Text ───────────────────────────────────────────────────

@app.post("/translate")
async def translate(req: TranslateRequest):
    lang = LANG_MAP.get(req.target_language, "Hindi")
    prompt = f"Translate this legal text to {lang} in simple easy language. Return ONLY the translated text.\n\nText: {req.text}"
    try:
        translated = ask_claude(prompt, 500)
        return {"success": True, "translated_text": translated}
    except Exception as e:
        raise HTTPException(500, str(e))
