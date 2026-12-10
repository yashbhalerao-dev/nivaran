"""Sign in, officer sign-in, create account, confirm mobile number."""
S = {
    # --- citizen sign-in
    "auth.login.title": ("Sign in", "साइन इन", "साइन इन"),
    "auth.login.intro": (
        "Sign in to report a problem and follow your complaints.",
        "समस्या बताने और अपनी शिकायतों को देखने के लिए साइन इन करें।",
        "समस्या सांगण्यासाठी आणि तुमच्या तक्रारींचा मागोवा घेण्यासाठी साइन इन करा.",
    ),
    "auth.login.id": ("Email or mobile number", "ईमेल या मोबाइल नंबर", "ईमेल किंवा मोबाइल क्रमांक"),
    "auth.password": ("Password", "पासवर्ड", "पासवर्ड"),
    "auth.login.submit": ("Sign in", "साइन इन करें", "साइन इन करा"),
    "auth.login.new": ("New here?", "नए हैं?", "नवीन आहात?"),
    "auth.login.create": ("Create an account", "खाता बनाएँ", "खाते तयार करा"),
    "auth.login.staff": (
        "Department staff? Use the officer sign-in.", "विभागीय कर्मचारी हैं? अधिकारी साइन-इन का उपयोग करें।",
        "विभागीय कर्मचारी आहात? अधिकारी साइन-इन वापरा.",
    ),
    "auth.why.title": ("Why an account?", "खाता क्यों?", "खाते कशासाठी?"),
    "auth.why.1": (
        "Every complaint and photo is tied to a confirmed mobile number, so false reports can be traced.",
        "हर शिकायत और फ़ोटो एक पक्के किए गए मोबाइल नंबर से जुड़ी होती है, इसलिए झूठी रिपोर्ट का पता लगाया जा सकता है।",
        "प्रत्येक तक्रार आणि फोटो निश्चित केलेल्या मोबाइल क्रमांकाशी जोडलेला असतो, त्यामुळे खोट्या तक्रारींचा मागोवा घेता येतो.",
    ),
    "auth.why.2": (
        "All your complaints are in one list with their status and deadline.",
        "आपकी सारी शिकायतें स्थिति और समय-सीमा के साथ एक ही सूची में रहती हैं।",
        "तुमच्या सर्व तक्रारी स्थिती आणि मुदतीसह एकाच यादीत राहतात.",
    ),
    "auth.why.3": (
        "Your name, number and email stay private. Officers see them hidden.",
        "आपका नाम, नंबर और ईमेल निजी रहते हैं। अधिकारियों को ये छिपे हुए दिखते हैं।",
        "तुमचे नाव, क्रमांक आणि ईमेल खाजगी राहतात. अधिकाऱ्यांना ते लपवलेले दिसतात.",
    ),
    # --- officer sign-in
    "auth.staff.title": ("Officer sign-in", "अधिकारी साइन-इन", "अधिकारी साइन-इन"),
    "auth.staff.intro": (
        "For department officers and district supervisors. These accounts are created by an administrator; there is no sign-up here.",
        "विभागीय अधिकारियों और ज़िला पर्यवेक्षकों के लिए। ये खाते प्रशासक बनाते हैं; यहाँ साइन-अप नहीं है।",
        "विभागीय अधिकारी आणि जिल्हा पर्यवेक्षकांसाठी. ही खाती प्रशासक तयार करतात; येथे साइन-अप नाही.",
    ),
    "auth.staff.email": ("Official email", "आधिकारिक ईमेल", "अधिकृत ईमेल"),
    "auth.staff.submit": ("Sign in to the dashboard", "डैशबोर्ड में साइन इन करें", "डॅशबोर्डमध्ये साइन इन करा"),
    "auth.staff.citizen": (
        "Reporting a problem as a citizen? Use the citizen sign-in.", "नागरिक के रूप में समस्या बतानी है? नागरिक साइन-इन का उपयोग करें।",
        "नागरिक म्हणून समस्या सांगायची आहे? नागरिक साइन-इन वापरा.",
    ),
    # --- create account
    "auth.signup.title": ("Create a citizen account", "नागरिक खाता बनाएँ", "नागरिक खाते तयार करा"),
    "auth.signup.name": ("Your name", "आपका नाम", "तुमचे नाव"),
    "auth.signup.phone": ("Mobile number", "मोबाइल नंबर", "मोबाइल क्रमांक"),
    "auth.signup.phone_hint": (
        "10 digits. We send a code to confirm it.", "10 अंक। इसे पक्का करने के लिए हम एक कोड भेजते हैं।",
        "१० अंक. तो निश्चित करण्यासाठी आम्ही कोड पाठवतो.",
    ),
    "auth.signup.email": ("Email", "ईमेल", "ईमेल"),
    "auth.signup.password_hint": (
        "At least 8 characters. Not a common word.", "कम से कम 8 अक्षर। कोई आम शब्द नहीं।", "किमान ८ अक्षरे. सामान्य शब्द नको.",
    ),
    "auth.signup.password2": ("Repeat password", "पासवर्ड दोबारा लिखें", "पासवर्ड पुन्हा लिहा"),
    "auth.signup.language": ("Preferred language", "पसंदीदा भाषा", "पसंतीची भाषा"),
    "auth.signup.consent": (
        "I agree that Nivaran keeps my name, mobile number and email privately, to confirm who sends complaints and photos and to update me. Officers see them only hidden.",
        "मैं सहमत हूँ कि निवारण मेरा नाम, मोबाइल नंबर और ईमेल निजी रूप से रखे, ताकि पता रहे कि शिकायतें और फ़ोटो कौन भेजता है और मुझे जानकारी दी जा सके। अधिकारियों को ये सिर्फ़ छिपे हुए दिखेंगे।",
        "निवारणने माझे नाव, मोबाइल क्रमांक आणि ईमेल खाजगी ठेवावेत, जेणेकरून तक्रारी आणि फोटो कोण पाठवतो हे कळेल आणि मला माहिती देता येईल, याला मी संमती देतो/देते. अधिकाऱ्यांना ते फक्त लपवलेले दिसतील.",
    ),
    "auth.signup.submit": ("Create account and send code", "खाता बनाएँ और कोड भेजें", "खाते तयार करा आणि कोड पाठवा"),
    "auth.signup.have": ("Already registered?", "पहले से पंजीकृत हैं?", "आधीच नोंदणी केली आहे?"),
    "auth.signup.keep.title": ("What we keep, and who sees it", "हम क्या रखते हैं और कौन देखता है", "आम्ही काय ठेवतो आणि कोण पाहतो"),
    "auth.signup.keep.1": (
        "Name, mobile number and email are kept privately by Nivaran.",
        "नाम, मोबाइल नंबर और ईमेल निवारण के पास निजी रूप से रहते हैं।",
        "नाव, मोबाइल क्रमांक आणि ईमेल निवारणकडे खाजगी राहतात.",
    ),
    "auth.signup.keep.2": (
        "Officers see them hidden (for example +91 98******12). They are never shown on public pages.",
        "अधिकारियों को ये छिपे हुए दिखते हैं (जैसे +91 98******12)। सार्वजनिक पेजों पर ये कभी नहीं दिखाए जाते।",
        "अधिकाऱ्यांना ते लपवलेले दिसतात (उदा. +91 98******12). सार्वजनिक पानांवर ते कधीही दाखवले जात नाहीत.",
    ),
    "auth.signup.keep.3": (
        "You can download your data or delete your account at any time.",
        "आप कभी भी अपना डेटा डाउनलोड कर सकते हैं या खाता हटा सकते हैं।",
        "तुम्ही केव्हाही तुमचा डेटा डाउनलोड करू शकता किंवा खाते हटवू शकता.",
    ),
    # --- confirm mobile number
    "auth.verify.title": ("Confirm your mobile number", "अपना मोबाइल नंबर पक्का करें", "तुमचा मोबाइल क्रमांक निश्चित करा"),
    "auth.verify.intro": (
        "A confirmed number lets us trace complaints and photos back to a real person. Without it you cannot report a problem.",
        "पक्का किया गया नंबर शिकायतों और फ़ोटो को एक असली व्यक्ति तक पहुँचाने में मदद करता है। इसके बिना आप समस्या नहीं बता सकते।",
        "निश्चित केलेला क्रमांक तक्रारी आणि फोटो खऱ्या व्यक्तीपर्यंत पोहोचवण्यास मदत करतो. त्याशिवाय तुम्ही समस्या सांगू शकत नाही.",
    ),
    "auth.verify.sms.title": ("Mobile number (required)", "मोबाइल नंबर (ज़रूरी)", "मोबाइल क्रमांक (आवश्यक)"),
    "auth.verify.email.title": ("Email (optional)", "ईमेल (वैकल्पिक)", "ईमेल (ऐच्छिक)"),
    "auth.verify.code_sent": ("Code for {to}", "{to} के लिए कोड", "{to} साठी कोड"),
    "auth.verify.code_label": ("6-digit code", "6 अंकों का कोड", "६ अंकी कोड"),
    "auth.verify.confirm": ("Confirm", "पक्का करें", "निश्चित करा"),
    "auth.verify.resend": ("Send a new code", "नया कोड भेजें", "नवीन कोड पाठवा"),
    "auth.verify.done": ("Confirmed", "पक्का हो गया", "निश्चित झाले"),
    "auth.verify.demo": (
        "Demo mode: no real message was sent. Use this code:",
        "डेमो मोड: कोई असली संदेश नहीं भेजा गया। यह कोड उपयोग करें:",
        "डेमो मोड: कोणताही खरा संदेश पाठवलेला नाही. हा कोड वापरा:",
    ),
    "auth.verify.sent_live": ("We sent a code.", "हमने कोड भेज दिया है।", "आम्ही कोड पाठवला आहे."),
    "auth.verify.sent_demo": ("A new demo code is shown above.", "नया डेमो कोड ऊपर दिखाया गया है।", "नवीन डेमो कोड वर दाखवला आहे."),
    "auth.verify.sms_done": ("Your mobile number is confirmed.", "आपका मोबाइल नंबर पक्का हो गया।", "तुमचा मोबाइल क्रमांक निश्चित झाला."),
    "auth.verify.email_done": ("Your email is confirmed.", "आपका ईमेल पक्का हो गया।", "तुमचा ईमेल निश्चित झाला."),
    "auth.verify.next": ("Report a problem", "समस्या बताएँ", "समस्या सांगा"),
    "auth.verify.later": ("Go to my complaints", "मेरी शिकायतें देखें", "माझ्या तक्रारी पाहा"),
}
