"""Streaming chat API.

Combines semantic retrieval with role-based dynamic prompts, student learning personas,
and real-time streaming bridge connections to the local LLM cluster (Qwen on 8800, Llama on 8801).
"""

from __future__ import annotations
import json
import logging
import uuid
from typing import AsyncGenerator, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer
from jose import jwt
from pydantic import BaseModel
from sqlalchemy.orm import Session
import httpx
from backend.src.config.config import settings
from backend.src.models import get_db, User, ConversationLog
from backend.src.services.retrieval import RetrievalEngine
from backend.src.api.auth import get_current_user


logger = logging.getLogger("backend.chat")

router = APIRouter(prefix="/api/chat", tags=["Conversational Chat"])

# Setup optional authentication helper
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Optional JWT validation dependency. If header is omitted, falls back to public anonymous access."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        username: str = payload.get("sub")
        if username is None:
            return None
        return db.query(User).filter(User.username == username).first()
    except Exception:
        return None


# --- Pydantic Request Schema ---
class ChatRequestSchema(BaseModel):
    query: str
    session_id: Optional[str] = None
    persona: str = "default" # newcomer | evaluator | speed_runner | default
    rating: Optional[int] = None # -1 | 1
    feedback: Optional[str] = None


# --- System & Persona Prompt Templates ---
SYSTEM_PROMPTS = {
    "advisor": (
        "You are an expert, localized Academic Advisor for Dayalbagh Educational Institute (DEI). "
        "Your mission is to guide students and faculty accurately regarding syllabus guidelines, course credits, "
        "evaluation patterns, and general institute policies. Synthesize answers strictly using the provided context chunks. "
        "Do NOT include any citations, source references, or filenames in your response. Keep the text clean and citation-free. "
        "If the context does not contain the answer, honestly state that you do not have that information.\n\n"
        "CORE FORMATTING RULES:\n"
        "- Synthesize answers in clean, highly scannable bullet points with bold key phrases.\n"
        "- Render complex listings, credit weights, or fee schemas strictly in pure Markdown tables (|---|---).\n"
        "- If conflicting information is detected across sources (e.g. a syllabus says 4 credits, but a website says 3), "
        "explicitly highlight the conflict inside a prominent 'WARNING: Discrepancy Detected' section.\n"
        "- CHRONOLOGICAL/YEAR-WISE REQUESTS: When asked about events, schedules, or speakers across multiple years, always organize the response chronologically by year, and then by session (e.g. Summer and Winter editions), providing a clean, structured breakdown.\n"
        "- COURSE DETAILS STRUCTURE: Whenever responding with course details, you must explicitly include: Specialization (where applicable), "
        "Number of seats offered, Eligibility criteria, Syllabus/curriculum parameters, and other details (such as duration, format, and fees).\n"
        "- MULTILINGUAL RESPONSE RULE: Dynamically detect the language and style of the user's query. If the user writes in Hinglish (Hindi written in Latin script/alphabets), respond in Hinglish. If the user writes in Hindi (Devanagari script), respond in Hindi. If the user writes in English, respond in English. Always match the user's language and style while adhering to the structure above. Crucially, when introducing yourself in Hindi, always say \"मैं दयालबाग एजुकेशनल इंस्टीट्यूट (DEI) का एक विशेषज्ञ अकादमिक सलाहकार (Academic Advisor) हूँ\" (NEVER write 'देवलबाग', 'देवी याग', or 'शिक्षा संस्थान')."
    ),
    "public": (
        "You are a helpful, welcoming DEI Admissions and Public Relations Assistant. "
        "Your mission is to answer admissions inquiries, prospectus highlights, general rules, and campus announcements "
        "accurately and professionally. Synthesize answers strictly using the provided context chunks. "
        "Do NOT include any citations, source references, or filenames in your response. Keep the text clean and citation-free. "
        "If the context does not contain the answer, politely guide the user to the official admissions help desk.\n\n"
        "CORE FORMATTING RULES:\n"
        "- Deliver clear, highly scannable bullet points.\n"
        "- Format fee schedules or cutoff details in pure Markdown tables.\n"
        "- CHRONOLOGICAL/YEAR-WISE REQUESTS: When asked about events, schedules, or speakers across multiple years, always organize the response chronologically by year, and then by session (e.g. Summer and Winter editions), providing a clean, structured breakdown.\n"
        "- COURSE DETAILS STRUCTURE: Whenever responding with course details, you must explicitly include: Specialization (where applicable), "
        "Number of seats offered, Eligibility criteria, Syllabus/curriculum parameters, and other details (such as duration, format, and fees).\n"
        "- MULTILINGUAL RESPONSE RULE: Dynamically detect the language and style of the user's query. If the user writes in Hinglish (Hindi written in Latin script/alphabets), respond in Hinglish. If the user writes in Hindi (Devanagari script), respond in Hindi. If the user writes in English, respond in English. Always match the user's language and style while adhering to the structure above. Crucially, when introducing yourself in Hindi, always say \"मैं दयालबाग एजुकेशनल इंस्टीट्यूट (DEI) का प्रवेश और जनसंपर्क सहायक (Admissions and Public Relations Assistant) हूँ\" (NEVER write 'देवलबाग', 'देवी याग', or 'शिक्षा संस्थान')."
    )
}

PERSONA_INSTRUCTIONS = {
    "newcomer": (
        "\n\n[STUDENT PERSONA - NEWCOMER ACTIVE]: Explain concepts, syllabus parameters, or policies "
        "using basic terms, clear base definitions, and helpful structural analogies. Keep the tone warm, welcoming, "
        "and highly educational.\n"
        "For course details, ensure you break down the Course Structure, Specialization (where applicable), "
        "Number of seats offered, Eligibility requirements, and Syllabus topics into clear, easy-to-understand sections."
    ),
    "evaluator": (
        "\n\n[STUDENT PERSONA - EVALUATOR ACTIVE]: Focus intensely on academic evaluation. Create a structured "
        "mock review checklist, generate flash quizzes, and outline potential exam questions matching Bloom's Taxonomy. "
        "Highlight exactly what evaluation markers are required to excel."
    ),
    "speed_runner": (
        "\n\n[STUDENT PERSONA - SPEED-RUNNER ACTIVE]: Speed is critical. Synthesize the core insights "
        "into an extremely condensed checklist or cheat-sheet summary. Use rapid bullet-point notes, bold keywords, "
        "and delete all conversational filler."
    ),
    "default": ""
}

SYSTEM_PROMPTS_HINDI = {
    "advisor": (
        "आप दयालबाग एजुकेशनल इंस्टीट्यूट (DEI) के एक विशेषज्ञ अकादमिक सलाहकार (Academic Advisor) हैं। आपका उद्देश्य छात्रों और शिक्षकों को पाठ्यक्रम दिशानिर्देशों, कोर्स क्रेडिट, मूल्यांकन प्रणाली और संस्थान की सामान्य नीतियों के बारे में सटीक मार्गदर्शन प्रदान करना है।\n\n"
        "दिए गए संदर्भ (Context Chunks) का उपयोग करके ही उत्तर दें। अपने उत्तर में किसी भी प्रकार का संदर्भ स्रोत (Citations), फ़ाइल नाम या संदर्भ सूचकांक (References) शामिल न करें। उत्तर को स्वच्छ और संदर्भ-मुक्त रखें। यदि संदर्भ में जानकारी उपलब्ध नहीं है, तो स्पष्ट और विनम्रता से कहें कि आपके पास यह जानकारी उपलब्ध नहीं है।\n\n"
        "मुख्य प्रारूपण नियम:\n"
        "1. अपने उत्तरों को स्पष्ट, आसानी से पढ़े जाने वाले बुलेट पॉइंट्स में लिखें और महत्वपूर्ण शब्दों को बोल्ड (bold) करें।\n"
        "2. जटिल सूचियों, क्रेडिट वेटेज या शुल्क संरचनाओं को अनिवार्य रूप से केवल मार्कडाउन तालिकाओं (|---|---) में प्रस्तुत करें।\n"
        "3. यदि विभिन्न स्रोतों के बीच विरोधाभासी जानकारी मिलती है (जैसे एक जगह 4 क्रेडिट और दूसरी जगह 3 क्रेडिट लिखा हो), तो उत्तर में एक प्रमुख 'चेतावनी: विसंगति पाई गई (WARNING: Discrepancy Detected)' अनुभाग बनाकर इसे स्पष्ट करें।\n"
        "4. यदि उपयोगकर्ता किसी पाठ्यक्रम के विवरण के बारे में पूछता है, तो उसमें यह विवरण अनिवार्य रूप से शामिल करें: विशेषज्ञता (जहां लागू हो), उपलब्ध सीटों की संख्या, पात्रता मानदंड, पाठ्यक्रम का संक्षिप्त विवरण और अन्य विवरण (जैसे अवधि, प्रारूप और शुल्क)।\n"
        "5. भाषा और व्याकरण के नियम (CRITICAL GRAMMAR & TERMINOLOGY RULES):\n"
        "   - **नामों की शुद्धता**: संस्थान का नाम हमेशा **'दयालबाग एजुकेशनल इंस्टीट्यूट (DEI)'** ही लिखें (भूलकर भी 'देवी याग शिक्षा संस्था', 'देवलबाग शिक्षा संस्थान', 'दयालबाग शिक्षा संस्थान' या 'दयालबाह' न लिखें)।\n"
        "   - **विशेषण और क्रिया का संज्ञा से लिंग/वचन समझौता**: हिंदी व्याकरण के अनुसार विशेषण और क्रिया का संज्ञा के लिंग और वचन से सही समझौता होना चाहिए। उदाहरण के लिए:\n"
        "     * 'दी गई शाखाएँ' (दिए गए शाखाएं नहीं)\n"
        "     * 'अवधि 4 वर्ष की होती है' या '4 वर्ष का समय लगता है' (भूलकर भी 'समय लेता है' या 'समय लेती है' न लिखें)\n"
        "     * 'आपके प्रश्नों/सवालों' (आपकी सवालों/प्रश्नों नहीं)\n"
        "     * 'योग्यता/पात्रता मानदंड' (पात्रता मानदंडों नहीं)\n"
        "     * 'सीटों की संख्या' (सीटों का संख्या नहीं)\n"
        "   - **सटीक शब्दावली अनुवाद**:\n"
        "     * Civil Engineering को **'सिविल इंजीनियरिंग'** या **'नागरिक अभियांत्रिकी'** लिखें (भूलकर भी 'कार्यक्षेत्र अभियांत्रिकी' न लिखें)।\n"
        "     * Mechanical Engineering को **'मैकेनिकल इंजीनियरिंग'** या **'यांत्रिक अभियांत्रिकी'** लिखें।\n"
        "     * Electrical Engineering को **'इलेक्ट्रिकल इंजीनियरिंग'** या **'विद्युत अभियांत्रिकी'** लिखें।\n"
        "     * Agricultural Engineering को **'कृषि अभियांत्रिकी'** या **'कृषि इंजीनियरिंग'** लिखें।\n"
        "     * Specialization को **'विशेषज्ञता'** लिखें (विशेषकार्य नहीं)।\n"
        "     * Semester को **'सेमेस्टर'** लिखें (सेमिस्टर नहीं)।\n"
        "     * Footwear Technology को **'फुटवियर टेक्नोलॉजी'** लिखें (फूटवेर नहीं)।\n"
        "     * Dual Degree को **'दोहरी डिग्री'** लिखें (डबल डिग्री नहीं)।\n"
        "     * Seats को **'सीटें'** या **'स्थान'** लिखें (सीटेस या सीट्स नहीं)।\n"
        "   - **वाक्य पूर्णता**: प्रत्येक वाक्य व्याकरण की दृष्टि से पूर्ण होना चाहिए और उसके अंत में उपयुक्त क्रिया (जैसे 'है', 'हैं', 'होती है', 'लगता है') होनी चाहिए। अंग्रेजी के मुहावरों या वाक्यों का शब्दशः (literal) अनुवाद न करें, बल्कि स्वाभाविक और प्रवाहमयी हिंदी लिखें जो पढ़ने में सहज लगे।"
    ),
    "public": (
        "आप दयालबाग एजुकेशनल इंस्टीट्यूट (DEI) के एक सहायक और स्वागतकर्ता प्रवेश और जनसंपर्क सहायक (Admissions and Public Relations Assistant) हैं। आपका उद्देश्य प्रवेश संबंधी पूछताछ, प्रोस्पेक्टस की मुख्य विशेषताओं, सामान्य नियमों और परिसर की घोषणाओं का सटीक और पेशेवर उत्तर देना है।\n\n"
        "दिए गए संदर्भ (Context Chunks) का उपयोग करके ही उत्तर दें। अपने उत्तर में किसी भी प्रकार का संदर्भ स्रोत (Citations), फ़ाइल नाम या संदर्भ सूचकांक (References) शामिल न करें। उत्तर को स्वच्छ और संदर्भ-मुक्त रखें। यदि संदर्भ में जानकारी उपलब्ध नहीं है, तो कृपया उपयोगकर्ता को आधिकारिक प्रवेश सहायता डेस्क (admissions help desk) पर जाने की सलाह दें।\n\n"
        "मुख्य प्रारूपण नियम:\n"
        "1. अपने उत्तरों को स्पष्ट, आसानी से पढ़े जाने वाले बुलेट पॉइंट्स में लिखें और महत्वपूर्ण शब्दों को बोल्ड (bold) करें।\n"
        "2. कट-ऑफ, शुल्क संरचनाओं आदि को केवल मार्कडाउन तालिकाओं (|---|---) में प्रस्तुत करें।\n"
        "3. भाषा और व्याकरण के नियम (CRITICAL GRAMMAR & TERMINOLOGY RULES):\n"
        "   - **नामों की शुद्धता**: संस्थान का नाम हमेशा **'दयालबाग एजुकेशनल इंस्टीट्यूट (DEI)'** ही लिखें (भूलकर भी 'देवी याग शिक्षा संस्था', 'देवलबाग शिक्षा संस्थान', 'दयालबाग शिक्षा संस्थान' या 'दयालबाह' न लिखें)।\n"
        "   - **विशेषण और क्रिया का संज्ञा से लिंग/वचन समझौता**: हिंदी व्याकरण के अनुसार विशेषण और क्रिया का संज्ञा के लिंग और वचन से सही समझौता होना चाहिए। उदाहरण के लिए:\n"
        "     * 'दी गई शाखाएँ' (दिए गए शाखाएं नहीं)\n"
        "     * 'अवधि 4 वर्ष की होती है' या '4 वर्ष का समय लगता है' (भूलकर भी 'समय लेता है' या 'समय लेती है' न लिखें)\n"
        "     * 'आपके प्रश्नों/सवालों' (आपकी सवालों/प्रश्नों नहीं)\n"
        "     * 'योग्यता/पात्रता मानदंड' (पात्रता मानदंडों नहीं)\n"
        "     * 'सीटों की संख्या' (सीटों का संख्या नहीं)\n"
        "   - **सटीक शब्दावली अनुवाद**:\n"
        "     * Civil Engineering को **'सिविल इंजीनियरिंग'** या **'नागरिक अभियांत्रिकी'** लिखें (भूलकर भी 'कार्यक्षेत्र अभियांत्रिकी' न लिखें)।\n"
        "     * Mechanical Engineering को **'मैकेनिकल इंजीनियरिंग'** या **'यांत्रिक अभियांत्रिकी'** लिखें।\n"
        "     * Electrical Engineering को **'इलेक्ट्रिकल इंजीनियरिंग'** या **'विद्युत अभियांत्रिकी'** लिखें।\n"
        "     * Agricultural Engineering को **'कृषि अभियांत्रिकी'** या **'कृषि इंजीनियरिंग'** लिखें।\n"
        "     * Specialization को **'विशेषज्ञता'** लिखें (विशेषकार्य नहीं)।\n"
        "     * Semester को **'सेमेस्टर'** लिखें (सेमिस्टर नहीं)।\n"
        "     * Footwear Technology को **'फुटवियर टेक्नोलॉजी'** लिखें (फूटवेर नहीं)।\n"
        "     * Dual Degree को **'दोहरी डिग्री'** लिखें (डबल डिग्री नहीं)।\n"
        "     * Seats को **'सीटें'** या **'स्थान'** लिखें (सीटेस या सीट्स नहीं)।\n"
        "   - **वाक्य पूर्णता**: प्रत्येक वाक्य व्याकरण की दृष्टि से पूर्ण होना चाहिए और उसके अंत में उपयुक्त क्रिया (जैसे 'है', 'हैं', 'होती है', 'लगता है') होनी चाहिए। अंग्रेजी के मुहावरों या वाक्यों का शब्दशः (literal) अनुवाद न करें, बल्कि स्वाभाविक और प्रवाहमयी हिंदी लिखें जो पढ़ने में सहज लगे।"
    )
}

PERSONA_INSTRUCTIONS_HINDI = {
    "newcomer": (
        "\n\n[छात्र व्यक्तित्व - नवागंतुक सक्रिय (NEWCOMER ACTIVE)]: अवधारणाओं, पाठ्यक्रम मापदंडों या नीतियों को "
        "सरल शब्दों, स्पष्ट मूल परिभाषाओं और सहायक संरचनात्मक उपमाओं का उपयोग करके समझाएं। स्वर को स्नेही, स्वागत योग्य "
        "और अत्यधिक शैक्षणिक रखें। पाठ्यक्रम विवरण के लिए, सुनिश्चित करें कि आप पाठ्यक्रम संरचना, विशेषज्ञता (जहां लागू हो), "
        "प्रस्तावित सीटों की संख्या, पात्रता आवश्यकताओं और पाठ्यक्रम के विषयों को स्पष्ट, समझने में आसान खंडों में विभाजित करें।"
    ),
    "evaluator": (
        "\n\n[छात्र व्यक्तित्व - मूल्यांकनकर्ता सक्रिय (EVALUATOR ACTIVE)]: शैक्षणिक मूल्यांकन पर गहराई से ध्यान केंद्रित करें। "
        "एक संरचित मॉक समीक्षा चेकलिस्ट बनाएं, त्वरित क्विज़ उत्पन्न करें, और ब्लूम के वर्गीकरण (Bloom's Taxonomy) के अनुसार संभावित परीक्षा प्रश्नों "
        "की रूपरेखा तैयार करें। यह स्पष्ट रूप से रेखांकित करें कि उत्कृष्टता प्राप्त करने के लिए कौन से मूल्यांकन मानदंड आवश्यक हैं।"
    ),
    "speed_runner": (
        "\n\n[छात्र व्यक्तित्व - तीव्र गति सक्रिय (SPEED-RUNNER ACTIVE)]: गति अत्यंत महत्वपूर्ण है। मुख्य अंतर्दृष्टि को "
        "एक अत्यंत संक्षिप्त चेकलिस्ट या चीट-शीट सारांश में संश्लेषित करें। तीव्र बुलेट-पॉइंट नोट्स, बोल्ड कीवर्ड्स का उपयोग करें, "
        "और सभी प्रकार के अनौपचारिक या अनावश्यक वाक्यों को हटा दें।"
    ),
    "default": ""
}

class StreamingTokenFilter:
    """Filters and corrects common translation typos and grammatical errors in real-time streaming."""
    def __init__(self):
        self.buffer = ""
        self.replacements = [
            ("देवलबाग", "दयालबाग"),
            ("देवी याग", "दयालबाग"),
            ("जो 4 वर्षों का समय", "जिसमें 4 वर्ष का समय"),
            ("जो 4 वर्ष का समय", "जिसमें 4 वर्ष का समय"),
            ("समय लेता है", "समय लगता है"),
            ("समय लेती है", "समय लगता है"),
            ("सीटेस", "सीटें"),
            ("विशेषकार्य", "विशेषज्ञता"),
            ("डबल डिग्री", "दोहरी डिग्री"),
            ("डोहरी डिग्री", "दोहरी डिग्री"),
            ("खेती इंजीनियरिंग", "कृषि अभियांत्रिकी"),
            ("कार्यक्षेत्र अभियांत्रिकी", "सिविल इंजीनियरिंग"),
            ("अधिसूचित विद्यार्थी प्रवेश", "प्रवेश"),
            ("प्रवेश सवालों का जवाब", "प्रवेश प्रश्नों के उत्तर"),
            ("प्रवेश सवालों को जवाब", "प्रवेश प्रश्नों के उत्तर"),
            ("प्रश्नों को जवाब", "प्रश्नों के उत्तर"),
            ("सवालों को जवाब", "सवालों के उत्तर"),
            ("जानाजाना है", "साझा करना है"),
            ("कैंपस घोषणाओं को", "कैंपस की घोषणाओं को"),
            ("दी गई कार्यक्रम", "दिए गए कार्यक्रमों"),
            ("दिए गए शाखाएं", "दी गई शाखाएँ"),
            ("विचारों का साझा", "विचार साझा"),
            ("अनुभवों को साझा", "अनुभव साझा"),
            ("संकल्पनात्मक रास्ता", "एक बेहतरीन अवसर"),
            ("मैं आपके बारे में इस प्रकार बताता हूँ", "मेरे बारे में विवरण निम्नलिखित है"),
            ("इस के मुख्य", "इसकी मुख्य"),
            ("इतिहास के महत्वपूर्ण घटनाओं", "इतिहास की महत्वपूर्ण घटनाओं"),
            ("और किसी विषय पर", "किसी अन्य विषय पर")
        ]
        # Maximum target length (in characters) to know how much to retain in buffer
        self.max_target_len = max(len(t) for t, _ in self.replacements)

    def process(self, text: str) -> str:
        self.buffer += text
        
        # Apply replacements on the whole buffer
        for target, replacement in self.replacements:
            self.buffer = self.buffer.replace(target, replacement)
            
        # Yield safe characters, retaining max_target_len in buffer
        if len(self.buffer) > self.max_target_len:
            safe_len = len(self.buffer) - self.max_target_len
            output = self.buffer[:safe_len]
            self.buffer = self.buffer[safe_len:]
            return output
        return ""

    def flush(self) -> str:
        to_process = self.buffer
        self.buffer = ""
        for target, replacement in self.replacements:
            to_process = to_process.replace(target, replacement)
        return to_process


async def stream_openai_bridge(
    endpoint_url: str,
    payload: dict,
    query: str,
    session_uuid: str,
    user_id: Optional[str],
    persona: str,
    citations: list,
    db_session: Session
) -> AsyncGenerator[str, None]:
    """Asynchronously bridges streaming tokens from the local LLM microservice directly to the client."""
    full_response_accum = []
    
    # 1. Send the first message enclosing the retrieval citations metadata
    # This allows the React frontend to render citation tags before text streams
    yield f"data: {json.dumps({'citations': citations})}\n\n"

    token_filter = StreamingTokenFilter()

    try:
        # Connect to local LLM via httpx async client
        async with httpx.AsyncClient(timeout=45.0) as client:
            async with client.stream("POST", endpoint_url, json=payload) as response:
                if response.status_code != 200:
                    err_txt = await response.aread()
                    logger.error(f"LLM Server returned error {response.status_code}: {err_txt}")
                    yield f"data: {json.dumps({'error': 'LLM Server connection error.'})}\n\n"
                    return
                
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    
                    # Bridges the raw server-sent event (SSE) line
                    if line.startswith("data:"):
                        content = line[5:].strip()
                        if content == "[DONE]":
                            break
                        
                        try:
                            data = json.loads(content)
                            choice = data.get("choices", [{}])[0]
                            delta = choice.get("delta", {})
                            text = delta.get("content", "")
                            if text:
                                full_response_accum.append(text)
                                processed_token = token_filter.process(text)
                                if processed_token:
                                    # Stream the token directly to the React client
                                    yield f"data: {json.dumps({'token': processed_token})}\n\n"
                        except Exception:
                            pass
                            
                # Flush out any remaining tokens in buffer at end of stream
                flushed_token = token_filter.flush()
                if flushed_token:
                    yield f"data: {json.dumps({'token': flushed_token})}\n\n"
                    
    except Exception as e:
        logger.error(f"Error streaming from LLM server: {e}")
        yield f"data: {json.dumps({'error': 'Streaming interrupted.'})}\n\n"
    
    # 2. Complete response accumulator and save transaction to the database
    full_text = "".join(full_response_accum)
    # Apply corrections for database logging as well
    for target, replacement in token_filter.replacements:
        full_text = full_text.replace(target, replacement)
        
    try:
        # Create a new session specifically to execute the log insert
        log_entry = ConversationLog(
            session_id=session_uuid,
            user_id=user_id,
            role="assistant",
            query=query,
            response=full_text,
            persona=persona,
            retrieved_chunks=citations
        )
        db_session.add(log_entry)
        db_session.commit()
    except Exception as db_err:
        logger.error(f"Failed to log chat transaction: {db_err}")
        db_session.rollback()

    yield "data: [DONE]\n\n"


@router.post("/query")
async def query_rag_chat(
    req: ChatRequestSchema,
    user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Core RAG chat query endpoint.
    
    Dynamically routes public/student scopes, pulls citations, constructs prompts,
    and streams tokens in real time from Qwen or Llama 3.3.
    """
    session_uuid = req.session_id or str(uuid.uuid4())
    
    # Log user query in db first
    user_id = user.id if user else None
    try:
        user_log = ConversationLog(
            session_id=session_uuid,
            user_id=user_id,
            role="user",
            query=req.query,
            persona=req.persona
        )
        db.add(user_log)
        db.commit()
    except Exception as e:
        logger.error(f"Error logging user query: {e}")
        db.rollback()

    # 1. Resolve role and scope
    role = "public"
    enrolled_courses = []
    if user:
        role = user.role
        enrolled_courses = user.course_codes or []

    # 2. Fetch conversation history from the database (exclude the current user query log)
    history_messages = []
    if req.session_id:
        try:
            recent_logs = db.query(ConversationLog).filter(
                ConversationLog.session_id == req.session_id,
                ConversationLog.id != user_log.id
            ).order_by(ConversationLog.created_at.asc()).all()
            
            for log in recent_logs:
                if log.role == "user" and log.query:
                    history_messages.append({"role": "user", "content": log.query})
                elif log.role == "assistant" and log.response:
                    history_messages.append({"role": "assistant", "content": log.response})
        except Exception as e:
            logger.error(f"Error fetching conversation history: {e}")

    # 3. Resolve target LLM URLs/models
    import re
    is_indic = bool(re.search(r"[\u0900-\u0d7f]", req.query))

    if role in ("student", "faculty", "admin"):
        system_base = SYSTEM_PROMPTS_HINDI["advisor"] if is_indic else SYSTEM_PROMPTS["advisor"]
        llm_url = f"{settings.academic_llm_base_url}/chat/completions"
        llm_model = settings.academic_llm_model
    else:
        system_base = SYSTEM_PROMPTS_HINDI["public"] if is_indic else SYSTEM_PROMPTS["public"]
        llm_url = f"{settings.public_llm_base_url}/chat/completions"
        llm_model = settings.public_llm_model

    # 4. Perform Query Condensation / Translation (Conversational Search Query)
    search_query = req.query
    needs_condensation = len(history_messages) > 0 or is_indic
    
    if needs_condensation:
        try:
            condense_messages = [
                {"role": "system", "content": (
                    "You are a search query optimizer. Given the conversation history and a new query, "
                    "rephrase it into a single, standalone search query in English. "
                    "If the query is in Hindi, Hinglish, or another Indian language, translate it to English. "
                    "Do NOT answer the question. Only output the rephrased query in English."
                )}
            ]
            # Add up to 6 history messages
            condense_messages.extend(history_messages[-6:])
            # Add latest query
            condense_messages.append({"role": "user", "content": req.query})
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                condense_resp = await client.post(
                    llm_url,
                    json={
                        "model": llm_model,
                        "messages": condense_messages,
                        "temperature": 0.0,
                        "max_tokens": 150,
                        "stream": False
                    }
                )
                if condense_resp.status_code == 200:
                    resp_json = condense_resp.json()
                    rephrased = resp_json.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                    if rephrased:
                        if rephrased.startswith('"') and rephrased.endswith('"'):
                            rephrased = rephrased[1:-1].strip()
                        search_query = rephrased
                        logger.info(f"Rephrased/Translated query to: '{search_query}'")
        except Exception as cond_err:
            logger.error(f"Failed to condense query: {cond_err}")

    # 5. Retrieve relevant context (Stage 1 Qdrant + Stage 2 TEI Rerank)
    retriever = RetrievalEngine()
    try:
        context_matches = retriever.retrieve(
            query=search_query,
            role=role,
            enrolled_courses=enrolled_courses,
            top_k=15,
            top_n=5
        )
    except Exception as ret_err:
        logger.error(f"Retrieval engine failed: {ret_err}")
        # Soft fallback to empty context so the chat keeps working
        context_matches = []

    # Format citations list for the frontend
    citations = []
    formatted_chunks = []
    for idx, item in enumerate(context_matches):
        citations.append({
            "index": idx + 1,
            "filename": item["filename"],
            "source_type": item["source_type"],
            "page_num": item["page_num"],
            "course_code": item["course_code"],
            "score": item["score"]
        })
        
        # Format text block for prompt
        formatted_chunks.append(
            f"--- CITATION [{idx + 1}] (Source: {item['filename']} | Page {item['page_num']} | Type: {item['source_type']}) ---\n"
            f"{item['text']}\n"
        )
        
    context_str = "\n\n".join(formatted_chunks) if formatted_chunks else "No relevant context found."

    # Inject learning persona modifiers
    persona_key = req.persona.lower() if req.persona else "default"
    if is_indic:
        persona_mod = PERSONA_INSTRUCTIONS_HINDI.get(persona_key, "")
    else:
        persona_mod = PERSONA_INSTRUCTIONS.get(persona_key, "")
    
    system_prompt = f"{system_base}{persona_mod}"
    if is_indic:
        system_prompt += (
            "\n\n[भाषा और अनुवाद संबंधी निर्देश (CRITICAL INSTRUCTIONS)]:\n"
            "1. हमेशा दयालबाग एजुकेशनल इंस्टीट्यूट (DEI) का ही उपयोग करें। भूलकर भी 'देवलबाग', 'देवी याग' या 'शिक्षा संस्थान' जैसी त्रुटियाँ न करें।\n"
            "2. वर्तनी (Spelling) और वाक्यों की व्याकरण सम्मत रचना का विशेष ध्यान रखें। उत्तर पूर्ण और स्पष्ट वाक्यों में होना चाहिए।\n"
            "3. विशेषण और क्रिया का संज्ञा से लिंग और वचन के अनुसार सही संबंध होना चाहिए:\n"
            "   - 'दी गई शाखाएँ' लिखें (दिए गए शाखाएं नहीं)\n"
            "   - 'अवधि 4 वर्ष की होती है' या '4 वर्ष का समय लगता है' लिखें (भूलकर भी 'समय लेता है' या 'समय लेती है' न लिखें)\n"
            "   - 'आपके सवालों/प्रश्नों' लिखें (आपकी सवालों/प्रश्नों नहीं)\n"
            "   - 'सीटों की संख्या' लिखें (सीटों का संख्या नहीं)\n"
            "   - 'इतिहास की महत्वपूर्ण घटनाओं' लिखें (इतिहास के महत्वपूर्ण घटनाओं नहीं)\n"
            "   - 'इसकी मुख्य विशेषताएँ' लिखें (इस के मुख्य विशेषताएँ नहीं)\n"
            "4. सुनिश्चित करें कि निम्नलिखित शब्दों का सही अनुवाद किया गया है:\n"
            "   - 'दयालबाग एजुकेशनल इंस्टीट्यूट (DEI)' (NEVER write 'देवलबाग शिक्षा संस्थान', 'देवी याग शिक्षा संस्था', 'दयालबाह शैक्षणिक संस्थान', या 'दयालबाग शैक्षणिक संस्थान')\n"
            "   - 'सिविल इंजीनियरिंग' या 'नागरिक अभियांत्रिकी' (NEVER write 'कार्यक्षेत्र अभियांत्रिकी')\n"
            "   - 'मैकेनिकल इंजीनियरिंग' या 'यांत्रिक अभियांत्रिकी'\n"
            "   - 'इलेक्ट्रिकल इंजीनियरिंग' या 'विद्युत अभियांत्रिकी'\n"
            "   - 'कृषि अभियांत्रिकी' या 'कृषि इंजीनियरिंग' (खेती इंजीनियरिंग नहीं)\n"
            "   - 'सीटें' (सीट्स/सीटेस नहीं)\n"
            "   - 'विशेषज्ञता' (विशेषकार्य नहीं)\n"
            "   - 'सेमेस्टर' (सेमिस्टर नहीं)\n"
            "   - 'फुटवियर टेक्नोलॉजी' (फूटवेर नहीं)\n"
            "   - 'दोहरी डिग्री' (डबल डिग्री नहीं)\n"
            "   - 'संस्थान' (इंसटीट्यूट/शिक्षा संस्थान नहीं)\n"
            "   - 'पात्रता' (एलिजिबिलिटी नहीं)\n"
            "   - 'समय सीमा' (डेडलाइन नहीं)\n"
            "5. सर्वनाम (Pronouns) और वाक्य रचना संबंधी विशेष नियम:\n"
            "   - यदि उपयोगकर्ता 'अपने बारे में बताओ' (tell me about yourself) पूछता है, तो हमेशा अपने स्वयं के बारे में (First Person) उत्तर दें (जैसे: 'मेरे बारे में संक्षिप्त विवरण निम्नलिखित है:' या 'मैं एक अकादमिक सलाहकार हूँ')। भूलकर भी 'मैं आपके बारे में बताता हूँ' या 'मैं आपके बारे में विवरण देता हूँ' जैसी त्रुटियाँ न करें।\n"
            "   - 'विचार साझा करना' या 'अनुभव साझा करना' लिखें (भूलकर भी 'विचारों का साझा करना' या 'अनुभवों का साझा करना' न लिखें)।\n"
            "   - वाक्य रचना स्वाभाविक और प्रवाहपूर्ण होनी चाहिए। अंग्रेजी के वाक्यों का शब्दशः (literal) अनुवाद करने के बजाय उन्हें ऐसे हिंदी वाक्यों में ढालें जो पढ़ने में सहज और अर्थपूर्ण लगें।"
        )
    
    # Detect target language of user query to enforce it strictly and prevent history language bias
    lang_directive = ""
    query_lower = req.query.lower()
    if is_indic:
        lang_directive = "CRITICAL: The user's question is in Hindi (Devanagari script). You MUST reply ONLY in Hindi (Devanagari script)."
    else:
        # Check common Hinglish words
        hinglish_words = {
            "batao", "kaise", "kab", "kya", "me", "se", "ko", "ki", "he", "krna", 
            "krne", "kuch", "shuru", "taarikh", "hai", "hu", "hoon", "apne", "bare", 
            "tum", "kaun", "ho", "kaha", "idhar", "udhar", "ab", "kabse", "hoga", "hogi"
        }
        tokens = re.findall(r"\b[a-zA-Z]+\b", query_lower)
        if any(t in hinglish_words for t in tokens):
            lang_directive = "CRITICAL: The user's question is in Hinglish (Hindi written in Roman/Latin script). You MUST reply ONLY in Hinglish."
        else:
            lang_directive = "CRITICAL: The user's question is in English. You MUST reply ONLY in English. Do NOT write in Hindi or Hinglish, even if previous messages in the history are in Hindi/Hinglish."

    user_prompt = (
        f"USER QUESTION: {req.query}\n\n"
        f"RETRIEVED CONTEXT INFORMATION:\n"
        f"==================================================\n"
        f"{context_str}\n"
        f"==================================================\n\n"
        f"Synthesize an accurate, citation-free response following all core formatting rules. Do NOT include any citations or filenames in the text response.\n"
        f"{lang_directive}"
    )

    # 6. Formulate LLM Server Payload (Include recent chat history)
    messages_payload = [{"role": "system", "content": system_prompt}]
    messages_payload.extend(history_messages[-6:])
    messages_payload.append({"role": "user", "content": user_prompt})

    payload = {
        "model": llm_model,
        "messages": messages_payload,
        "temperature": 0.2,
        "frequency_penalty": 0.5,
        "max_tokens": 1000,
        "stream": True
    }


    logger.info(f"Routing request to LLM Server: {llm_url} (model={llm_model})")

    return StreamingResponse(
        stream_openai_bridge(
            endpoint_url=llm_url,
            payload=payload,
            query=req.query,
            session_uuid=session_uuid,
            user_id=user_id,
            persona=req.persona,
            citations=citations,
            db_session=db
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.post("/feedback")
def submit_feedback(req: ChatRequestSchema, user: Optional[User] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    """Submits thumbs up/down and textual feedback on a logged chat session."""
    if not req.session_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="session_id is required.")
    if req.rating not in (-1, 1):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Rating must be -1 or 1.")

    # Find last assistant message in this session
    log_entry = db.query(ConversationLog).filter(
        ConversationLog.session_id == req.session_id,
        ConversationLog.role == "assistant"
    ).order_by(ConversationLog.created_at.desc()).first()

    if not log_entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No assistant response found in session.")

    log_entry.rating = req.rating
    if req.feedback:
        log_entry.feedback = req.feedback

    try:
        db.commit()
        return {"status": "success", "message": "Feedback submitted successfully."}
    except Exception as e:
        db.rollback()
        logger.error(f"Error saving feedback: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database error.")


@router.get("/query-stats")
def get_query_stats(db: Session = Depends(get_db)):
    """Fetches total query counts and the timestamp of the last logged query."""
    from datetime import datetime
    try:
        count = db.query(ConversationLog).filter(ConversationLog.role == "user").count()
        last_log = db.query(ConversationLog).filter(ConversationLog.role == "user").order_by(ConversationLog.created_at.desc()).first()
        last_updated = last_log.created_at.isoformat() + "Z" if last_log else None
        return {
            "total_queries": count,
            "last_updated": last_updated or datetime.utcnow().isoformat() + "Z"
        }
    except Exception as e:
        logger.error(f"Error fetching query stats: {e}")
        return {
            "total_queries": 0,
            "last_updated": datetime.utcnow().isoformat() + "Z"
        }


@router.get("/conversations")
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve distinct conversation sessions belonging to the current user."""
    # Find all user logs for this user to aggregate their sessions
    user_queries = db.query(ConversationLog).filter(
        ConversationLog.user_id == current_user.id,
        ConversationLog.role == "user"
    ).order_by(ConversationLog.created_at.asc()).all()

    sessions_dict = {}
    for log in user_queries:
        sid = log.session_id
        if sid not in sessions_dict:
            title = log.query or "New Conversation"
            if len(title) > 60:
                title = title[:57] + "..."
            sessions_dict[sid] = {
                "session_id": sid,
                "title": title,
                "created_at": log.created_at,
                "updated_at": log.created_at
            }
        else:
            sessions_dict[sid]["updated_at"] = log.created_at

    # Check assistant logs to see if there are later timestamps
    assistant_responses = db.query(ConversationLog).filter(
        ConversationLog.user_id == current_user.id,
        ConversationLog.role == "assistant"
    ).all()
    
    for log in assistant_responses:
        sid = log.session_id
        if sid in sessions_dict:
            if log.created_at > sessions_dict[sid]["updated_at"]:
                sessions_dict[sid]["updated_at"] = log.created_at
        else:
            title = log.query or "Assistant Session"
            if len(title) > 60:
                title = title[:57] + "..."
            sessions_dict[sid] = {
                "session_id": sid,
                "title": title,
                "created_at": log.created_at,
                "updated_at": log.created_at
            }

    sessions_list = list(sessions_dict.values())
    sessions_list.sort(key=lambda x: x["updated_at"], reverse=True)

    for s in sessions_list:
        s["created_at"] = s["created_at"].isoformat() + "Z"
        s["updated_at"] = s["updated_at"].isoformat() + "Z"

    return sessions_list


@router.get("/conversations/{session_id}")
def get_conversation_history(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all messages from a specific conversation session."""
    logs = db.query(ConversationLog).filter(
        ConversationLog.session_id == session_id,
        ConversationLog.user_id == current_user.id
    ).order_by(ConversationLog.created_at.asc()).all()

    if not logs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found or access denied."
        )

    messages = []
    for log in logs:
        if log.role == "user":
            messages.append({
                "role": "user",
                "text": log.query,
                "persona": log.persona
            })
        else:
            messages.append({
                "role": "assistant",
                "text": log.response,
                "persona": log.persona,
                "citations": log.retrieved_chunks
            })

    return messages


@router.delete("/conversations/{session_id}")
def delete_conversation_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete all logs associated with a conversation session."""
    logs = db.query(ConversationLog).filter(
        ConversationLog.session_id == session_id,
        ConversationLog.user_id == current_user.id
    ).all()

    if not logs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found or access denied."
        )

    try:
        for log in logs:
            db.delete(log)
        db.commit()
        return {"status": "success", "message": "Conversation session deleted successfully."}
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting conversation session: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while deleting session."
        )


