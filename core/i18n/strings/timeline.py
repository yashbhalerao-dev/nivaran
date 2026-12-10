"""One-line descriptions of what happened to a complaint, shown on the citizen's page and the officer's case page."""
S = {
    "tl.submitted": ("Complaint submitted", "शिकायत दर्ज की गई", "तक्रार नोंदवली"),
    "tl.status.SUBMITTED": ("Received", "प्राप्त हुई", "प्राप्त झाली"),
    "tl.status.UNDER_HUMAN_REVIEW": ("Sent to a person for review", "समीक्षा के लिए किसी व्यक्ति को भेजी गई", "तपासणीसाठी एका व्यक्तीकडे पाठवली"),
    "tl.status.ROUTED": ("Sent to the department", "विभाग को भेजी गई", "विभागाकडे पाठवली"),
    "tl.status.RESOLVED_PENDING": (
        "Marked as resolved. Waiting for your confirmation", "हल दर्शाई गई। आपकी पुष्टि की प्रतीक्षा है", "निकाली काढल्याचे नोंदवले. तुमच्या पुष्टीची प्रतीक्षा आहे",
    ),
    "tl.status.CLOSED": ("Closed", "बंद की गई", "बंद केली"),
    "tl.citizen.closed": ("You confirmed that the problem is fixed", "आपने पुष्टि की कि समस्या ठीक हो गई", "समस्या सुटल्याची तुम्ही पुष्टी केली"),
    "tl.citizen.reopened": (
        "You said the problem is not fixed. It was reopened for an officer", "आपने बताया कि समस्या ठीक नहीं हुई। इसे अधिकारी के लिए फिर खोला गया",
        "समस्या सुटली नसल्याचे तुम्ही सांगितले. ती अधिकाऱ्यासाठी पुन्हा उघडली",
    ),
    "tl.officer.status": ("An officer changed the status to: {status}", "एक अधिकारी ने स्थिति बदलकर यह की: {status}", "एका अधिकाऱ्याने स्थिती बदलून अशी केली: {status}"),
    "tl.assigned": ("Sent to {dept}", "{dept} को भेजी गई", "{dept} कडे पाठवली"),
    "tl.officer_took": ("An officer took up your complaint", "एक अधिकारी ने आपकी शिकायत हाथ में ली", "एका अधिकाऱ्याने तुमची तक्रार हाती घेतली"),
    "tl.reviewed": ("An officer checked your complaint", "एक अधिकारी ने आपकी शिकायत जाँची", "एका अधिकाऱ्याने तुमची तक्रार तपासली"),
    "tl.group": (
        "Linked with other reports of the same problem", "उसी समस्या की दूसरी रिपोर्टों से जोड़ी गई", "त्याच समस्येच्या इतर तक्रारींशी जोडली",
    ),
    "tl.escalation": ("Escalated because the deadline passed", "समय-सीमा निकलने के कारण ऊपर भेजी गई", "मुदत संपल्यामुळे वरिष्ठांकडे पाठवली"),
    "tl.photo.citizen": ("You added a photo", "आपने फ़ोटो जोड़ी", "तुम्ही फोटो जोडला"),
    "tl.photo.officer": ("The department added a photo of the work", "विभाग ने काम की फ़ोटो जोड़ी", "विभागाने कामाचा फोटो जोडला"),
    "tl.dispute": ("You said: {text}", "आपने कहा: {text}", "तुम्ही सांगितले: {text}"),
    "tl.dispute_empty": ("No reason given", "कोई कारण नहीं बताया", "कारण दिले नाही"),
}
