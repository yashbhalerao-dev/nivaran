"""User-facing text in English, Hindi and Marathi (chat replies, status labels, notifications)."""
from __future__ import annotations

LANGS = ("en", "hi", "mr")

CHAT = {
    "greeting": {
        "en": "Namaste! I am Nivaran, your grievance assistant. Tell me your problem in Marathi, Hindi or English – type it or use the mic. I will prepare a draft for you to check and confirm.",
        "hi": "नमस्ते! मैं निवारण हूँ, आपका शिकायत सहायक। अपनी समस्या मराठी, हिंदी या अंग्रेज़ी में लिखें या माइक से बोलें। मैं एक ड्राफ़्ट तैयार करूँगा, आप उसे जाँचकर पुष्टि करें।",
        "mr": "नमस्कार! मी निवारण, तुमचा तक्रार सहाय्यक. तुमची समस्या मराठी, हिंदी किंवा इंग्रजीत लिहा किंवा माइकवर सांगा. मी मसुदा तयार करतो, तो तपासून तुम्ही निश्चित करा.",
    },
    "ask_taluka": {
        "en": "Which taluka is this in? (for example Bhokar, Kinwat, Nanded)",
        "hi": "यह किस तालुका में है? (जैसे भोकर, किनवट, नांदेड)",
        "mr": "ही समस्या कोणत्या तालुक्यात आहे? (उदा. भोकर, किनवट, नांदेड)",
    },
    "ask_more": {
        "en": "Please describe the problem in a little more detail.",
        "hi": "कृपया समस्या को थोड़ा और विस्तार से बताइए।",
        "mr": "कृपया समस्या थोडी अधिक तपशिलात सांगा.",
    },
    "draft_ready": {
        "en": "I have prepared a draft. Please check it, correct anything that is wrong, and confirm.",
        "hi": "मैंने ड्राफ़्ट तैयार किया है। कृपया जाँचें, गलती हो तो सुधारें और पुष्टि करें।",
        "mr": "मी मसुदा तयार केला आहे. कृपया तपासा, चुकलेले बदला आणि निश्चित करा.",
    },
    "sensitive_notice": {
        "en": "This looks like a sensitive matter. A human officer will review it, it will never be closed automatically, and your identity will be kept confidential.",
        "hi": "यह संवेदनशील मामला लगता है। इसे मानव अधिकारी देखेंगे, यह कभी अपने-आप बंद नहीं होगा और आपकी पहचान गोपनीय रखी जाएगी।",
        "mr": "हे संवेदनशील प्रकरण दिसते. मानवी अधिकारी त्याची पाहणी करतील, ते आपोआप कधीच बंद होणार नाही आणि तुमची ओळख गोपनीय ठेवली जाईल.",
    },
    "submitted": {
        "en": "Your complaint is registered. Reference number: {ref}.",
        "hi": "आपकी शिकायत दर्ज हो गई है। संदर्भ क्रमांक: {ref}।",
        "mr": "तुमची तक्रार नोंदवली गेली आहे. संदर्भ क्रमांक: {ref}.",
    },
    "status_human": {
        "en": "A human officer will review it. Expected response by {due}.",
        "hi": "इसे एक मानव अधिकारी देखेंगे। अपेक्षित समय-सीमा: {due}।",
        "mr": "मानवी अधिकारी याची पाहणी करतील. अपेक्षित मुदत: {due}.",
    },
    "status_auto": {
        "en": "I have routed it to {dept}. It is marked as resolved by the AI – please confirm or dispute it on the tracking page. Expected by {due}.",
        "hi": "मैंने इसे {dept} को भेज दिया है। इसे AI द्वारा हल दर्शाया गया है — कृपया ट्रैकिंग पेज पर पुष्टि करें या आपत्ति दर्ज करें। अपेक्षित समय: {due}।",
        "mr": "मी हे {dept} कडे पाठवले आहे. AI ने ते निकाली काढले असे नोंदवले आहे — कृपया ट्रॅकिंग पेजवर निश्चित करा किंवा हरकत नोंदवा. अपेक्षित मुदत: {due}.",
    },
    "not_found": {
        "en": "I could not find a grievance with reference {ref}.",
        "hi": "संदर्भ {ref} वाली शिकायत नहीं मिली।",
        "mr": "संदर्भ {ref} असलेली तक्रार सापडली नाही.",
    },
    "track": {
        "en": "Status of {ref}: {status}. Department: {dept}. Due by {due}.",
        "hi": "{ref} की स्थिति: {status}। विभाग: {dept}। अपेक्षित समय: {due}।",
        "mr": "{ref} ची स्थिती: {status}. विभाग: {dept}. अपेक्षित मुदत: {due}.",
    },
    "edit_again": {
        "en": "Okay – tell me what should change, or add more details.",
        "hi": "ठीक है — बताइए क्या बदलना है या और जानकारी जोड़ें।",
        "mr": "ठीक आहे — काय बदलायचे ते सांगा किंवा आणखी माहिती जोडा.",
    },
}

STATUS_LABEL = {
    "SUBMITTED": {"en": "Submitted", "hi": "जमा हुआ", "mr": "सादर"},
    "UNDER_HUMAN_REVIEW": {"en": "Under human review", "hi": "मानव समीक्षा में", "mr": "मानवी पडताळणीत"},
    "ROUTED": {"en": "Routed to department", "hi": "विभाग को भेजा गया", "mr": "विभागाकडे पाठवले"},
    "RESOLVED_PENDING": {"en": "Resolved – awaiting your confirmation", "hi": "हल — आपकी पुष्टि की प्रतीक्षा", "mr": "निराकरण — तुमच्या पुष्टीची प्रतीक्षा"},
    "CLOSED": {"en": "Closed", "hi": "बंद", "mr": "बंद"},
    "REOPENED": {"en": "Reopened", "hi": "फिर से खोला गया", "mr": "पुन्हा उघडले"},
}

NOTIFY = {
    "photo_after": {
        "en": ("{ref}: photo of the work added", "An officer added a photo of the work on your complaint {ref}. Please look at it and confirm whether the problem is fixed: {url}"),
        "hi": ("{ref}: काम की फ़ोटो जोड़ी गई", "एक अधिकारी ने आपकी शिकायत {ref} पर काम की फ़ोटो जोड़ी है। कृपया देखकर बताएँ कि समस्या ठीक हुई या नहीं: {url}"),
        "mr": ("{ref}: कामाचा फोटो जोडला", "एका अधिकाऱ्याने तुमच्या तक्रारीवर {ref} कामाचा फोटो जोडला आहे. कृपया पाहून समस्या सुटली की नाही ते सांगा: {url}"),
    },
    "replied": {
        "en": ("{ref}: a message from the department", "The department has written to you about complaint {ref}. Read it at {url}."),
        "hi": ("{ref}: विभाग का संदेश", "विभाग ने आपकी शिकायत {ref} के बारे में आपको लिखा है। पढ़ें: {url}"),
        "mr": ("{ref}: विभागाचा संदेश", "विभागाने तुमच्या तक्रारीबद्दल {ref} तुम्हाला लिहिले आहे. वाचा: {url}"),
    },
    "escalated": {
        "en": ("{ref}: escalated", "Your complaint {ref} passed its deadline, so it has been escalated to the District Grievance Coordination Cell. Track it at {url}."),
        "hi": ("{ref}: ऊपर भेजी गई", "आपकी शिकायत {ref} की समय-सीमा निकल गई, इसलिए इसे ज़िला शिकायत समन्वय प्रकोष्ठ को भेजा गया है। ट्रैक करें: {url}"),
        "mr": ("{ref}: वरिष्ठांकडे पाठवली", "तुमच्या तक्रारीची {ref} मुदत संपली, म्हणून ती जिल्हा तक्रार समन्वय कक्षाकडे पाठवली आहे. ट्रॅक करा: {url}"),
    },
    "received": {
        "en": ("Complaint {ref} received", "We have received your complaint. Reference: {ref}. Track it at {url}."),
        "hi": ("शिकायत {ref} प्राप्त", "हमने आपकी शिकायत प्राप्त कर ली है। संदर्भ: {ref}। ट्रैक करें: {url}"),
        "mr": ("तक्रार {ref} प्राप्त", "आम्ही तुमची तक्रार स्वीकारली आहे. संदर्भ: {ref}. ट्रॅक करा: {url}"),
    },
    "human_review": {
        "en": ("{ref}: a human officer is reviewing", "Your complaint {ref} is with {dept}. A human officer will review it by {due}. It will not be closed automatically."),
        "hi": ("{ref}: मानव अधिकारी समीक्षा कर रहे हैं", "आपकी शिकायत {ref} {dept} के पास है। एक मानव अधिकारी {due} तक इसकी समीक्षा करेंगे। यह अपने-आप बंद नहीं होगी।"),
        "mr": ("{ref}: मानवी अधिकारी पाहणी करत आहेत", "तुमची तक्रार {ref} {dept} कडे आहे. मानवी अधिकारी {due} पर्यंत पाहणी करतील. ती आपोआप बंद होणार नाही."),
    },
    "auto_resolved": {
        "en": ("{ref}: routed and marked resolved", "Your complaint {ref} was routed to {dept}. The AI marked it resolved – please confirm or dispute at {url}. Expected by {due}."),
        "hi": ("{ref}: भेजी गई और हल दर्शाई गई", "आपकी शिकायत {ref} {dept} को भेजी गई। AI ने इसे हल दर्शाया — कृपया {url} पर पुष्टि करें या आपत्ति दर्ज करें। अपेक्षित समय: {due}।"),
        "mr": ("{ref}: पाठवली आणि निराकरण दाखवले", "तुमची तक्रार {ref} {dept} कडे पाठवली. AI ने ती निकाली दाखवली — कृपया {url} वर निश्चित करा किंवा हरकत नोंदवा. अपेक्षित मुदत: {due}."),
    },
    "reopened": {
        "en": ("{ref}: reopened", "Your dispute was recorded. Complaint {ref} is reopened and sent to a human officer at {dept}."),
        "hi": ("{ref}: फिर से खोली गई", "आपकी आपत्ति दर्ज हो गई। शिकायत {ref} फिर से खोली गई और {dept} के मानव अधिकारी को भेजी गई।"),
        "mr": ("{ref}: पुन्हा उघडली", "तुमची हरकत नोंदवली गेली. तक्रार {ref} पुन्हा उघडली आणि {dept} मधील मानवी अधिकाऱ्याकडे पाठवली."),
    },
    "closed": {
        "en": ("{ref}: closed", "Thank you for confirming. Complaint {ref} is closed."),
        "hi": ("{ref}: बंद", "पुष्टि के लिए धन्यवाद। शिकायत {ref} बंद है।"),
        "mr": ("{ref}: बंद", "पुष्टी केल्याबद्दल धन्यवाद. तक्रार {ref} बंद आहे."),
    },
}


def t(group: dict, key: str, lang: str, **kw) -> str:
    entry = group[key]
    text = entry.get(lang) or entry["en"]
    return text.format(**kw) if kw else text


def chat(key: str, lang: str, **kw) -> str:
    return t(CHAT, key, lang, **kw)


def status_label(status: str, lang: str) -> str:
    return STATUS_LABEL.get(status, {}).get(lang) or STATUS_LABEL.get(status, {}).get("en") or status


def notification(event: str, lang: str, **kw) -> tuple[str, str]:
    subject, body = NOTIFY[event].get(lang) or NOTIFY[event]["en"]
    return subject.format(**kw), body.format(**kw)
