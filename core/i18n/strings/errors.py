"""Messages the server sends back for sign-in, sign-up, one-time codes and forms."""
S = {
    "err.too_many_attempts": (
        "Too many attempts. Wait 15 minutes and try again.",
        "बहुत ज़्यादा कोशिशें हो गईं। 15 मिनट रुककर फिर कोशिश करें।",
        "खूप प्रयत्न झाले. १५ मिनिटे थांबा आणि पुन्हा प्रयत्न करा.",
    ),
    "err.bad_credentials": (
        "The email, mobile number or password is not right.",
        "ईमेल, मोबाइल नंबर या पासवर्ड सही नहीं है।",
        "ईमेल, मोबाइल क्रमांक किंवा पासवर्ड बरोबर नाही.",
    ),
    "err.use_staff_login": (
        "This is a staff account. Use the officer sign-in page.",
        "यह कर्मचारी खाता है। कृपया अधिकारी साइन-इन पेज का उपयोग करें।",
        "हे कर्मचारी खाते आहे. कृपया अधिकारी साइन-इन पेज वापरा.",
    ),
    "err.use_citizen_login": (
        "This is a citizen account. Use the citizen sign-in page.",
        "यह नागरिक खाता है। कृपया नागरिक साइन-इन पेज का उपयोग करें।",
        "हे नागरिक खाते आहे. कृपया नागरिक साइन-इन पेज वापरा.",
    ),
    "err.name_short": ("Enter your name.", "अपना नाम लिखें।", "तुमचे नाव लिहा."),
    "err.email_invalid": ("Enter a valid email address.", "सही ईमेल पता लिखें।", "योग्य ईमेल पत्ता लिहा."),
    "err.email_taken": (
        "An account with this email already exists. Sign in instead.",
        "इस ईमेल से खाता पहले से है। साइन इन करें।",
        "या ईमेलने खाते आधीच आहे. साइन इन करा.",
    ),
    "err.phone_invalid": (
        "Enter a valid 10-digit Indian mobile number.",
        "सही 10 अंकों का भारतीय मोबाइल नंबर लिखें।",
        "योग्य १० अंकी भारतीय मोबाइल क्रमांक लिहा.",
    ),
    "err.phone_taken": (
        "An account with this mobile number already exists. Sign in instead.",
        "इस मोबाइल नंबर से खाता पहले से है। साइन इन करें।",
        "या मोबाइल क्रमांकाने खाते आधीच आहे. साइन इन करा.",
    ),
    "err.password_mismatch": ("The two passwords do not match.", "दोनों पासवर्ड मेल नहीं खाते।", "दोन्ही पासवर्ड जुळत नाहीत."),
    "err.password_weak": (
        "Choose a stronger password: at least 8 characters, not a common word or only numbers.",
        "मज़बूत पासवर्ड चुनें: कम से कम 8 अक्षर, कोई आम शब्द या सिर्फ़ अंक नहीं।",
        "मजबूत पासवर्ड निवडा: किमान ८ अक्षरे, सामान्य शब्द किंवा फक्त अंक नको.",
    ),
    "err.consent_needed": (
        "Please tick the box to agree to how your details are kept.",
        "कृपया अपनी जानकारी रखे जाने की सहमति वाले बॉक्स पर निशान लगाएँ।",
        "तुमची माहिती कशी ठेवली जाते याला संमती देणाऱ्या चौकटीत खूण करा.",
    ),
    "err.contact_invalid": (
        "Please give your name, a valid email and a message of at least 10 characters.",
        "कृपया अपना नाम, सही ईमेल और कम से कम 10 अक्षरों का संदेश लिखें।",
        "कृपया तुमचे नाव, योग्य ईमेल आणि किमान १० अक्षरांचा संदेश लिहा.",
    ),
    "err.otp_no_destination": (
        "There is no number or email to send a code to.",
        "कोड भेजने के लिए कोई नंबर या ईमेल नहीं है।",
        "कोड पाठवण्यासाठी क्रमांक किंवा ईमेल नाही.",
    ),
    "err.otp_not_configured": (
        "Sending codes is not set up on this server yet. Ask the administrator.",
        "इस सर्वर पर कोड भेजने की सुविधा अभी चालू नहीं है। प्रशासक से संपर्क करें।",
        "या सर्व्हरवर कोड पाठवण्याची सोय अजून सुरू नाही. प्रशासकांशी संपर्क साधा.",
    ),
    "err.otp_too_many": (
        "Too many codes were requested. Try again in an hour.",
        "बहुत ज़्यादा कोड माँगे गए। एक घंटे बाद फिर कोशिश करें।",
        "खूप कोड मागितले गेले. एका तासाने पुन्हा प्रयत्न करा.",
    ),
    "err.otp_delivery_failed": (
        "The code could not be sent. Try again in a moment.",
        "कोड भेजा नहीं जा सका। थोड़ी देर बाद फिर कोशिश करें।",
        "कोड पाठवता आला नाही. थोड्या वेळाने पुन्हा प्रयत्न करा.",
    ),
    "err.otp_none_pending": (
        "No code is waiting. Ask for a new code.",
        "कोई कोड प्रतीक्षा में नहीं है। नया कोड माँगें।",
        "कोणताही कोड प्रलंबित नाही. नवीन कोड मागवा.",
    ),
    "err.otp_expired": (
        "This code has expired. Ask for a new one.",
        "यह कोड समाप्त हो चुका है। नया कोड माँगें।",
        "हा कोड कालबाह्य झाला आहे. नवीन कोड मागवा.",
    ),
    "err.otp_locked": (
        "Too many wrong tries for this code. Ask for a new one.",
        "इस कोड के लिए बहुत ग़लत कोशिशें हो गईं। नया कोड माँगें।",
        "या कोडसाठी खूप चुकीचे प्रयत्न झाले. नवीन कोड मागवा.",
    ),
    "err.otp_wrong": ("The code is not right.", "कोड सही नहीं है।", "कोड बरोबर नाही."),
    "err.sign_in_needed": (
        "Sign in to continue.", "आगे बढ़ने के लिए साइन इन करें।", "पुढे जाण्यासाठी साइन इन करा.",
    ),
    "err.verify_needed": (
        "Confirm your mobile number first. It takes a minute.",
        "पहले अपना मोबाइल नंबर पक्का करें। इसमें एक मिनट लगता है।",
        "आधी तुमचा मोबाइल क्रमांक निश्चित करा. यास एक मिनिट लागतो.",
    ),
    "err.staff_only": (
        "This part of Nivaran is for department staff.",
        "निवारण का यह हिस्सा विभागीय कर्मचारियों के लिए है।",
        "निवारणचा हा भाग विभागीय कर्मचाऱ्यांसाठी आहे.",
    ),
    "err.citizens_only": (
        "Only citizens can file complaints. Staff work from the officer dashboard.",
        "शिकायत सिर्फ़ नागरिक दर्ज कर सकते हैं। कर्मचारी अधिकारी डैशबोर्ड से काम करते हैं।",
        "तक्रार फक्त नागरिक नोंदवू शकतात. कर्मचारी अधिकारी डॅशबोर्डवरून काम करतात.",
    ),
    "err.demo_read_only": (
        "The public demo account is read-only and cannot file a complaint.",
        "सार्वजनिक डेमो खाते केवल देखने के लिए है और शिकायत दर्ज नहीं कर सकता।",
        "सार्वजनिक डेमो खाते फक्त पाहण्यासाठी आहे आणि तक्रार नोंदवू शकत नाही.",
    ),
}

S.update({
    "err.cannot_confirm": (
        "Only a complaint marked as resolved can be confirmed.", "सिर्फ़ हल दर्शाई गई शिकायत की पुष्टि की जा सकती है।",
        "फक्त निकाली काढल्याचे नोंदवलेल्या तक्रारीचीच पुष्टी करता येते.",
    ),
    "err.cannot_dispute": (
        "Only a complaint marked as resolved can be disputed.", "सिर्फ़ हल दर्शाई गई शिकायत पर आपत्ति दर्ज की जा सकती है।",
        "फक्त निकाली काढल्याचे नोंदवलेल्या तक्रारीवरच हरकत नोंदवता येते.",
    ),
    "err.review_decision": (
        "Choose to accept the routing or to change the department.", "रूटिंग स्वीकार करें या विभाग बदलें।", "रूटिंग स्वीकारा किंवा विभाग बदला.",
    ),
    "err.case_closed": ("This complaint is closed.", "यह शिकायत बंद है।", "ही तक्रार बंद आहे."),
    "err.reveal_protected": (
        "This complaint is confidential. The citizen's details cannot be shown.", "यह शिकायत गोपनीय है। नागरिक की जानकारी नहीं दिखाई जा सकती।",
        "ही तक्रार गोपनीय आहे. नागरिकाची माहिती दाखवता येत नाही.",
    ),
    "err.reveal_no_consent": (
        "The citizen did not agree to be contacted about this complaint.", "नागरिक ने इस शिकायत पर संपर्क के लिए सहमति नहीं दी है।",
        "नागरिकाने या तक्रारीबाबत संपर्कासाठी संमती दिलेली नाही.",
    ),
    "err.reveal_reason": (
        "Write a short reason (at least 5 characters). It is recorded in the audit log.", "एक छोटा कारण लिखें (कम से कम 5 अक्षर)। यह ऑडिट लॉग में दर्ज होगा।",
        "थोडक्यात कारण लिहा (किमान ५ अक्षरे). ते ऑडिट लॉगमध्ये नोंदवले जाईल.",
    ),
    # --- photos
    "err.photo_none": ("Choose a photo to upload.", "अपलोड करने के लिए फ़ोटो चुनें।", "अपलोड करण्यासाठी फोटो निवडा."),
    "err.photo_empty": ("The file is empty.", "फ़ाइल खाली है।", "फाइल रिकामी आहे."),
    "err.photo_big": ("The photo is larger than {mb} MB.", "फ़ोटो {mb} MB से बड़ी है।", "फोटो {mb} MB पेक्षा मोठा आहे."),
    "err.photo_unreadable": (
        "This file is not a readable JPEG, PNG or WebP image.", "यह फ़ाइल पढ़ी जा सकने वाली JPEG, PNG या WebP तस्वीर नहीं है।",
        "ही फाइल वाचता येणारी JPEG, PNG किंवा WebP प्रतिमा नाही.",
    ),
    "err.photo_format": ("Only JPEG, PNG and WebP photos are accepted.", "सिर्फ़ JPEG, PNG और WebP फ़ोटो स्वीकार की जाती हैं।", "फक्त JPEG, PNG आणि WebP फोटो स्वीकारले जातात."),
    "err.photo_small": (
        "The photo is too small to be useful (at least 80 pixels on each side).", "फ़ोटो इतनी छोटी है कि काम की नहीं (हर तरफ़ कम से कम 80 पिक्सेल)।",
        "फोटो उपयोगी ठरण्यासाठी खूपच लहान आहे (प्रत्येक बाजूला किमान ८० पिक्सेल).",
    ),
    "err.photo_blank": ("The photo looks blank. Please take it again.", "फ़ोटो खाली दिखती है। कृपया दोबारा खींचें।", "फोटो रिकामा दिसतो. कृपया पुन्हा काढा."),
    "err.photo_confidential": (
        "Photos are not accepted on confidential complaints because a photo can identify people. Describe the place in words instead.",
        "गोपनीय शिकायतों पर फ़ोटो स्वीकार नहीं की जातीं क्योंकि फ़ोटो से लोगों की पहचान हो सकती है। जगह को शब्दों में बताइए।",
        "गोपनीय तक्रारींवर फोटो स्वीकारले जात नाहीत कारण फोटोमुळे लोकांची ओळख पटू शकते. जागेचे वर्णन शब्दांत करा.",
    ),
    "err.photo_limit": ("At most {n} photos can be added for each stage.", "हर चरण के लिए अधिकतम {n} फ़ोटो जोड़ी जा सकती हैं।", "प्रत्येक टप्प्यासाठी जास्तीत जास्त {n} फोटो जोडता येतात."),
    "err.photo_dup": ("This photo has already been added.", "यह फ़ोटो पहले ही जोड़ी जा चुकी है।", "हा फोटो आधीच जोडला आहे."),
    "err.photo_closed": (
        "This complaint is closed. File a new complaint to add a new photo.", "यह शिकायत बंद है। नई फ़ोटो जोड़ने के लिए नई शिकायत दर्ज करें।",
        "ही तक्रार बंद आहे. नवीन फोटो जोडण्यासाठी नवीन तक्रार नोंदवा.",
    ),
    "err.photo_kind": ("kind must be BEFORE or AFTER.", "प्रकार BEFORE या AFTER होना चाहिए।", "प्रकार BEFORE किंवा AFTER असावा."),
    # --- feedback, notes, replies
    "err.feedback_open": (
        "You can rate the service once the complaint is closed.", "शिकायत बंद होने के बाद आप सेवा को रेटिंग दे सकते हैं।",
        "तक्रार बंद झाल्यानंतर तुम्ही सेवेला रेटिंग देऊ शकता.",
    ),
    "err.feedback_done": ("Feedback was already given for this complaint.", "इस शिकायत पर फ़ीडबैक पहले ही दिया जा चुका है।", "या तक्रारीवर अभिप्राय आधीच दिला आहे."),
    "err.feedback_rating": ("Rating must be a whole number from 1 to 5.", "रेटिंग 1 से 5 के बीच पूरी संख्या होनी चाहिए।", "रेटिंग १ ते ५ मधील पूर्ण संख्या असावी."),
    "err.note_empty": ("Write a note first.", "पहले नोट लिखें।", "आधी नोंद लिहा."),
    "err.reply_empty": ("Write a message for the citizen first.", "पहले नागरिक के लिए संदेश लिखें।", "आधी नागरिकासाठी संदेश लिहा."),
})
