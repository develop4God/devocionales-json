"""Tag-verified ground-truth topic queries for retrieval quality: each topic is a
user-style phrasing (single word or multi-sentence) mapped to entry ids that the
corpus itself tagged with that theme. Single source for the relevance tests
(tests/test_semantic_embeddings.py) and the eval baseline
(devocionales_scripts/eval_semantic_search.py).
"""

TOPIC_GROUND_TRUTH = {
    "anxiety": {
        "queries": {
            "single": "I'm so anxious and worried, I can't stop worrying about everything",
            "multi": (
                "I've been so anxious lately.\n"
                "I can't stop worrying about everything going on in my life.\n"
                "It feels like the worry never stops."
            ),
        },
        "ids": {
            "1Peter57KJV20251023",
            "1peter57NIV20251224",
            "fil4v6EN-NIV20270214",
            "phil47KJV20260902",
            "philippians4v6KJV20270318",
        },
    },
    "fear": {
        "queries": {
            "single": "I'm afraid and scared, fear has taken hold of me",
            "multi": (
                "I've been feeling really afraid lately.\n"
                "Fear has taken hold of me and I don't know how to shake it.\n"
                "I feel scared most of the time."
            ),
        },
        "ids": {
            "1john418KJV20251115",
            "1john418KJV20261008",
            "1john418NIV20250929",
            "1john418NIV20270523",
            "juan1427EN-NIV20260109",
            "luke12_4-5NIV20251116",
            "luke12v4-5KJV",
            "mat82627NIV20260121",
            "matthew82627KJV20260630",
        },
    },
    "comfort": {
        "queries": {
            "single": "I need comfort, I'm going through a hard time and feel broken",
            "multi": (
                "I'm going through a really hard time right now.\n"
                "I feel broken and I don't know how to keep going.\n"
                "I just need some comfort."
            ),
        },
        "ids": {
            "2Corintios1_3-4NIV20251117",
            "2corintios1_3-4KJV20251006",
            "john1416KJV",
            "john1427KJV20251029",
            "john16_7-8NIV20261125",
            "john16v7KJV20260106",
            "juan1416-17EN-NIV",
            "rev71617KJV20251204",
            "revelacion71617NIV20260124",
        },
    },
    "rest": {
        "queries": {
            "single": "I'm exhausted and burned out, I need rest",
            "multi": (
                "I've been running on empty for weeks.\n"
                "I'm completely exhausted and burned out.\n"
                "I just need to find real rest."
            ),
        },
        "ids": {
            "devocional20251203EN-NIV",
            "mark631KJV20260516",
            "mark631NIV20251020",
            "mateo1129NIV20270829",
            "matthew112830KJV20260308",
            "matthew1129KJV20270601",
            "mt112830enNIV",
            "revelation14v13KJV20260228",
        },
    },
}

MULTILINGUAL_TOPIC_GROUND_TRUTH = {
    "es": {
        "anxiety_fear": {
            "single": "ansiedad",
            "multi": "Me siento muy ansioso.\nNo puedo dejar de preocuparme.\nSiento miedo todo el tiempo.",
            "ids": {"1pedro57NVI20260111", "filipenses4_6-7NVI20250925"},
        },
        "comfort": {
            "single": "consuelo",
            "multi": "Estoy pasando por un momento muy difícil.\nMe siento roto.\nNecesito consuelo.",
            "ids": {
                "2corintios1_3-4NVI20260319",
                "apocalipsis214NVI",
                "apocalipsis71617NVI",
                "juan16_7NVI",
            },
        },
        "rest": {
            "single": "descanso",
            "multi": "Estoy agotado y exhausto.\nHe estado funcionando sin descanso por semanas.\nNecesito descanso de verdad.",
            "ids": {
                "marcos631NVI20250930",
                "mateo1128-30NVI20260627",
                "mateo1129NVI20270425",
            },
        },
    },
    "pt": {
        "anxiety_fear": {
            "single": "ansiedade",
            "multi": "Estou me sentindo muito ansioso.\nNão consigo parar de me preocupar.\nSinto medo o tempo todo.",
            "ids": {
                "1Pedro5_7PTNVI20250904",
                "1Pedro5v7ARC20260527",
                "filipenses4_6-7ARC20260722",
                "filipenses4v6PTNVI20270216",
            },
        },
        "comfort": {
            "single": "consolo",
            "multi": "Estou passando por um momento muito difícil.\nMe sinto quebrado.\nPreciso de consolo.",
            "ids": {
                "2cor1_3_4ptnvi20260510",
                "2cor7v10ARC20260518",
                "Hebreus21718PTNVI",
                "apocalipse214ARC20260113",
                "apocalipse21_4PTNVI20251006",
                "apocalipse71617ARC",
                "apocalipse71617PTNVI",
                "efesios430ARC",
                "joao16_7_8_PTNVI",
                "joao16v7NVI20251025",
                "romanos15v4ARC20251005",
            },
        },
        "rest": {
            "single": "descanso",
            "multi": "Estou exausto e esgotado.\nEstou sem parar há semanas.\nPreciso de descanso de verdade.",
            "ids": {
                "apocalipse1413PTNVI",
                "marcos631ARC20260130",
                "marcos631PTNVI20260603",
                "mateus1128-30ARC20260121",
                "mateus1128-30PTNVI",
                "mateus1129ARC20270114",
                "mateus1129PTNVI20260808",
            },
        },
    },
    "fr": {
        "anxiety_fear": {
            "single": "crainte",
            "multi": "Je me sens très anxieux.\nJe n'arrive pas à arrêter de m'inquiéter.\nJ'ai peur tout le temps.",
            "ids": {
                "1Jean418FRTOB20270317",
                "1Jean4v18LSG1910",
                "1Jean4v18LSG191020270504",
                "1jean418FRTOB20260212",
                "luc12_4-5LSG1910",
                "luc12v4-5FRTOB20260504",
            },
        },
        "comfort": {
            "single": "consolation",
            "multi": "Je traverse une période très difficile.\nJe me sens brisé.\nJ'ai besoin de consolation.",
            "ids": {
                "2Cor1_3-4LSG1910-20260720",
                "devocional20260207FR-LSG1910",
                "devocional20260227FR1910",
                "devocional_20260227_FR-TOB",
                "jean16R1910",
                "jean16v7LSG1910",
                "juan16frtob20270821",
                "juan16v7FRTOB20260727",
            },
        },
        "rest": {
            "single": "repos",
            "multi": "Je suis épuisé.\nJe fonctionne sans repos depuis des semaines.\nJ'ai besoin d'un vrai repos.",
            "ids": {
                "devocional20250912FR-LSG1910",
                "devocional20260308FRTOB",
                "marc631FR-LSG1910",
                "marc631FRTOB20251207",
                "matthieu1128-30FRTOB",
                "matthieu1128LSG1910",
                "matthieu1129LSG1910",
                "matthieu1129frtob",
            },
        },
    },
    "de": {
        "anxiety_fear": {
            "single": "Angst",
            "multi": "Ich fühle mich sehr ängstlich.\nIch kann nicht aufhören, mir Sorgen zu machen.\nIch habe die ganze Zeit Angst.",
            "ids": {
                "1.Petrus57LU1720251023",
                "1.Petrus57SCH200020251023",
                "Philipper46LU1720270318",
                "Philipper46SCH200020270318",
                "Philipper47LU1720260902",
                "Philipper47SCH200020260902",
            },
        },
        "comfort": {
            "single": "Trost",
            "multi": "Ich mache gerade eine sehr schwere Zeit durch.\nIch fühle mich zerbrochen.\nIch brauche Trost.",
            "ids": {
                "2.Korinther13-4LU1720251006",
                "2.Korinther13-4SCH200020251006",
                "Johannes1416-17LU1720260305",
                "Johannes1416-17SCH200020260305",
                "Johannes1427LU1720251029",
                "Johannes1427SCH200020251029",
                "Johannes167LU1720260106",
                "Johannes167SCH200020260106",
                "Offenbarung716-17LU1720251204",
                "Offenbarung716-17SCH200020251204",
            },
        },
        "rest": {
            "single": "Ruhe",
            "multi": "Ich bin erschöpft und ausgebrannt.\nIch laufe seit Wochen ohne Pause.\nIch brauche echte Ruhe.",
            "ids": {
                "Markus631LU1720260516",
                "Markus631SCH200020260516",
                "Matthäus1128-30LU1720260308",
                "Matthäus1128-30SCH200020260308",
                "Matthäus1129LU1720270601",
                "Matthäus1129SCH200020270601",
                "Offenbarung1413LU1720260228",
                "Offenbarung1413SCH200020260228",
            },
        },
    },
    "ar": {
        "anxiety": {
            "single": "القلق",
            "multi": "أشعر بقلق شديد.\nلا أستطيع التوقف عن القلق.\nأشعر بالخوف طوال الوقت.",
            "ids": {
                "رسالةبطرسالرسولالاولى57SVDA20251023",
                "رسالةبولسالرسولالىاهلفيلبي46SVDA20270318",
                "رسالةبولسالرسولالىاهلفيلبي47SVDA20260902",
                "رِسَالَةُبُطْرُسَٱلرَّسُولِٱلْأُولَى57NAV20251023",
                "رِسَالَةُبُولُسَٱلرَّسُولِإِلَىأَهْلِفِيلِبِّي46NAV20270318",
                "رِسَالَةُبُولُسَٱلرَّسُولِإِلَىأَهْلِفِيلِبِّي47NAV20260902",
            },
        },
        "comfort": {
            "single": "العزاء",
            "multi": "أمر بوقت عصيب جداً.\nأشعر أنني منكسر.\nأحتاج إلى العزاء.",
            "ids": {
                "إِنْجِيلُيُوحَنَّا1416-17NAV20260305",
                "إِنْجِيلُيُوحَنَّا1427NAV20251029",
                "إِنْجِيلُيُوحَنَّا167NAV20260106",
                "انجيليوحنا1416-17SVDA20260305",
                "انجيليوحنا1427SVDA20251029",
                "انجيليوحنا167SVDA20260106",
                "رؤيايوحنااللاهوتي716-17SVDA20251204",
                "رسالةبولسالرسولالثانيةالىاهلكورنثوس13-4SVDA20251006",
                "رُؤْيَايُوحَنَّاٱللَّاهُوتِيِّ716-17NAV20251204",
                "رِسَالَةُبُولُسَٱلرَّسُولِٱلثَّانِيةُإِلَىأَهْلِكُورِنْثُوسَ13-4NAV20251006",
            },
        },
        "rest": {
            "single": "الراحة",
            "multi": "أنا مرهق ومنهك تماماً.\nأعمل بلا توقف منذ أسابيع.\nأحتاج إلى راحة حقيقية.",
            "ids": {
                "إِنْجِيلُمَتَّى1128-30NAV20260308",
                "إِنْجِيلُمَتَّى1129NAV20270601",
                "إِنْجِيلُمَرْقُسَ631NAV20260516",
                "انجيلمتى1128-30SVDA20260308",
                "انجيلمتى1129SVDA20270601",
                "انجيلمرقس631SVDA20260516",
                "رؤيايوحنااللاهوتي1413SVDA20260228",
                "رُؤْيَايُوحَنَّاٱللَّاهُوتِيِّ1413NAV20260228",
            },
        },
    },
    "fil": {
        "anxiety": {
            "single": "Pagkabalisa",
            "multi": "Sobra akong nababalisa.\nHindi ako mapigilan mag-alala.\nParang natatakot ako palagi.",
            "ids": {
                "1Pedro57ASND20251023",
                "1Pedro57MBB0520251023",
                "Filipos46ASND20270318",
                "Filipos47ASND20260902",
                "MgaTaga-Filipos46MBB0520270318",
                "MgaTaga-Filipos47MBB0520260902",
            },
        },
        "comfort": {
            "single": "Kaginhawaan",
            "multi": "Nagdaraan ako sa mahirap na panahon.\nParang nasira ako.\nKailangan ko ng kaginhawaan.",
            "ids": {
                "2Corinto13-4ASND20251006",
                "2MgaTagaCoMBB0520251006",
                "Juan1416-17ASND20260305",
                "Juan141617MBB0520260305",
                "Juan1427ASND20251029",
                "Juan1427MBB0520251029",
                "Juan167ASND20260106",
                "Juan167MBB0520260106",
                "Pahayag716-17ASND20251204",
                "Pahayag716MBB0520251204",
            },
        },
        "rest": {
            "single": "Pahinga",
            "multi": "Pagod na pagod na ako.\nWala akong pahinga sa loob ng mga linggo.\nKailangan ko ng tunay na pahinga.",
            "ids": {
                "Marcos631ASND20260516",
                "Marcos631MBB0520260516",
                "Mateo1128-30ASND20260308",
                "Mateo11283MBB0520260308",
                "Mateo1129ASND20270601",
                "Mateo1129MBB0520270601",
                "Pahayag1413ASND20260228",
                "Pahayag141MBB0520260228",
            },
        },
    },
    "hi": {
        "anxiety": {
            "single": "चिंता",
            "multi": "मुझे बहुत चिंता हो रही है।\nमैं चिंता करना बंद नहीं कर सकता।\nमुझे हर समय डर लगता है।",
            "ids": {
                "1पतरस57HERV20251023",
                "1पतरस57OV20251023",
                "फिलिप्पियों46HERV",
                "फिलिप्पियों46OV20270318",
                "फिलिप्पियों47HERV",
                "फिलिप्पियों47OV20260902",
            },
        },
        "rest": {
            "single": "विश्राम",
            "multi": "मैं बहुत थका हुआ हूँ।\nमैं हफ्तों से बिना आराम के काम कर रहा हूँ।\nमुझे सच में विश्राम चाहिए।",
            "ids": {
                "प्रकाशितवाक्य1413HERV20260228",
                "प्रकाशितवाक्य1413HIOV20260228",
                "मत्ती1128-30HERV20260308",
                "मत्ती1128-30HIOV20260308",
                "मत्ती1129HERV",
                "मत्ती1129OV20270601",
                "मरकुस631HERV20260516",
                "मरकुस631HIOV20260516",
            },
        },
    },
    "ja": {
        "anxiety": {
            "single": "思い煩い",
            "multi": "とても不安を感じています。\n心配が止まりません。\nいつも怖い気持ちです。",
            "ids": {"1peter5v7LB20251023", "1peter5v7SHK200320251014"},
        },
        "comfort": {
            "single": "慰め",
            "multi": "とても辛い時期を過ごしています。\n心が壊れているように感じます。\n慰めが必要です。",
            "ids": {
                "2corinthians1v34LB20251001",
                "2corinthians1v34SHK200320250818",
                "john14v1617LB20251122",
                "john14v1617SHK200320260130",
                "john16v7LB20250901",
                "john16v7SHK200320260226",
                "revelation21v4LB20250926",
                "revelation21v4SHK200320251211",
                "revelation7v1617LB20260605",
                "romans15v4LB20270413",
            },
        },
        "rest": {
            "single": "安息",
            "multi": "とても疲れて燃え尽きています。\n何週間も休みなく働いています。\n本当の休息が必要です。",
            "ids": {
                "matthew11v2830LB20260621",
                "matthew11v2830SHK200320260219",
                "matthew11v29SHK200320260811",
                "revelation14v13SHK200320251207",
            },
        },
    },
    "zh": {
        "anxiety": {
            "single": "焦虑",
            "multi": "我感到非常焦虑。\n我无法停止担心。\n我一直感到害怕。",
            "ids": {
                "彼得前书57CUV191920251023",
                "腓立比书46CUV191920270318",
                "腓立比书47CUV191920260902",
            },
        },
        "comfort": {
            "single": "安慰",
            "multi": "我正在经历一段非常艰难的时期。\n我感到很破碎。\n我需要安慰。",
            "ids": {
                "2corinthians1v34CNV20260224",
                "john14v1617CNV20260327",
                "john14v1CNV20250805",
                "john16v78CNV20270119",
                "john16v7CNV20260712",
                "revelation21v4CNV20260730",
                "启示录716-17CUV191920251204",
                "哥林多后书13-4CUV191920251006",
                "约翰福音1416-17CUV191920260305",
                "约翰福音1427CUV191920251029",
                "约翰福音167CUV191920260106",
            },
        },
        "rest": {
            "single": "安息",
            "multi": "我感到非常疲惫和精疲力竭。\n我已经好几个星期没有休息了。\n我需要真正的休息。",
            "ids": {
                "matthew11v2830CNV20260206",
                "matthew11v29CNV20261118",
                "revelation14v13CNV20260408",
                "启示录1413CUV191920260228",
                "马可福音631CUV191920260516",
                "马太福音1128-30CUV191920260308",
                "马太福音1129CUV191920270601",
            },
        },
    },
}
