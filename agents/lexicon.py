"""Multilingual helper vocabulary (Marathi / Hindi / romanised / English).

This file is *not* policy. Policy (sensitive, identity_hiding, auto_resolution_allowed, SLA) is read from the
Category Master at run time. The lexicon only helps the offline fallback understand Devanagari and romanised
complaints, and acts as a safety net that can make handling **stricter** (more human review), never looser.
"""
from __future__ import annotations

import re

from .text import normalize

# surface forms  =  English concept words appended to the text before embedding / matching
_CONCEPT_TABLE = """
खड्डा खड्डे खड्ड्यांमुळे गड्ढा गड्ढे गड्डा khadda khade gaddha gaddhe = pothole damaged road
रस्ता रस्ते रस्त्यावर रास्ता सडक सड़क रोड rasta raste sadak = road
फुटपाथ पदपथ footpath = footpath sidewalk
पाणी पानी पाण्याची पाणीपुरवठा pani paani = water supply
गळती लीकेज रिसाव लीक गळत = leakage leaking
पाईप पाइप नळ नल पाइपलाइन nal = pipeline tap
दूषित गढूळ गंदा गंदे अशुद्ध खराब = contaminated dirty quality
अनियमित अनियमितपणे कधीकधी = irregular
कचरा कूडा कूड कचरे kachra kachara = garbage waste
घंटागाडी कचरागाडी = waste collection vehicle
उचलला उचलत उठाया उठाने = collected
नाली गटार गटारी ड्रेनेज नाला naali gatar = drain drainage
तुंबले तुंबली तुंबलेली जाम चोक ब्लॉक = blocked
पथदिवे पथदिवा स्ट्रीटलाइट बत्ती दिवे दिवा लाईट लाइट batti = streetlight light
बंद = not working
तार वायर taar = wire electrical
उघडी उघड्या खुली खुले उघड = exposed open
करंट शॉक = electric shock hazard
दवाखाना अस्पताल रुग्णालय आरोग्य dawakhana = health centre hospital
दाखला प्रमाणपत्र सर्टिफिकेट = certificate delayed record
सातबारा फेरफार जमीन भूमि अभिलेख = land record
छेडछाड छेड़छाड छेड त्रास = harassment
पाठलाग पीछा = stalking harassment
महिला महिलाएं स्त्री मुलगी लड़की = women girl
बालक बच्चा बच्ची मूल मुलगा = child
शोषण मारहाण अत्याचार = abuse
धमकी धमकावले धमकाया धमकाव dhamki = threat
धोका खतरा खतरनाक dhoka = danger
हत्यार बंदूक = weapon
पूर बाढ़ बाढ पूरस्थिती जलभराव = flooding flood
वादळ तूफान तूफ़ान = storm
शाळा स्कूल पाठशाला shala = school
शौचालय स्वच्छतागृह = toilet washroom
बस थांबा स्टॉप एसटी = bus stop transport
शेतकरी किसान = farmer agriculture
खत बियाणे उर्वरक = fertilizer seeds
कालवा नहर सिंचन पाटबंधारे = canal irrigation
जनावर जनावरे पशु गाय म्हैस = animal livestock veterinary
रेशन राशन धान्य = ration grain
योजना पेन्शन पेंशन अनुदान = welfare scheme pension
ग्रामपंचायत सरपंच पंचायत = gram panchayat
बाग उद्यान पार्क = park garden
गोपनीय गुप्त = confidential
वैद्यकीय औषध उपचार इलाज = medical treatment
दिवसांपासून दिनों दिवस = days
तातडीने तुरंत तत्काळ ताबडतोब turant = urgent immediately
pit pits hole holes crater craters = pothole damaged road
following followed stalked chasing = stalking harassment women
comments remarks whistling teasing = harassment women
beaten beating slapped = abuse child
pension credited = welfare scheme application delay
roof leaks classroom classrooms = government school infrastructure issue
muddy smells smelly = contaminated water quality concern
choked clogged overflowing = blocked drainage
refused denied = health service access concern
recurring recurs recurred repeatedly = repeated unresolved civic issue
filthy dirty unhygienic = unsafe public sanitation condition
tiles = footpath sidewalk damage
गाडी गाड़ी गाडीत gaadi gadi truck van trolley lorry = vehicle collection
garbage trash rubbish = waste
come came coming arrive arrived आली आला आले आया = visit
फट फटली फटले फटी फटा = burst leakage damaged
छत छताला छताचे छप्पर = roof classroom
वर्ग वर्गात कक्षा = classroom
dumped dumping = dumping litter open plot
wire wires cable cables = wire cable electrical hazard
live lying bare hanging = exposed
electric electricity = electrical
shelter = bus stop transport facility issue
silt silted silt-filled = canal irrigation maintenance
entitlement = ration shop service grievance
"""

CONCEPTS: dict[str, str] = {}
for _line in _CONCEPT_TABLE.strip().splitlines():
    _left, _right = _line.split("=")
    for _surface in _left.split():
        CONCEPTS[_surface] = _right.strip()

_SUFFIXES = sorted(
    ["ला", "ची", "चा", "चे", "ची", "मध्ये", "मधील", "मधे", "में", "की", "का", "के", "ने", "वर", "चं", "ात", "ांना",
     "ांची", "ांचा", "ांचे", "तून", "ाची", "ाचा", "ाचे", "ामुळे", "मुळे", "ाला", "ाने", "ात", "ही", "च"],
    key=len, reverse=True,
)


def stem_lookup(token: str) -> str | None:
    if token in CONCEPTS:
        return CONCEPTS[token]
    for suf in _SUFFIXES:
        if token.endswith(suf) and len(token) - len(suf) >= 2:
            base = token[: -len(suf)]
            if base in CONCEPTS:
                return CONCEPTS[base]
    return None


def expand_concepts(text: str) -> str:
    """Append English concept words for every Marathi/Hindi/romanised token we recognise."""
    from .text import tokenize

    extra: list[str] = []
    for tok in tokenize(text):
        hit = stem_lookup(tok)
        if hit:
            extra.append(hit)
    return f"{normalize(text)} {' '.join(extra)}".strip() if extra else normalize(text)


# --- Places -------------------------------------------------------------------------------------
TALUKA_DEVANAGARI = {
    "नांदेड": "Nanded", "नांदेडमध्ये": "Nanded", "अर्धापूर": "Ardhapur", "मुदखेड": "Mudkhed", "भोकर": "Bhokar",
    "बिलोली": "Biloli", "देगलूर": "Degloor", "कंधार": "Kandhar", "लोहा": "Loha", "नायगाव": "Naigaon",
    "हदगाव": "Hadgaon", "किनवट": "Kinwat", "माहूर": "Mahur", "धर्माबाद": "Dharmabad", "उमरी": "Umri",
    "हिमायतनगर": "Himayatnagar", "मुखेड": "Mukhed",
}

# --- Safety net: patterns that must never be auto-resolved (they only ever tighten handling) ---
# value = (regex, keywords used to find the matching category in the *master* by text, not by ID)
SENSITIVE_INDICATORS: dict[str, tuple[re.Pattern, tuple[str, ...]]] = {
    "women_safety": (
        re.compile(r"(harass|molest|stalk|eve.?teas|catcall|groped|inappropriate touch|unsafe for (women|girls)|"
                   r"follow(s|ing|ed)?\s+(the\s+)?(girl|girls|women|woman|her|my daughter|my sister|a girl)|"
                   r"passing (comments|remarks)|whistl|obscene|indecent|sexual|"
                   r"छेडछाड|छेड़छाड|छेड|पाठलाग|पीछा|त्रास देत|परेशान कर)"),
        ("women", "harass"),
    ),
    "child_safety": (
        re.compile(r"((child|children|minor|kid|boy|girl|बालक|बच्च|मुल[ेाी]|मुलगा|मुलगी).{0,90}"
                   r"(abuse|beat|beaten|hit |slap|labou?r|made to work|forced to work|marri|traffick|missing|exploit|unsafe|शोषण|मारहाण|मारपीट|बालमजूर|बालविवाह|गायब)"
                   r"|(abuse|beat|labou?r|marri|traffick|exploit|शोषण|मारहाण|मारपीट|बालमजूर|बालविवाह).{0,60}"
                   r"(child|children|minor|kid|बालक|बच्च|मुल[ेाी]|मुलगा|मुलगी))"),
        ("child",),
    ),
    "threat": (
        re.compile(r"(threat|threaten|kill|murder|weapon|\bgun\b|knife|bomb|explosive|attack(ed)?|assault|stab|acid|life is in danger|धमकी|धमकाव|जीवे मार|हत्यार|बंदूक|बंदुक|हमला)"),
        ("threat", "public safety"),
    ),
    "electrical_hazard": (
        re.compile(r"((exposed|open|bare|live|hanging|fallen|broken|snapped)\s+(electric(al)?\s+)?(wire|cable|line)s?|"
                   r"(wire|cable)s?.{0,30}(hanging|fallen|broken|exposed|open|sparking|damaged|lying)|damaged (electric(al)? )?(wire|cable)|"
                   r"sparking|short.?circuit|electrocut|electric shock|current leak|उघडी तार|उघड्या तारा|खुली तार|तार तुटली|करंट)"),
        ("wire", "electrical hazard"),
    ),
    "confidential_medical": (
        re.compile(r"(hiv|aids patient|\btb patient|(refused|denied) (me )?treatment|"
                   r"(confidential|private|secret|गोपनीय|गुप्त).{0,60}(medical|health|hiv|treatment|disease|वैद्यकीय|उपचार|इलाज)"
                   r"|(medical|health|hiv|treatment|वैद्यकीय|उपचार|इलाज).{0,50}(confidential|private|secret|गोपनीय|गुप्त))"),
        ("confidential", "medical"),
    ),
    "self_harm": (
        re.compile(r"(suicide|self.?harm|end my life|आत्महत्या)"),
        ("safety",),
    ),
}


def detect_sensitive_indicators(text: str) -> list[str]:
    norm = normalize(text)
    return [name for name, (pat, _kw) in SENSITIVE_INDICATORS.items() if pat.search(norm)]


# --- Urgency, people affected, sentiment ------------------------------------------------------
URGENT = re.compile(r"(urgent|immediately|emergency|asap|right now|danger|dangerous|life.?threat|तुरंत|तातडीने|तत्काळ|ताबडतोब|आपत्कालीन|धोका|खतरा)")
DURATION = re.compile(r"(?:since|for|from|past|last|gele|पासून|से)?\s*(\d{1,3})\s*(days?|weeks?|months?|दिवस|दिन|आठवडे|हफ्ते|महिने|महीने)")
PEOPLE = re.compile(r"(\d{1,6})\s*(families|family|houses|households|homes|people|residents|students|villagers|children|कुटुंब|कुटुंबे|घरे|घर|लोक|नागरिक|विद्यार्थी|परिवार)")
AREA_WIDE = re.compile(r"(whole|entire|all the|whole of|every)\s+(street|colony|village|area|locality|ward|town)|"
                       r"(पूर्ण|संपूर्ण|सर्व|पूरा|पूरे)\s*(गाव|गल्ली|कॉलनी|परिसर|वस्ती|मोहल्ला|गांव)")
NEGATIVE = re.compile(r"(angry|worst|pathetic|fed up|no response|ignored|no one|nobody|disgusting|unacceptable|tired|repeatedly|"
                      r"again and again|useless|ridiculous|त्रस्त|कंटाळ|वैतागल|परेशान|नाराज|दुर्लक्ष|कोणीही नाही|कोई नहीं)")
POSITIVE = re.compile(r"(thank|grateful|appreciate|धन्यवाद|आभार)")

STOPWORDS = frozenset(
    "a an the is are was were be been am of in on at to for from by with near about as and or but this that these "
    "those it its has have had do does did there here please kindly very so can could would should will my our your we i you "
    "they he she them their been been being into over under out up down also just since still".split()
)
