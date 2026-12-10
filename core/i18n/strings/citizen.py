"""Citizen side: home page, complaint assistant, My complaints, complaint page, photos and location."""
S = {
    # --- home page
    "home.headline": (
        "Something broken in your village? Tell us.",
        "आपके गाँव में कुछ खराब है? हमें बताइए।",
        "तुमच्या गावात काही बिघडले आहे का? आम्हाला सांगा.",
    ),
    "home.sub": (
        "Type or speak in Marathi, Hindi or English. We turn it into a complaint, send it to the right department and keep you updated.",
        "मराठी, हिंदी या अंग्रेज़ी में लिखें या बोलें। हम उसे शिकायत बनाकर सही विभाग तक पहुँचाएँगे और आपको जानकारी देते रहेंगे।",
        "मराठी, हिंदी किंवा इंग्रजीत लिहा किंवा बोला. आम्ही त्याची तक्रार करून योग्य विभागाकडे पाठवतो आणि तुम्हाला माहिती देत राहतो.",
    ),
    "home.note": (
        "Demo data is synthetic. Sensitive complaints are always reviewed by a person.",
        "डेमो डेटा काल्पनिक है। संवेदनशील शिकायतें हमेशा कोई व्यक्ति देखता है।",
        "डेमो डेटा काल्पनिक आहे. संवेदनशील तक्रारी नेहमी माणूस तपासतो.",
    ),
    "home.out.title": ("Sign in to report a problem", "समस्या बताने के लिए साइन इन करें", "समस्या सांगण्यासाठी साइन इन करा"),
    "home.out.text": (
        "Make a free account with your mobile number. Then you can report a problem, follow it and get updates.",
        "अपने मोबाइल नंबर से मुफ़्त खाता बनाइए। फिर आप समस्या बता सकते हैं, उसे ट्रैक कर सकते हैं और जानकारी पा सकते हैं।",
        "तुमच्या मोबाइल क्रमांकाने मोफत खाते तयार करा. मग तुम्ही समस्या सांगू शकता, तिचा मागोवा घेऊ शकता आणि माहिती मिळवू शकता.",
    ),
    "demo.eyebrow": ("A guided tour", "एक आसान परिचय", "एक मार्गदर्शित ओळख"),
    "demo.title": ("Explore the Live Demo", "लाइव डेमो देखें", "थेट डेमो पाहा"),
    "demo.subtitle": (
        "Step into a synthetic Nivaran account and explore real dashboards with sample grievances.",
        "काल्पनिक निवारण खाते खोलकर नमूना शिकायतों वाले डैशबोर्ड देखें।",
        "काल्पनिक निवारण खाते वापरून नमुना तक्रारींसह डॅशबोर्ड पाहा.",
    ),
    "demo.citizen.description": (
        "See a resident's complaint history and updates.",
        "निवासी की शिकायतों और उनके अपडेट देखें।",
        "नागरिकाच्या तक्रारी आणि त्यांचे अपडेट पाहा.",
    ),
    "demo.water.title": ("Water Supply Officer", "जल आपूर्ति अधिकारी", "पाणीपुरवठा अधिकारी"),
    "demo.works.title": ("Public Works Officer", "लोक निर्माण अधिकारी", "सार्वजनिक बांधकाम अधिकारी"),
    "demo.officer.description": (
        "Review and manage department-assigned grievances.",
        "विभाग को मिली शिकायतें देखें और संभालें।",
        "विभागाला मिळालेल्या तक्रारी पाहा आणि हाताळा.",
    ),
    "demo.supervisor.description": (
        "Explore the district-wide overview across departments.",
        "सभी विभागों का ज़िला-स्तरीय अवलोकन देखें।",
        "सर्व विभागांचा जिल्हास्तरीय आढावा पाहा.",
    ),
    "demo.login_as": ("Login as", "इस रूप में लॉग इन करें", "या भूमिकेत लॉग इन करा"),
    "demo.readonly.title": ("Demo citizen account (read only)", "डेमो नागरिक खाता (केवल देखने के लिए)", "डेमो नागरिक खाते (फक्त पाहण्यासाठी)"),
    "demo.readonly.text": (
        "This public demo account can explore sample complaints but cannot file or change real complaints.",
        "यह सार्वजनिक डेमो खाता नमूना शिकायतें देख सकता है, लेकिन वास्तविक शिकायतें दर्ज या बदल नहीं सकता।",
        "हे सार्वजनिक डेमो खाते नमुना तक्रारी पाहू शकते, पण वास्तविक तक्रारी नोंदवू किंवा बदलू शकत नाही.",
    ),
    "home.verify.title": ("Confirm your mobile number", "अपना मोबाइल नंबर पक्का करें", "तुमचा मोबाइल क्रमांक निश्चित करा"),
    "home.verify.text": (
        "Please confirm your mobile number before you report a problem. It takes about a minute.",
        "समस्या बताने से पहले कृपया अपना मोबाइल नंबर पक्का करें। इसमें लगभग एक मिनट लगता है।",
        "समस्या सांगण्यापूर्वी कृपया तुमचा मोबाइल क्रमांक निश्चित करा. त्याला साधारण एक मिनिट लागतो.",
    ),
    "home.verify.cta": ("Confirm mobile number", "मोबाइल नंबर पक्का करें", "मोबाइल क्रमांक निश्चित करा"),
    "home.step.1.t": ("You describe it", "आप बताते हैं", "तुम्ही सांगता"),
    "home.step.1.d": ("Any language, text or voice.", "किसी भी भाषा में, लिखकर या बोलकर।", "कोणत्याही भाषेत, लिहून किंवा बोलून."),
    "home.step.2.t": ("You confirm the draft", "आप ड्राफ़्ट पक्का करते हैं", "तुम्ही मसुदा निश्चित करता"),
    "home.step.2.d": (
        "Check the category and place, fix anything.", "श्रेणी और जगह जाँचें, गलती सुधारें।", "वर्ग आणि ठिकाण तपासा, चुकले तर बदला.",
    ),
    "home.step.3.t": ("It reaches the right desk", "सही विभाग तक पहुँचती है", "योग्य विभागाकडे जाते"),
    "home.step.3.d": ("With a deadline.", "समय-सीमा के साथ।", "मुदतीसह."),
    "home.step.4.t": ("You confirm the outcome", "आप नतीजा पक्का करते हैं", "तुम्ही निकाल निश्चित करता"),
    "home.step.4.d": (
        "If it is not fixed, tell us and it reopens.",
        "हल न हुआ हो तो बताइए, शिकायत फिर खुलेगी।",
        "प्रश्न सुटला नसेल तर सांगा, तक्रार पुन्हा उघडते.",
    ),
    "home.trust.title": ("What the AI can and cannot do", "AI क्या कर सकता है और क्या नहीं", "AI काय करू शकते आणि काय नाही"),
    "home.trust.1": (
        "The AI helps write your complaint and sends it to the right department. It cannot reject a complaint and it cannot close one. "
        "Only you or an officer can close it.",
        "AI आपकी शिकायत लिखने में मदद करता है और उसे सही विभाग को भेजता है। वह शिकायत को ख़ारिज नहीं कर सकता और बंद भी नहीं कर सकता। "
        "इसे सिर्फ़ आप या कोई अधिकारी बंद कर सकते हैं।",
        "AI तुमची तक्रार लिहिण्यास मदत करते आणि ती योग्य विभागाकडे पाठवते. ते तक्रार फेटाळू शकत नाही आणि बंदही करू शकत नाही. "
        "ती फक्त तुम्ही किंवा एखादे अधिकारी बंद करू शकता.",
    ),
    "home.trust.2": (
        "Harassment, child safety, threats, live electrical hazards and confidential medical matters are always handled by a person, "
        "and your identity stays hidden.",
        "उत्पीड़न, बच्चों की सुरक्षा, धमकी, खुले बिजली के ख़तरे और गोपनीय चिकित्सा मामले हमेशा कोई व्यक्ति देखता है, "
        "और आपकी पहचान छिपी रहती है।",
        "छळवणूक, बालसुरक्षा, धमक्या, उघड्या विजेचा धोका आणि गोपनीय वैद्यकीय बाबी नेहमी माणूस हाताळतो, "
        "आणि तुमची ओळख लपवलेली राहते.",
    ),

    # --- complaint assistant (chat)
    "chat.title": ("Complaint assistant", "शिकायत सहायक", "तक्रार सहाय्यक"),
    "chat.greeting": (
        "Namaste! I am Nivaran, your grievance assistant. Tell me your problem in Marathi, Hindi or English, by typing or with the mic. "
        "I will prepare a draft for you to check and confirm.",
        "नमस्ते! मैं निवारण हूँ, आपका शिकायत सहायक। अपनी समस्या मराठी, हिंदी या अंग्रेज़ी में लिखें या माइक से बोलें। "
        "मैं एक ड्राफ़्ट तैयार करूँगा, आप उसे जाँचकर पुष्टि करें।",
        "नमस्कार! मी निवारण, तुमचा तक्रार सहाय्यक. तुमची समस्या मराठी, हिंदी किंवा इंग्रजीत लिहा किंवा माइकवर सांगा. "
        "मी मसुदा तयार करतो, तो तपासून तुम्ही निश्चित करा.",
    ),
    "chat.placeholder": ("Describe the problem…", "समस्या बताइए…", "समस्या सांगा…"),
    "chat.send": ("Send", "भेजें", "पाठवा"),
    "chat.mic": ("Speak", "बोलें", "बोला"),
    "chat.stop": ("Stop", "रोकें", "थांबवा"),
    "chat.listening": ("Listening… speak now", "सुन रहा हूँ… बोलिए", "ऐकत आहे… बोला"),
    "chat.transcribing": ("Turning your voice into text…", "आपकी आवाज़ को लिखित रूप में बदल रहा हूँ…", "तुमच्या आवाजाचे लिखित रूप करत आहे…"),
    "chat.mic_blocked": (
        "The microphone is blocked. Allow it in the browser, or type your complaint.",
        "माइक्रोफ़ोन बंद है। ब्राउज़र में अनुमति दें, या शिकायत लिखकर बताएँ।",
        "माइक्रोफोन बंद आहे. ब्राउझरमध्ये परवानगी द्या किंवा तक्रार लिहून सांगा.",
    ),
    "chat.no_speech": (
        "No speech was heard. Try again, closer to the microphone.",
        "कोई आवाज़ सुनाई नहीं दी। माइक्रोफ़ोन के पास आकर फिर कोशिश करें।",
        "आवाज ऐकू आला नाही. माइक्रोफोनच्या जवळ येऊन पुन्हा प्रयत्न करा.",
    ),
    "chat.voice_error": (
        "Voice input did not work ({error}). You can type instead.",
        "आवाज़ से लिखना नहीं हो पाया ({error})। आप लिखकर बता सकते हैं।",
        "आवाजावरून लिहिणे जमले नाही ({error}). तुम्ही लिहून सांगू शकता.",
    ),
    "chat.examples": ("Try an example", "उदाहरण आज़माएँ", "उदाहरण वापरून पहा"),
    "chat.chip.1": (
        "Big pothole on the main road near Bhokar bus stand since last week",
        "Big pothole on the main road near Bhokar bus stand since last week",
        "Big pothole on the main road near Bhokar bus stand since last week",
    ),
    "chat.chip.2": (
        "नळाला गेले चार दिवस पाणी आलेले नाही, किनवट", "नळाला गेले चार दिवस पाणी आलेले नाही, किनवट", "नळाला गेले चार दिवस पाणी आलेले नाही, किनवट",
    ),
    "chat.chip.3": (
        "कचरा गाड़ी नहीं आई, देगलूर में बदबू है", "कचरा गाड़ी नहीं आई, देगलूर में बदबू है", "कचरा गाड़ी नहीं आई, देगलूर में बदबू है",
    ),
    "chat.chip.4": (
        "A live electric wire is lying open near the school in Biloli",
        "A live electric wire is lying open near the school in Biloli",
        "A live electric wire is lying open near the school in Biloli",
    ),

    # --- the draft the citizen checks before sending
    "slip.title": ("Your complaint draft", "आपकी शिकायत का ड्राफ़्ट", "तुमच्या तक्रारीचा मसुदा"),
    "slip.category": ("Category", "श्रेणी", "वर्ग"),
    "slip.unclear": ("Not sure yet", "अभी पक्का नहीं", "अजून निश्चित नाही"),
    "slip.goes_to": ("Goes to", "किसके पास जाएगी", "कोणाकडे जाईल"),
    "slip.deadline": ("Expected within {n} days", "{n} दिन में अपेक्षित", "{n} दिवसांत अपेक्षित"),
    "slip.taluka": ("Taluka", "तालुका", "तालुका"),
    "slip.choose": ("Choose…", "चुनें…", "निवडा…"),
    "slip.locality": ("Village / area", "गाँव / इलाका", "गाव / परिसर"),
    "slip.urgency": ("How urgent", "कितनी जल्दी", "किती तातडीचे"),
    "slip.description": ("What happened", "क्या हुआ", "काय झाले"),
    "slip.sensitive": ("Sensitive: a person will review it", "संवेदनशील: कोई व्यक्ति इसे देखेगा", "संवेदनशील: माणूस तपासेल"),
    "slip.consent": (
        "You may contact me about this complaint on the mobile number and email in my account.",
        "इस शिकायत के बारे में मेरे खाते के मोबाइल नंबर और ईमेल पर मुझसे संपर्क किया जा सकता है।",
        "या तक्रारीबद्दल माझ्या खात्यातील मोबाइल क्रमांक आणि ईमेलवर माझ्याशी संपर्क साधला जाऊ शकतो.",
    ),
    "slip.confirm": ("Confirm and submit", "पक्का करें और जमा करें", "निश्चित करा आणि सादर करा"),
    "slip.edit": ("Change something", "कुछ बदलना है", "काही बदलायचे आहे"),
    "slip.sending": ("Sending…", "भेज रहा हूँ…", "पाठवत आहे…"),
    "slip.track": ("Open this complaint", "शिकायत खोलें", "तक्रार उघडा"),
    "slip.registered": ("Registered", "दर्ज हुई", "नोंदवली"),

    # --- device location
    "loc.title": ("Your location", "आपकी लोकेशन", "तुमचे लोकेशन"),
    "loc.button": ("Use my location", "मेरी लोकेशन इस्तेमाल करें", "माझे लोकेशन वापरा"),
    "loc.why": (
        "Your browser will ask first. Only the officers handling this complaint can see it. It helps them check the place.",
        "पहले आपका ब्राउज़र अनुमति माँगेगा। इसे सिर्फ़ इस शिकायत पर काम करने वाले अधिकारी देख सकते हैं। इससे जगह जाँचने में मदद मिलती है।",
        "आधी तुमचा ब्राउझर परवानगी विचारेल. हे फक्त या तक्रारीवर काम करणारे अधिकारी पाहू शकतात. त्यामुळे ठिकाण तपासायला मदत होते.",
    ),
    "loc.added": ("Location added (accurate to about {m} m).", "लोकेशन जुड़ गई (लगभग {m} मीटर तक सटीक)।", "लोकेशन जोडले (सुमारे {m} मीटरपर्यंत अचूक)."),
    "loc.nearest": ("Closest taluka: {name}.", "सबसे नज़दीकी तालुका: {name}।", "सर्वात जवळचा तालुका: {name}."),
    "loc.differs": (
        "You chose {chosen}, but your location is closest to {near}. Please check the taluka.",
        "आपने {chosen} चुना है, पर आपकी लोकेशन {near} के सबसे पास है। कृपया तालुका जाँच लें।",
        "तुम्ही {chosen} निवडले आहे, पण तुमचे लोकेशन {near} जवळ आहे. कृपया तालुका तपासा.",
    ),
    "loc.remove": ("Remove location", "लोकेशन हटाएँ", "लोकेशन काढा"),
    "loc.finding": ("Finding your location…", "आपकी लोकेशन ढूँढ रहा हूँ…", "तुमचे लोकेशन शोधत आहे…"),
    "loc.denied": (
        "Location is blocked for this site. You can still submit. To add it, allow location in the browser settings.",
        "इस साइट के लिए लोकेशन बंद है। आप फिर भी जमा कर सकते हैं। जोड़ने के लिए ब्राउज़र की सेटिंग में लोकेशन की अनुमति दें।",
        "या साइटसाठी लोकेशन बंद आहे. तरीही तुम्ही सादर करू शकता. जोडण्यासाठी ब्राउझर सेटिंगमध्ये लोकेशनची परवानगी द्या.",
    ),
    "loc.unavailable": (
        "Your location could not be found. You can still submit.",
        "आपकी लोकेशन नहीं मिल सकी। आप फिर भी जमा कर सकते हैं।",
        "तुमचे लोकेशन मिळाले नाही. तरीही तुम्ही सादर करू शकता.",
    ),
    "loc.timeout": (
        "Finding your location took too long. You can still submit.",
        "लोकेशन ढूँढने में बहुत समय लगा। आप फिर भी जमा कर सकते हैं।",
        "लोकेशन शोधायला खूप वेळ लागला. तरीही तुम्ही सादर करू शकता.",
    ),
    "loc.unsupported": (
        "This browser cannot share a location. You can still submit.",
        "यह ब्राउज़र लोकेशन साझा नहीं कर सकता। आप फिर भी जमा कर सकते हैं।",
        "हा ब्राउझर लोकेशन शेअर करू शकत नाही. तरीही तुम्ही सादर करू शकता.",
    ),

    # --- My complaints
    "my.title": ("My complaints", "मेरी शिकायतें", "माझ्या तक्रारी"),
    "my.hello": ("Hello, {name}", "नमस्ते, {name}", "नमस्कार, {name}"),
    "my.report": ("Report a problem", "समस्या बताएँ", "समस्या सांगा"),
    "my.verify.title": ("Confirm your mobile number", "अपना मोबाइल नंबर पक्का करें", "तुमचा मोबाइल क्रमांक निश्चित करा"),
    "my.verify.text": (
        "You can report a problem once your mobile number is confirmed.",
        "मोबाइल नंबर पक्का होने के बाद ही आप समस्या बता सकते हैं।",
        "मोबाइल क्रमांक निश्चित झाल्यावरच तुम्ही समस्या सांगू शकता.",
    ),
    "my.verify.cta": ("Confirm now", "अभी पक्का करें", "आता निश्चित करा"),
    "my.count.open": ("Open", "खुली", "खुल्या"),
    "my.count.waiting": ("Waiting for you", "आपके जवाब की प्रतीक्षा में", "तुमच्या उत्तराची प्रतीक्षा"),
    "my.count.closed": ("Closed", "बंद", "बंद"),
    "my.col.ref": ("Reference", "संदर्भ क्रमांक", "संदर्भ क्रमांक"),
    "my.col.complaint": ("Complaint", "शिकायत", "तक्रार"),
    "my.col.status": ("Status", "स्थिति", "स्थिती"),
    "my.col.due": ("Expected by", "अपेक्षित तिथि", "अपेक्षित तारीख"),
    "my.empty": (
        "You have not reported a problem yet. Use Report a problem to start.",
        "आपने अभी कोई समस्या नहीं बताई है। शुरू करने के लिए “समस्या बताएँ” दबाएँ।",
        "तुम्ही अजून कोणतीही समस्या सांगितलेली नाही. सुरू करण्यासाठी “समस्या सांगा” दाबा.",
    ),
    "my.waiting": ("Waiting for your confirmation", "आपकी पुष्टि की प्रतीक्षा में", "तुमच्या पुष्टीची प्रतीक्षा"),
    "my.reviewing": ("A person is reviewing this", "कोई व्यक्ति इसे देख रहा है", "माणूस हे तपासत आहे"),
    "my.late": ("Past the expected date", "अपेक्षित तिथि निकल गई", "अपेक्षित तारीख उलटली"),
    "my.profile.title": ("Your details", "आपकी जानकारी", "तुमची माहिती"),
    "my.profile.note": (
        "These stay private. Officers see them partly hidden, and only when they need them.",
        "ये निजी रहती हैं। अधिकारियों को ये आंशिक रूप से छिपी दिखती हैं, और सिर्फ़ ज़रूरत पड़ने पर।",
        "हे खाजगी राहते. अधिकाऱ्यांना ते अंशतः लपवलेले दिसते, आणि फक्त गरज असेल तेव्हाच.",
    ),
    "my.profile.name": ("Name", "नाम", "नाव"),
    "my.profile.phone": ("Mobile", "मोबाइल", "मोबाइल"),
    "my.profile.email": ("Email", "ईमेल", "ईमेल"),
    "my.profile.verified": ("confirmed", "पक्का", "निश्चित"),
    "my.profile.unverified": ("not confirmed", "पक्का नहीं", "निश्चित नाही"),
    "my.data.title": ("My data", "मेरा डेटा", "माझा डेटा"),
    "my.data.text": (
        "You can download everything linked to your account, or delete the account. Deleting removes your name, email, phone number and photos. "
        "The complaints stay as a public record of the problem, without any link to you.",
        "आप अपने खाते से जुड़ी सारी जानकारी डाउनलोड कर सकते हैं, या खाता हटा सकते हैं। हटाने पर आपका नाम, ईमेल, फ़ोन नंबर और फ़ोटो मिट जाते हैं। "
        "शिकायतें समस्या के सार्वजनिक रिकॉर्ड के रूप में रहती हैं, पर उनमें आपसे कोई जुड़ाव नहीं रहता।",
        "तुम्ही तुमच्या खात्याशी जोडलेली सर्व माहिती डाउनलोड करू शकता, किंवा खाते हटवू शकता. हटवल्यावर तुमचे नाव, ईमेल, फोन क्रमांक आणि फोटो काढले जातात. "
        "तक्रारी समस्येची सार्वजनिक नोंद म्हणून राहतात, पण त्यांचा तुमच्याशी कोणताही संबंध राहत नाही.",
    ),
    "my.data.download": ("Download my data", "मेरा डेटा डाउनलोड करें", "माझा डेटा डाउनलोड करा"),
    "my.delete.summary": ("Delete my account", "मेरा खाता हटाएँ", "माझे खाते हटवा"),
    "my.delete.password": ("Your password", "आपका पासवर्ड", "तुमचा पासवर्ड"),
    "my.delete.ok": ("I understand this cannot be undone", "मैं समझता/समझती हूँ कि इसे वापस नहीं किया जा सकता", "हे परत करता येणार नाही हे मला समजले आहे"),
    "my.delete.tick": ("Tick the box to confirm.", "पुष्टि के लिए बॉक्स पर निशान लगाएँ।", "पुष्टीसाठी चौकटीत खूण करा."),
    "my.delete.button": ("Delete my account", "मेरा खाता हटाएँ", "माझे खाते हटवा"),
    "my.deleted": ("Your account was deleted.", "आपका खाता हटा दिया गया।", "तुमचे खाते हटवले गेले."),

    # --- complaint page
    "track.loading": ("Loading your complaint…", "आपकी शिकायत लोड हो रही है…", "तुमची तक्रार लोड होत आहे…"),
    "track.back": ("All my complaints", "मेरी सारी शिकायतें", "माझ्या सर्व तक्रारी"),
    "track.label": ("Complaint", "शिकायत", "तक्रार"),
    "track.category": ("Category", "श्रेणी", "वर्ग"),
    "track.department": ("Department", "विभाग", "विभाग"),
    "track.due": ("Expected by", "अपेक्षित तिथि", "अपेक्षित तारीख"),
    "track.late": (
        "The expected date has passed. The complaint is still open and has been raised with the District Grievance Coordination Cell.",
        "अपेक्षित तिथि निकल गई है। शिकायत अब भी खुली है और उसे ज़िला शिकायत समन्वय प्रकोष्ठ को भेजा गया है।",
        "अपेक्षित तारीख उलटली आहे. तक्रार अजूनही खुली आहे आणि ती जिल्हा तक्रार समन्वय कक्षाकडे पाठवली आहे.",
    ),
    "track.person": (
        "A person is handling this. It will not be closed automatically.",
        "इसे कोई व्यक्ति देख रहा है। यह अपने-आप बंद नहीं होगी।",
        "हे माणूस पाहत आहे. ते आपोआप बंद होणार नाही.",
    ),
    "track.sensitive": (
        "Because this is sensitive, your identity is hidden from the officers who see the case.",
        "संवेदनशील होने के कारण आपकी पहचान इस मामले को देखने वाले अधिकारियों से छिपी रहती है।",
        "संवेदनशील असल्याने तुमची ओळख हे प्रकरण पाहणाऱ्या अधिकाऱ्यांपासून लपवली जाते.",
    ),
    "track.reply": ("Message from the department", "विभाग का संदेश", "विभागाचा संदेश"),
    "track.history": ("What has happened", "अब तक क्या हुआ", "आतापर्यंत काय झाले"),
    "track.closed": ("This complaint is closed. Thank you.", "यह शिकायत बंद है। धन्यवाद।", "ही तक्रार बंद आहे. धन्यवाद."),
    "track.photos": ("Photos", "फ़ोटो", "फोटो"),
    "track.not_found": (
        "We could not find that complaint in your account.",
        "यह शिकायत आपके खाते में नहीं मिली।",
        "ही तक्रार तुमच्या खात्यात सापडली नाही.",
    ),
    "track.photo_blocked": (
        "Photos are not accepted on this complaint because a photo can identify people. Describe the place in words instead.",
        "इस शिकायत पर फ़ोटो नहीं ली जाती क्योंकि फ़ोटो से लोगों की पहचान हो सकती है। जगह को शब्दों में बताइए।",
        "या तक्रारीवर फोटो घेतले जात नाहीत कारण फोटोमुळे लोकांची ओळख पटू शकते. ठिकाण शब्दांत सांगा.",
    ),
    "track.confirm.title": ("Is it fixed?", "क्या समस्या ठीक हो गई?", "समस्या सुटली का?"),
    "track.confirm.text": (
        "The department says this is fixed. Only you can close it. If the problem is still there, tell us and it goes back to an officer.",
        "विभाग का कहना है कि यह ठीक हो गई है। इसे सिर्फ़ आप बंद कर सकते हैं। समस्या बनी हुई है तो बताइए, यह फिर अधिकारी के पास जाएगी।",
        "विभागाचे म्हणणे आहे की हे सुटले आहे. ते फक्त तुम्ही बंद करू शकता. समस्या तशीच असेल तर सांगा, ती पुन्हा अधिकाऱ्याकडे जाईल.",
    ),
    "track.confirm.yes": ("Yes, it is fixed", "हाँ, ठीक हो गई", "हो, सुटली"),
    "track.confirm.no": ("No, it is not fixed", "नहीं, ठीक नहीं हुई", "नाही, सुटली नाही"),
    "track.confirm.why": ("What is still wrong? (optional)", "अब भी क्या गड़बड़ है? (वैकल्पिक)", "अजून काय चुकले आहे? (ऐच्छिक)"),
    "track.confirm.send": ("Send to an officer", "अधिकारी को भेजें", "अधिकाऱ्याकडे पाठवा"),
    "track.confirmed": ("Thank you. The complaint is closed.", "धन्यवाद। शिकायत बंद हो गई।", "धन्यवाद. तक्रार बंद झाली."),
    "track.disputed": ("Recorded. An officer will look at it again.", "दर्ज हो गया। अधिकारी इसे फिर देखेंगे।", "नोंदवले. अधिकारी पुन्हा पाहतील."),
    "track.fb.title": ("How was the service?", "सेवा कैसी रही?", "सेवा कशी वाटली?"),
    "track.fb.help": ("1 is very poor, 5 is very good.", "1 बहुत खराब, 5 बहुत अच्छा।", "1 अतिशय वाईट, 5 अतिशय चांगली."),
    "track.fb.pick": ("Choose a rating from 1 to 5.", "1 से 5 के बीच रेटिंग चुनें।", "1 ते 5 मधील रेटिंग निवडा."),
    "track.fb.comment": ("Anything to add? (optional)", "कुछ और कहना है? (वैकल्पिक)", "आणखी काही सांगायचे आहे? (ऐच्छिक)"),
    "track.fb.send": ("Send feedback", "प्रतिक्रिया भेजें", "प्रतिक्रिया पाठवा"),
    "track.fb.thanks": ("Thank you for your feedback.", "आपकी प्रतिक्रिया के लिए धन्यवाद।", "तुमच्या प्रतिक्रियेबद्दल धन्यवाद."),
    "track.fb.shown": ("You rated this service {n} out of 5.", "आपने इस सेवा को 5 में से {n} दिए।", "तुम्ही या सेवेला 5 पैकी {n} दिले."),

    # --- photos (used by both sides; the AI-check lines are only shown to officers)
    "photo.none": ("No photos yet.", "अभी कोई फ़ोटो नहीं।", "अजून फोटो नाहीत."),
    "photo.before": ("Problem photo", "समस्या की फ़ोटो", "समस्येचा फोटो"),
    "photo.after": ("Photo of the work", "काम की फ़ोटो", "कामाचा फोटो"),
    "photo.by_citizen": ("added by the citizen", "नागरिक ने जोड़ी", "नागरिकाने जोडला"),
    "photo.by_you": ("added by you", "आपने जोड़ी", "तुम्ही जोडला"),
    "photo.by_officer": ("added by the department", "विभाग ने जोड़ी", "विभागाने जोडला"),
    "photo.add": ("Add a photo of the problem", "समस्या की फ़ोटो जोड़ें", "समस्येचा फोटो जोडा"),
    "photo.help": (
        "JPEG, PNG or WebP. Camera and location details are removed from the picture. Please do not photograph people's faces.",
        "JPEG, PNG या WebP। फ़ोटो से कैमरे और लोकेशन की जानकारी हटा दी जाती है। कृपया लोगों के चेहरों की फ़ोटो न लें।",
        "JPEG, PNG किंवा WebP. फोटोमधून कॅमेरा आणि लोकेशनची माहिती काढून टाकली जाते. कृपया लोकांच्या चेहऱ्यांचे फोटो काढू नका.",
    ),
    "photo.loc_note": (
        "When you send the photo, your browser may ask for your location. It is kept private and helps officers check the place.",
        "फ़ोटो भेजते समय आपका ब्राउज़र लोकेशन की अनुमति माँग सकता है। यह निजी रहती है और अधिकारियों को जगह जाँचने में मदद करती है।",
        "फोटो पाठवताना तुमचा ब्राउझर लोकेशनची परवानगी विचारू शकतो. ती खाजगी राहते आणि अधिकाऱ्यांना ठिकाण तपासायला मदत करते.",
    ),
    "photo.caption": ("Short caption (optional)", "छोटा विवरण (वैकल्पिक)", "छोटे वर्णन (ऐच्छिक)"),
    "photo.kind": ("Type of photo", "फ़ोटो का प्रकार", "फोटोचा प्रकार"),
    "photo.upload": ("Upload photo", "फ़ोटो भेजें", "फोटो पाठवा"),
    "photo.uploading": ("Uploading…", "भेज रहा हूँ…", "पाठवत आहे…"),
    "photo.choose": ("Choose a photo first.", "पहले फ़ोटो चुनें।", "आधी फोटो निवडा."),
    "photo.added": ("Photo added.", "फ़ोटो जुड़ गई।", "फोटो जोडला."),
    "photo.too_big": (
        "The photo is still larger than 4 MB. Choose a smaller one.",
        "फ़ोटो अब भी 4 MB से बड़ी है। छोटी फ़ोटो चुनें।",
        "फोटो अजूनही 4 MB पेक्षा मोठा आहे. लहान फोटो निवडा.",
    ),
    "photo.ai_check": ("AI photo check (advice only)", "AI की फ़ोटो जाँच (सिर्फ़ सलाह)", "AI फोटो तपासणी (केवळ सल्ला)"),
    "photo.hash_distance": ("picture difference {n}/64", "चित्र का अंतर {n}/64", "चित्रातील फरक {n}/64"),
    "photo.ai_note": (
        "Only the citizen can confirm that the problem is fixed.",
        "समस्या ठीक हुई या नहीं, यह सिर्फ़ नागरिक तय कर सकता है।",
        "समस्या सुटली की नाही हे फक्त नागरिक ठरवू शकतो.",
    ),
}
