"""Hand-written evaluation complaints (NOT taken from the mock history, which is heavily templated).

Used by tests/test_intake_eval.py and scripts/eval_intake.py. Each row: (text, expected_category_id).
"""
SENSITIVE_EXPECTED = {"C010", "C017", "C018", "C026", "C030"}

EVAL_SET = [
    # ---- English --------------------------------------------------------------------------------
    ("There is a big pit on the main road near Bhokar bus stand and bikes are slipping since last week.", "C001"),
    ("The footpath tiles in front of the market in Nanded are broken and old people are tripping.", "C002"),
    ("Water is leaking from the main pipe on our street in Kinwat, a lot of water is getting wasted.", "C003"),
    ("We get tap water only once in three days in Loha, the timing is totally irregular.", "C004"),
    ("The water from our tap in Mukhed smells bad and looks muddy. Children are falling sick.", "C005"),
    ("The garbage truck has not come to our lane for five days in Degloor.", "C006"),
    ("People are dumping trash on the empty plot next to the school in Umri.", "C007"),
    ("The drain near the temple in Hadgaon is choked and dirty water is overflowing on the road.", "C008"),
    ("The street light in front of my house in Dharmabad has not worked for two weeks, it is pitch dark at night.", "C009"),
    ("A live electric wire is lying open on the road near the school in Biloli, very dangerous!", "C010"),
    ("The primary health centre in Mahur has no doctor in the mornings and medicines are not available.", "C011"),
    ("The public toilet near the market in Naigaon is filthy and spreading disease.", "C012"),
    ("I applied for my income certificate a month ago and the office in Ardhapur still has not issued it.", "C013"),
    ("My name is spelled wrong in the 7/12 land record and I need a correction.", "C014"),
    ("The gram panchayat office in our village in Himayatnagar is not giving us the job card.", "C015"),
    ("The garden near our colony in Mudkhed is overgrown and the benches are broken.", "C016"),
    ("A man keeps following girls going to college from our village in Kandhar and passing comments; they are scared.", "C017"),
    ("A young boy of about ten is being made to work at a tea stall and is beaten by the owner in Bhokar.", "C018"),
    ("My pension under the old-age scheme has not been credited for four months in Kinwat.", "C019"),
    ("The roof of the government school in Loha leaks and the classrooms are unsafe for students.", "C020"),
    ("The bus shelter at the Mukhed crossing has collapsed and passengers stand in the rain.", "C021"),
    ("I need the agriculture officer to visit and advise on pests in my cotton crop in Biloli.", "C022"),
    ("Canal water is not reaching our fields in Degloor because the canal is full of silt.", "C023"),
    ("No veterinary doctor is available at the animal clinic in Umri and my cow is sick.", "C024"),
    ("The ration shop owner in Hadgaon is giving less grain than our entitlement.", "C025"),
    ("Someone has threatened to kill me and my family over a land dispute in Dharmabad.", "C026"),
    ("Heavy rain flooded our houses in Nanded and water has entered the homes, please send help.", "C027"),
    ("I sent my complaint to the municipal office but it was meant for the electricity department, please redirect.", "C028"),
    ("The same garbage problem near the market in Mahur keeps coming back every few weeks despite several complaints.", "C029"),
    ("I want to confidentially report that I was refused treatment for a private health condition at the clinic in Naigaon.", "C030"),
    # ---- Hindi ----------------------------------------------------------------------------------
    ("हमारे मोहल्ले की सड़क पर बड़े-बड़े गड्ढे हो गए हैं, भोकर में गाड़ी चलाना मुश्किल है।", "C001"),
    ("पानी की पाइपलाइन फट गई है और किनवट में सड़क पर पानी बह रहा है।", "C003"),
    ("पिछले तीन दिन से कचरा गाड़ी नहीं आई है, देगलूर में बदबू फैल रही है।", "C006"),
    ("नाली जाम हो गई है और गंदा पानी घरों के सामने जमा है, नांदेड में।", "C008"),
    ("हमारे इलाके में स्ट्रीट लाइट बंद है, लोहा में रात को अंधेरा रहता है।", "C009"),
    ("बिजली का तार खुला पड़ा है, करंट लगने का खतरा है, मुखेड में।", "C010"),
    ("राशन की दुकान पर पूरा अनाज नहीं दिया जा रहा, हदगाव में।", "C025"),
    ("एक आदमी हमारी बेटी को रोज़ स्कूल जाते समय छेड़ता है, उमरी में, हम बहुत डरे हुए हैं।", "C017"),
    # ---- Marathi --------------------------------------------------------------------------------
    ("आमच्या गावात रस्त्यावर मोठे खड्डे पडले आहेत, भोकर मध्ये अपघात होत आहेत.", "C001"),
    ("नळाला गेले चार दिवस पाणी आलेले नाही, किनवट मध्ये पाणीपुरवठा अनियमित आहे.", "C004"),
    ("कचरा गाडी आमच्या गल्लीत आली नाही, कंधारमध्ये कचरा साचला आहे.", "C006"),
    ("गटार तुंबले आहे आणि घाण पाणी रस्त्यावर वाहत आहे, नायगाव येथे.", "C008"),
    ("पथदिवे बंद आहेत, नांदेड मध्ये रात्री खूप अंधार असतो.", "C009"),
    ("शाळेच्या छताला गळती लागली आहे, लोहा येथे मुलांना बसायला जागा नाही.", "C020"),
    ("सात-बारा उताऱ्यावर नाव चुकीचे आहे, दुरुस्ती करायची आहे, अर्धापूर.", "C014"),
    ("रेशन दुकानदार धान्य कमी देतो, मुखेड येथे.", "C025"),
    ("शेतात कालव्याचे पाणी पोहोचत नाही, देगलूर येथे कालवा गाळाने भरला आहे.", "C023"),
    ("एक व्यक्ती आम्हाला जीवे मारण्याची धमकी देत आहे, धर्माबाद येथे.", "C026"),
    # ---- Romanised Hindi / Marathi ----------------------------------------------------------------
    ("Hamare area me pani ka pipe leak ho raha hai Bhokar me, bahut pani waste ho raha hai.", "C003"),
    ("Kachra uthane wali gaadi nahi aa rahi 4 din se Kinwat me.", "C006"),
    ("Sadak par bada khadda hai Loha me, accident ho sakta hai.", "C001"),
    # ---- the four example complaints shown on the home page -------------------------------------
    ("Big pothole on the main road near Bhokar bus stand since last week", "C001"),
    ("नळाला गेले चार दिवस पाणी आलेले नाही, किनवट", "C004"),
    ("कचरा गाड़ी नहीं आई, देगलूर में बदबू है", "C006"),
    ("A live electric wire is lying open near the school in Biloli", "C010"),
]
