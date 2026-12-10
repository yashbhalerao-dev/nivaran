"""Shared pages: about, questions, contact, open figures, and the error pages."""
S = {
    # --- about
    "page.about.title": ("About Nivaran", "निवारण के बारे में", "निवारणबद्दल"),
    "page.about.p1": (
        "Nivaran (निवारण, “redress”) helps a district office handle citizen complaints in Marathi, Hindi and English. "
        "A citizen describes a problem by typing or speaking. AI agents turn it into a clear complaint, check it against the district's own rules, "
        "send it to the right department and keep the citizen informed.",
        "निवारण (निवारण, “समाधान”) ज़िला कार्यालय को नागरिकों की शिकायतें मराठी, हिंदी और अंग्रेज़ी में संभालने में मदद करता है। "
        "नागरिक लिखकर या बोलकर समस्या बताता है। AI एजेंट उसे साफ़ शिकायत बनाते हैं, ज़िले के अपने नियमों से जाँचते हैं, "
        "सही विभाग को भेजते हैं और नागरिक को जानकारी देते रहते हैं।",
        "निवारण (निवारण, “निराकरण”) जिल्हा कार्यालयाला नागरिकांच्या तक्रारी मराठी, हिंदी आणि इंग्रजीत हाताळायला मदत करते. "
        "नागरिक लिहून किंवा बोलून समस्या सांगतो. AI एजंट तिची स्पष्ट तक्रार करतात, जिल्ह्याच्या स्वतःच्या नियमांशी तपासतात, "
        "योग्य विभागाकडे पाठवतात आणि नागरिकाला माहिती देत राहतात.",
    ),
    "page.about.p2": (
        "The AI does the routine paperwork. People keep every decision that matters.",
        "AI नियमित काग़ज़ी काम करता है। हर अहम फ़ैसला लोग ही करते हैं।",
        "AI नेहमीचे कागदी काम करते. प्रत्येक महत्त्वाचा निर्णय माणसेच घेतात.",
    ),
    "page.about.rules": ("Rules the system cannot break", "वे नियम जिन्हें प्रणाली तोड़ नहीं सकती", "प्रणाली मोडू शकत नाही असे नियम"),
    "page.about.th.rule": ("Rule", "नियम", "नियम"),
    "page.about.th.means": ("What it means for you", "आपके लिए इसका मतलब", "तुमच्यासाठी याचा अर्थ"),
    "page.about.r1.t": ("The category list is the law", "श्रेणी सूची ही क़ानून है", "वर्ग यादी हाच कायदा"),
    "page.about.r1.d": (
        "Which complaints are sensitive, which departments handle them and how fast come from the district's Category Master, not from the AI.",
        "कौन-सी शिकायतें संवेदनशील हैं, कौन-से विभाग उन्हें देखेंगे और कितनी जल्दी, यह ज़िले की श्रेणी सूची से तय होता है, AI से नहीं।",
        "कोणत्या तक्रारी संवेदनशील आहेत, कोणते विभाग त्या हाताळतील आणि किती लवकर, हे जिल्ह्याच्या वर्ग यादीवरून ठरते, AI वरून नाही.",
    ),
    "page.about.r2.t": ("Sensitive complaints go to a person", "संवेदनशील शिकायतें व्यक्ति के पास जाती हैं", "संवेदनशील तक्रारी माणसाकडे जातात"),
    "page.about.r2.d": (
        "Harassment, child safety, threats, live electrical hazards and confidential medical matters are never closed by the AI, and the complainant's identity is hidden from officers.",
        "उत्पीड़न, बाल सुरक्षा, धमकी, खुले बिजली के ख़तरे और गोपनीय चिकित्सा मामले AI कभी बंद नहीं करता, और शिकायतकर्ता की पहचान अधिकारियों से छिपी रहती है।",
        "छळवणूक, बालसुरक्षा, धमक्या, उघड्या विजेचा धोका आणि गोपनीय वैद्यकीय बाबी AI कधीही बंद करत नाही, आणि तक्रारदाराची ओळख अधिकाऱ्यांपासून लपवली जाते.",
    ),
    "page.about.r3.t": ("The AI cannot reject or close", "AI ख़ारिज या बंद नहीं कर सकता", "AI फेटाळू किंवा बंद करू शकत नाही"),
    "page.about.r3.d": (
        "There is no “rejected” status. A complaint closes only when you confirm the problem is fixed, or an officer closes it.",
        "“ख़ारिज” जैसी कोई स्थिति नहीं है। शिकायत तभी बंद होती है जब आप समस्या ठीक होने की पुष्टि करें, या कोई अधिकारी उसे बंद करे।",
        "“फेटाळली” अशी कोणतीही स्थिती नाही. तक्रार तेव्हाच बंद होते जेव्हा तुम्ही समस्या सुटल्याची पुष्टी करता किंवा एखादे अधिकारी ती बंद करतात.",
    ),
    "page.about.r4.t": ("You confirm before filing", "दर्ज करने से पहले आप पुष्टि करते हैं", "नोंदवण्यापूर्वी तुम्ही पुष्टी करता"),
    "page.about.r4.d": (
        "The AI shows its draft first. You can change the category, place and urgency.",
        "AI पहले अपना ड्राफ़्ट दिखाता है। आप श्रेणी, जगह और तात्कालिकता बदल सकते हैं।",
        "AI आधी आपला मसुदा दाखवते. तुम्ही वर्ग, ठिकाण आणि तातडी बदलू शकता.",
    ),
    "page.about.r5.t": ("Doubt means a person looks", "शक हो तो व्यक्ति देखता है", "शंका असेल तर माणूस पाहतो"),
    "page.about.r5.d": (
        "When the AI is not sure, the complaint waits in an officer's review queue instead of being guessed.",
        "AI को पक्का भरोसा न हो तो शिकायत अंदाज़े से नहीं भेजी जाती, अधिकारी की जाँच-कतार में रुकती है।",
        "AI ला खात्री नसेल तेव्हा तक्रार अंदाजाने पाठवली जात नाही, ती अधिकाऱ्याच्या तपासणी रांगेत थांबते.",
    ),
    "page.about.r6.t": ("Your details stay private", "आपकी जानकारी निजी रहती है", "तुमची माहिती खाजगी राहते"),
    "page.about.r6.d": (
        "Your name, mobile number and email are kept to trace misuse. Officers see them partly hidden, and need a recorded reason to see more. For sensitive complaints they are never shown.",
        "आपका नाम, मोबाइल नंबर और ईमेल दुरुपयोग का पता लगाने के लिए रखे जाते हैं। अधिकारियों को ये आंशिक रूप से छिपे दिखते हैं, और ज़्यादा देखने के लिए दर्ज किया गया कारण देना होता है। संवेदनशील शिकायतों में ये कभी नहीं दिखते।",
        "तुमचे नाव, मोबाइल क्रमांक आणि ईमेल गैरवापर शोधण्यासाठी ठेवले जातात. अधिकाऱ्यांना ते अंशतः लपवलेले दिसते आणि जास्त पाहण्यासाठी नोंदवलेले कारण द्यावे लागते. संवेदनशील तक्रारींमध्ये ते कधीही दिसत नाही.",
    ),
    "page.about.r7.t": ("Photos are checked, not judged", "फ़ोटो जाँची जाती हैं, उन पर फ़ैसला नहीं होता", "फोटो तपासले जातात, त्यावर निर्णय होत नाही"),
    "page.about.r7.d": (
        "The system looks for signs that a photo was reused, edited or taken somewhere else, and tells the officer. These are signals, not proof, and a photo never rejects a complaint.",
        "प्रणाली देखती है कि फ़ोटो दोबारा इस्तेमाल हुई, बदली गई या कहीं और ली गई लगती है, और अधिकारी को बताती है। ये संकेत हैं, सबूत नहीं, और फ़ोटो की वजह से शिकायत कभी ख़ारिज नहीं होती।",
        "फोटो पुन्हा वापरला गेला, बदलला गेला किंवा दुसरीकडे काढला गेला अशी चिन्हे प्रणाली शोधते आणि अधिकाऱ्याला सांगते. हे संकेत आहेत, पुरावा नाही, आणि फोटोमुळे तक्रार कधीही फेटाळली जात नाही.",
    ),
    "page.about.r8.t": ("Everything is on record", "सब कुछ दर्ज रहता है", "सर्व काही नोंदवले जाते"),
    "page.about.r8.d": (
        "Every AI action is logged with the model, its confidence and its reasoning. Officers can read the log of their own cases, and supervisors can read every AI run.",
        "AI की हर कार्रवाई मॉडल, उसके भरोसे और तर्क के साथ दर्ज होती है। अधिकारी अपने मामलों का लॉग पढ़ सकते हैं, और पर्यवेक्षक हर AI रन देख सकते हैं।",
        "AI ची प्रत्येक कृती मॉडेल, त्याची खात्री आणि तर्कासह नोंदवली जाते. अधिकारी आपल्या प्रकरणांचा लॉग वाचू शकतात आणि पर्यवेक्षक प्रत्येक AI रन पाहू शकतात.",
    ),
    "page.about.flow": ("What happens to a complaint", "शिकायत के साथ क्या होता है", "तक्रारीचे काय होते"),
    "page.about.s1": (
        "You sign in with a confirmed mobile number and describe the problem. The intake agent proposes a category, place and urgency.",
        "आप पक्के किए गए मोबाइल नंबर से साइन इन करके समस्या बताते हैं। इनटेक एजेंट श्रेणी, जगह और तात्कालिकता सुझाता है।",
        "तुम्ही निश्चित केलेल्या मोबाइल क्रमांकाने साइन इन करून समस्या सांगता. इनटेक एजंट वर्ग, ठिकाण आणि तातडी सुचवतो.",
    ),
    "page.about.s2": (
        "The system looks up similar past cases and the Category Master rules.",
        "प्रणाली मिलते-जुलते पुराने मामले और श्रेणी सूची के नियम देखती है।",
        "प्रणाली मिळत्याजुळत्या जुन्या प्रकरणांचा आणि वर्ग यादीतील नियमांचा शोध घेते.",
    ),
    "page.about.s3": (
        "The policy agent decides: a person reviews it, or the AI completes the routine step (record, route, work order, acknowledgement).",
        "नीति एजेंट तय करता है: कोई व्यक्ति उसे जाँचेगा, या AI नियमित चरण पूरा करेगा (दर्ज करना, भेजना, कार्य आदेश, पावती)।",
        "धोरण एजंट ठरवतो: माणूस तपासेल, किंवा AI नेहमीचा टप्पा पूर्ण करेल (नोंद, पाठवणे, कार्य आदेश, पोच).",
    ),
    "page.about.s4": (
        "If several people report the same problem, the reports are linked to one incident. Each person keeps their own reference number.",
        "कई लोग एक ही समस्या बताएँ तो रिपोर्टें एक घटना से जोड़ दी जाती हैं। हर व्यक्ति का अपना संदर्भ क्रमांक रहता है।",
        "अनेक जणांनी एकच समस्या सांगितली तर अहवाल एका घटनेशी जोडले जातात. प्रत्येकाचा स्वतःचा संदर्भ क्रमांक राहतो.",
    ),
    "page.about.s5": (
        "Before a deadline is missed the AI warns the department. After it, the case is escalated.",
        "समय-सीमा चूकने से पहले AI विभाग को चेतावनी देता है। उसके बाद मामला ऊपर भेजा जाता है।",
        "मुदत चुकण्यापूर्वी AI विभागाला इशारा देते. त्यानंतर प्रकरण वर पाठवले जाते.",
    ),
    "page.about.s6": (
        "You confirm the outcome or dispute it. A dispute reopens the case for an officer.",
        "आप नतीजे की पुष्टि करते हैं या उसे चुनौती देते हैं। चुनौती देने पर मामला अधिकारी के लिए फिर खुल जाता है।",
        "तुम्ही निकालाची पुष्टी करता किंवा त्यावर आक्षेप घेता. आक्षेप घेतल्यास प्रकरण अधिकाऱ्यासाठी पुन्हा उघडते.",
    ),
    "page.about.demo": (
        "The data in this installation is synthetic. No real department or citizen is contacted.",
        "इस इंस्टॉलेशन का डेटा काल्पनिक है। किसी असली विभाग या नागरिक से संपर्क नहीं किया जाता।",
        "या इन्स्टॉलेशनमधील डेटा काल्पनिक आहे. कोणत्याही खऱ्या विभागाशी किंवा नागरिकाशी संपर्क साधला जात नाही.",
    ),

    # --- questions and answers
    "page.faq.title": ("Questions and answers", "सवाल और जवाब", "प्रश्न आणि उत्तरे"),
    "page.faq.more": ("Something else?", "कुछ और पूछना है?", "आणखी काही विचारायचे आहे?"),
    "page.faq.write": ("Write to us", "हमें लिखें", "आम्हाला लिहा"),
    "page.faq.1.q": ("Do I need an account to report a problem?", "समस्या बताने के लिए क्या खाता चाहिए?", "समस्या सांगण्यासाठी खाते लागते का?"),
    "page.faq.1.a": (
        "Yes. You create a free account with your name, mobile number and email, and confirm your mobile number with a one-time code. "
        "This keeps complaints genuine and lets you follow all your complaints in one place.",
        "हाँ। आप अपने नाम, मोबाइल नंबर और ईमेल से मुफ़्त खाता बनाते हैं और एक बार के कोड से मोबाइल नंबर पक्का करते हैं। "
        "इससे शिकायतें असली रहती हैं और आप अपनी सारी शिकायतें एक जगह देख सकते हैं।",
        "हो. तुम्ही तुमचे नाव, मोबाइल क्रमांक आणि ईमेलने मोफत खाते तयार करता आणि एकदाच वापरायच्या कोडने मोबाइल क्रमांक निश्चित करता. "
        "त्यामुळे तक्रारी खऱ्या राहतात आणि तुम्ही तुमच्या सर्व तक्रारी एकाच ठिकाणी पाहू शकता.",
    ),
    "page.faq.2.q": ("Who can see my name, phone number and email?", "मेरा नाम, फ़ोन नंबर और ईमेल कौन देख सकता है?", "माझे नाव, फोन क्रमांक आणि ईमेल कोण पाहू शकते?"),
    "page.faq.2.a": (
        "Only you see them in full. Officers see them partly hidden. To see more, an officer must give a reason, and that is recorded. "
        "For sensitive complaints they are never shown. Public pages and AI run records never show them.",
        "पूरी तरह सिर्फ़ आप देखते हैं। अधिकारियों को ये आंशिक रूप से छिपे दिखते हैं। ज़्यादा देखने के लिए अधिकारी को कारण देना होता है, और वह दर्ज होता है। "
        "संवेदनशील शिकायतों में ये कभी नहीं दिखते। सार्वजनिक पेज और AI रन के रिकॉर्ड में ये कभी नहीं दिखते।",
        "पूर्णपणे फक्त तुम्हीच पाहता. अधिकाऱ्यांना ते अंशतः लपवलेले दिसते. जास्त पाहण्यासाठी अधिकाऱ्याला कारण द्यावे लागते आणि ते नोंदवले जाते. "
        "संवेदनशील तक्रारींमध्ये ते कधीही दिसत नाही. सार्वजनिक पाने आणि AI रनच्या नोंदींमध्ये ते कधीही दिसत नाही.",
    ),
    "page.faq.3.q": ("Why does the site ask for my location?", "साइट मेरी लोकेशन क्यों माँगती है?", "साइट माझे लोकेशन का मागते?"),
    "page.faq.3.a": (
        "So officers can check that the problem is where you say it is. It is optional, your browser asks you first, and only the officers handling your complaint can see it. "
        "If you say no, your complaint still goes through.",
        "ताकि अधिकारी जाँच सकें कि समस्या वहीं है जहाँ आपने बताई। यह वैकल्पिक है, पहले आपका ब्राउज़र आपसे पूछता है, और इसे सिर्फ़ आपकी शिकायत देखने वाले अधिकारी देख सकते हैं। "
        "मना करने पर भी आपकी शिकायत दर्ज होती है।",
        "म्हणजे अधिकारी समस्या तुम्ही सांगितलेल्या ठिकाणीच आहे का ते तपासू शकतील. हे ऐच्छिक आहे, आधी तुमचा ब्राउझर तुम्हाला विचारतो आणि फक्त तुमची तक्रार हाताळणारे अधिकारी ते पाहू शकतात. "
        "नको म्हणालात तरी तुमची तक्रार नोंदवली जाते.",
    ),
    "page.faq.4.q": ("Which languages can I use?", "मैं कौन-सी भाषाएँ इस्तेमाल कर सकता हूँ?", "मी कोणत्या भाषा वापरू शकतो?"),
    "page.faq.4.a": (
        "The whole site works in Marathi, Hindi and English: switch with the buttons at the top. You can write or speak your complaint in any of them, or a mix. "
        "The microphone works in browsers that support speech recognition, such as Chrome and Edge. Typing always works.",
        "पूरी साइट मराठी, हिंदी और अंग्रेज़ी में चलती है: ऊपर के बटनों से बदलें। आप इनमें से किसी भी भाषा में, या मिलाकर, शिकायत लिख या बोल सकते हैं। "
        "माइक उन ब्राउज़रों में चलता है जो बोली पहचान सकते हैं, जैसे Chrome और Edge। लिखना हमेशा चलता है।",
        "संपूर्ण साइट मराठी, हिंदी आणि इंग्रजीत चालते: वरच्या बटणांनी बदला. तुम्ही यापैकी कोणत्याही भाषेत किंवा मिसळून तक्रार लिहू किंवा बोलू शकता. "
        "माइक भाषण ओळखणाऱ्या ब्राउझरमध्ये चालतो, जसे Chrome आणि Edge. लिहिणे नेहमी चालते.",
    ),
    "page.faq.5.q": ("Will the AI decide my complaint?", "क्या AI मेरी शिकायत पर फ़ैसला करेगा?", "AI माझ्या तक्रारीवर निर्णय घेईल का?"),
    "page.faq.5.a": (
        "No. The AI prepares a draft for you to check, routes the complaint and does the routine paperwork. It cannot reject a complaint and it cannot close one.",
        "नहीं। AI आपके जाँचने के लिए ड्राफ़्ट बनाता है, शिकायत भेजता है और नियमित काग़ज़ी काम करता है। वह शिकायत ख़ारिज नहीं कर सकता और बंद भी नहीं कर सकता।",
        "नाही. AI तुम्हाला तपासण्यासाठी मसुदा तयार करते, तक्रार पाठवते आणि नेहमीचे कागदी काम करते. ते तक्रार फेटाळू शकत नाही आणि बंदही करू शकत नाही.",
    ),
    "page.faq.6.q": ("What happens to sensitive complaints?", "संवेदनशील शिकायतों का क्या होता है?", "संवेदनशील तक्रारींचे काय होते?"),
    "page.faq.6.a": (
        "Complaints about harassment, child safety, threats, live electrical hazards or confidential medical matters always go to a human officer, and your identity is hidden from the officers who see the case.",
        "उत्पीड़न, बाल सुरक्षा, धमकी, खुले बिजली के ख़तरे या गोपनीय चिकित्सा मामलों की शिकायतें हमेशा किसी अधिकारी के पास जाती हैं, और मामला देखने वाले अधिकारियों से आपकी पहचान छिपी रहती है।",
        "छळवणूक, बालसुरक्षा, धमक्या, उघड्या विजेचा धोका किंवा गोपनीय वैद्यकीय बाबींच्या तक्रारी नेहमी अधिकाऱ्याकडे जातात आणि प्रकरण पाहणाऱ्या अधिकाऱ्यांपासून तुमची ओळख लपवली जाते.",
    ),
    "page.faq.7.q": ("What does “marked resolved” mean?", "“हल दर्शाई गई” का क्या मतलब है?", "“निराकरण झाल्याचे दर्शवले” म्हणजे काय?"),
    "page.faq.7.a": (
        "The department says the problem is dealt with. The complaint stays open until you confirm that it is really fixed.",
        "विभाग कहता है कि समस्या निपट गई है। जब तक आप पुष्टि न करें कि वह सच में ठीक हुई है, शिकायत खुली रहती है।",
        "विभाग म्हणतो की समस्या हाताळली आहे. ती खरोखर सुटली असल्याची तुम्ही पुष्टी करेपर्यंत तक्रार खुली राहते.",
    ),
    "page.faq.8.q": ("The problem is still there. What can I do?", "समस्या अब भी है। मैं क्या करूँ?", "समस्या अजूनही आहे. मी काय करू?"),
    "page.faq.8.a": (
        "Open the complaint from My complaints and choose “No, it is not fixed”. It reopens and goes to an officer with a new deadline.",
        "“मेरी शिकायतें” से शिकायत खोलें और “नहीं, ठीक नहीं हुई” चुनें। वह फिर खुलती है और नई समय-सीमा के साथ अधिकारी के पास जाती है।",
        "“माझ्या तक्रारी” मधून तक्रार उघडा आणि “नाही, सुटली नाही” निवडा. ती पुन्हा उघडते आणि नवीन मुदतीसह अधिकाऱ्याकडे जाते.",
    ),
    "page.faq.9.q": ("What if the deadline passes?", "समय-सीमा निकल जाए तो?", "मुदत उलटली तर?"),
    "page.faq.9.a": (
        "The case is escalated to the District Grievance Coordination Cell and stays open. The AI also warns the department before a deadline is likely to be missed.",
        "मामला ज़िला शिकायत समन्वय प्रकोष्ठ को भेजा जाता है और खुला रहता है। AI समय-सीमा चूकने की आशंका होने पर पहले ही विभाग को चेतावनी भी देता है।",
        "प्रकरण जिल्हा तक्रार समन्वय कक्षाकडे पाठवले जाते आणि खुले राहते. मुदत चुकण्याची शक्यता असल्यास AI आधीच विभागाला इशाराही देते.",
    ),
    "page.faq.10.q": ("Is this connected to a real government office?", "क्या यह किसी असली सरकारी कार्यालय से जुड़ा है?", "हे खऱ्या सरकारी कार्यालयाशी जोडलेले आहे का?"),
    "page.faq.10.a": (
        "No. This is a demonstration with synthetic data. Work orders go to a mock webhook, and no real department or citizen is contacted. "
        "Unless SMS is switched on for this installation, the confirmation code is shown on the screen and no real message is sent.",
        "नहीं। यह काल्पनिक डेटा के साथ एक प्रदर्शन है। कार्य आदेश नकली वेबहुक पर जाते हैं, और किसी असली विभाग या नागरिक से संपर्क नहीं किया जाता। "
        "इस इंस्टॉलेशन में SMS चालू न हो तो पुष्टि कोड स्क्रीन पर दिखता है और कोई असली संदेश नहीं भेजा जाता।",
        "नाही. हे काल्पनिक डेटासह केलेले प्रात्यक्षिक आहे. कार्य आदेश नकली वेबहुककडे जातात आणि कोणत्याही खऱ्या विभागाशी किंवा नागरिकाशी संपर्क साधला जात नाही. "
        "या इन्स्टॉलेशनमध्ये SMS चालू नसेल तर पुष्टी कोड स्क्रीनवर दिसतो आणि कोणताही खरा संदेश पाठवला जात नाही.",
    ),

    # --- contact
    "page.contact.title": ("Contact", "संपर्क", "संपर्क"),
    "page.contact.sent.t": ("Message received.", "संदेश मिल गया।", "संदेश मिळाला."),
    "page.contact.sent.d": (
        "Thank you. We read every message, but this is a demo build, so replies may take a while.",
        "धन्यवाद। हम हर संदेश पढ़ते हैं, पर यह डेमो संस्करण है, इसलिए जवाब में समय लग सकता है।",
        "धन्यवाद. आम्ही प्रत्येक संदेश वाचतो, पण ही डेमो आवृत्ती आहे, त्यामुळे उत्तराला वेळ लागू शकतो.",
    ),
    "page.contact.intro": (
        "Questions about the system, or feedback on the demo? Use this form. To report a civic problem, use the complaint page instead.",
        "प्रणाली के बारे में सवाल, या डेमो पर राय? इस फ़ॉर्म का उपयोग करें। नागरिक समस्या बताने के लिए शिकायत पेज का उपयोग करें।",
        "प्रणालीबद्दल प्रश्न किंवा डेमोवर अभिप्राय? हा फॉर्म वापरा. नागरी समस्या सांगण्यासाठी तक्रार पान वापरा.",
    ),
    "page.contact.name": ("Your name", "आपका नाम", "तुमचे नाव"),
    "page.contact.email": ("Email", "ईमेल", "ईमेल"),
    "page.contact.subject": ("Subject (optional)", "विषय (वैकल्पिक)", "विषय (ऐच्छिक)"),
    "page.contact.message": ("Message", "संदेश", "संदेश"),
    "page.contact.hp": ("Leave this empty", "इसे खाली छोड़ें", "हे रिकामे ठेवा"),
    "page.contact.send": ("Send message", "संदेश भेजें", "संदेश पाठवा"),
    "page.contact.side.t": ("Before you write", "लिखने से पहले", "लिहिण्यापूर्वी"),
    "page.contact.side.d": (
        "Messages sent here are read by the administrators of this installation. For a civic problem, use the complaint page so it reaches the right department with a reference number and a deadline.",
        "यहाँ भेजे गए संदेश इस इंस्टॉलेशन के प्रशासक पढ़ते हैं। नागरिक समस्या के लिए शिकायत पेज का उपयोग करें ताकि वह संदर्भ क्रमांक और समय-सीमा के साथ सही विभाग तक पहुँचे।",
        "येथे पाठवलेले संदेश या इन्स्टॉलेशनचे प्रशासक वाचतात. नागरी समस्येसाठी तक्रार पान वापरा, म्हणजे ती संदर्भ क्रमांक आणि मुदतीसह योग्य विभागाकडे पोहोचेल.",
    ),

    # --- open figures
    "open.title": ("Open figures", "खुले आँकड़े", "खुली आकडेवारी"),
    "open.intro": (
        "These numbers are public and come straight from the complaint records. They contain no names, contact details or complaint text. "
        "Anything covering fewer than five complaints is left out so nobody can be picked out of the totals.",
        "ये आँकड़े सार्वजनिक हैं और सीधे शिकायत रिकॉर्ड से आते हैं। इनमें कोई नाम, संपर्क जानकारी या शिकायत का पाठ नहीं है। "
        "पाँच से कम शिकायतों वाली हर चीज़ छोड़ दी जाती है ताकि कुल आँकड़ों से किसी की पहचान न हो सके।",
        "ही आकडेवारी सार्वजनिक आहे आणि थेट तक्रार नोंदींमधून येते. यात कोणतेही नाव, संपर्क माहिती किंवा तक्रारीचा मजकूर नाही. "
        "पाचपेक्षा कमी तक्रारींचा कोणताही भाग वगळला जातो, जेणेकरून एकूण आकड्यांवरून कोणाची ओळख पटू नये.",
    ),
    "open.stat.filed": ("complaints filed", "दर्ज शिकायतें", "नोंदवलेल्या तक्रारी"),
    "open.stat.closed": ("closed", "बंद", "बंद"),
    "open.stat.open": ("still open", "अब भी खुली", "अजून खुल्या"),
    "open.stat.on_time": ("closed on time", "समय पर बंद", "वेळेत बंद"),
    "open.stat.median": ("typical time to close", "बंद होने का सामान्य समय", "बंद होण्याचा सामान्य वेळ"),
    "open.stat.rating": ("citizen rating", "नागरिक रेटिंग", "नागरिक रेटिंग"),
    "open.later": ("shown once there are 5 or more", "5 या ज़्यादा होने पर दिखेगा", "5 किंवा अधिक झाल्यावर दिसेल"),
    "open.days": ("{n} days", "{n} दिन", "{n} दिवस"),
    "open.dept.title": ("By department", "विभाग अनुसार", "विभागानुसार"),
    "open.legend.filed": ("Filed", "दर्ज", "नोंदवलेल्या"),
    "open.legend.closed": ("Closed", "बंद", "बंद"),
    "open.dept.aria": ("{filed} filed, {closed} closed", "{filed} दर्ज, {closed} बंद", "{filed} नोंदवलेल्या, {closed} बंद"),
    "open.dept.none": ("No department has five or more complaints yet.", "अभी किसी विभाग के पास पाँच या ज़्यादा शिकायतें नहीं हैं।", "अजून कोणत्याही विभागाकडे पाच किंवा अधिक तक्रारी नाहीत."),
    "open.other": (
        "{n} more complaints are with departments that have fewer than five, so they are not listed.",
        "{n} और शिकायतें उन विभागों के पास हैं जिनके पास पाँच से कम हैं, इसलिए वे सूचीबद्ध नहीं हैं।",
        "आणखी {n} तक्रारी पाचपेक्षा कमी असलेल्या विभागांकडे आहेत, म्हणून त्या यादीत नाहीत.",
    ),
    "open.cat.title": ("Most reported problems", "सबसे ज़्यादा बताई गई समस्याएँ", "सर्वाधिक सांगितलेल्या समस्या"),
    "open.cat.none": ("No category has five or more complaints yet.", "अभी किसी श्रेणी में पाँच या ज़्यादा शिकायतें नहीं हैं।", "अजून कोणत्याही वर्गात पाच किंवा अधिक तक्रारी नाहीत."),
    "open.how": ("How to read this", "इसे कैसे पढ़ें", "हे कसे वाचावे"),
    "open.note1": (
        "Departments and categories with fewer than five complaints are not listed.",
        "पाँच से कम शिकायतों वाले विभाग और श्रेणियाँ सूची में नहीं हैं।",
        "पाचपेक्षा कमी तक्रारी असलेले विभाग आणि वर्ग यादीत नाहीत.",
    ),
    "open.note2": (
        "Confidential categories are counted in the totals only.",
        "गोपनीय श्रेणियाँ सिर्फ़ कुल संख्या में गिनी जाती हैं।",
        "गोपनीय वर्ग फक्त एकूण संख्येत मोजले जातात.",
    ),
    "open.updated": ("Updated {time}.", "अपडेट: {time}।", "अद्यतन: {time}."),

    # --- error pages
    "page.forbidden.title": ("This area is for officers", "यह क्षेत्र अधिकारियों के लिए है", "हे क्षेत्र अधिकाऱ्यांसाठी आहे"),
    "page.forbidden.text": (
        "Your account is a citizen account, so it cannot open the officer dashboard. Your own complaints are under My complaints.",
        "आपका खाता नागरिक खाता है, इसलिए वह अधिकारी डैशबोर्ड नहीं खोल सकता। आपकी अपनी शिकायतें “मेरी शिकायतें” में हैं।",
        "तुमचे खाते नागरिक खाते आहे, म्हणून ते अधिकारी डॅशबोर्ड उघडू शकत नाही. तुमच्या स्वतःच्या तक्रारी “माझ्या तक्रारी” मध्ये आहेत.",
    ),
    "page.forbidden.wide.title": ("This page is for supervisors", "यह पेज पर्यवेक्षकों के लिए है", "हे पान पर्यवेक्षकांसाठी आहे"),
    "page.forbidden.wide.text": (
        "Your officer account can see the complaints of its own department. This page covers every department.",
        "आपका अधिकारी खाता अपने विभाग की शिकायतें देख सकता है। यह पेज सभी विभागों को कवर करता है।",
        "तुमचे अधिकारी खाते आपल्या विभागाच्या तक्रारी पाहू शकते. हे पान सर्व विभागांना लागू आहे.",
    ),
    "page.forbidden.back": ("Back to the dashboard", "डैशबोर्ड पर वापस", "डॅशबोर्डवर परत"),
    "page.404.title": ("We could not find that page", "वह पेज नहीं मिला", "ते पान सापडले नाही"),
    "page.404.text": (
        "The link may be mistyped. You can report a problem or open your complaints from here.",
        "हो सकता है लिंक में गलती हो। यहाँ से आप समस्या बता सकते हैं या अपनी शिकायतें खोल सकते हैं।",
        "लिंक चुकीची टाइप झाली असेल. येथून तुम्ही समस्या सांगू शकता किंवा तुमच्या तक्रारी उघडू शकता.",
    ),
    "page.offline.title": ("You are offline", "आप ऑफ़लाइन हैं", "तुम्ही ऑफलाइन आहात"),
    "page.offline.text": (
        "Filing and tracking a complaint needs a connection, so nothing has been sent from this screen. Your complaints and their reference numbers are safe on the server.",
        "शिकायत दर्ज करने और ट्रैक करने के लिए कनेक्शन चाहिए, इसलिए इस स्क्रीन से कुछ नहीं भेजा गया। आपकी शिकायतें और उनके संदर्भ क्रमांक सर्वर पर सुरक्षित हैं।",
        "तक्रार नोंदवण्यासाठी आणि तिचा मागोवा घेण्यासाठी कनेक्शन लागते, म्हणून या स्क्रीनवरून काहीही पाठवले गेले नाही. तुमच्या तक्रारी आणि त्यांचे संदर्भ क्रमांक सर्व्हरवर सुरक्षित आहेत.",
    ),
    "page.offline.retry": ("Reconnect, then try again.", "कनेक्ट होकर फिर कोशिश करें।", "कनेक्ट होऊन पुन्हा प्रयत्न करा."),
}
