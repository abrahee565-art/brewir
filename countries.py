"""يحدد الدول المذكورة في الخبر من كلماته. تصنيف تقريبي يعتمد على الأسماء والنِّسَب والعواصم."""
import re

ARAB = {
    "السعودية": "السعوديه سعودي الرياض مكه الدرعيه نيوم ارامكو",
    "الإمارات": "الامارات اماراتي دبي ابوظبي ابو_ظبي الشارقه",
    "الكويت": "الكويت كويتي",
    "قطر": "قطر قطري الدوحه",
    "البحرين": "البحرين بحريني المنامه",
    "عُمان": "سلطنه_عمان عماني مسقط",
    "اليمن": "اليمن يمني صنعاء عدن الحوثي الحوثيين الحوثيون حوثي",
    "العراق": "العراق عراقي بغداد البصره اربيل",
    "سوريا": "سوريا سوريه سوري دمشق حلب",
    "الأردن": "الاردن اردني",
    "لبنان": "لبنان لبناني بيروت حزب_الله_اللبناني",
    "فلسطين": "فلسطين فلسطيني غزه الضفه_الغربيه القدس رام_الله حماس",
    "مصر": "مصر مصري القاهره الزمالك بيراميدز",
    "السودان": "السودان سوداني الخرطوم دارفور",
    "ليبيا": "ليبيا ليبي بنغازي",
    "تونس": "تونس تونسي",
    "الجزائر": "الجزائر جزائري",
    "المغرب": "المغرب مغربي الرباط الدار_البيضاء",
    "موريتانيا": "موريتانيا موريتاني نواكشوط",
    "الصومال": "الصومال صومالي مقديشو",
    "جيبوتي": "جيبوتي",
    "جزر القمر": "جزر_القمر",
}
WORLD = {
    "أمريكا": "امريكا اميركا امريكي اميركي الولايات_المتحده واشنطن البيت_الابيض ترامب",
    "بريطانيا": "بريطانيا بريطاني لندن انجلترا انجليزي المملكه_المتحده",
    "فرنسا": "فرنسا فرنسي باريس ماكرون",
    "ألمانيا": "المانيا الماني الالماني برلين",
    "إيطاليا": "ايطاليا ايطالي روما ميلانو",
    "إسبانيا": "اسبانيا اسباني مدريد برشلونه",
    "البرتغال": "البرتغال برتغالي لشبونه",
    "هولندا": "هولندا هولندي امستردام",
    "بلجيكا": "بلجيكا بلجيكي",
    "سويسرا": "سويسرا سويسري",
    "السويد": "السويد سويدي ستوكهولم",
    "النرويج": "النرويج نرويجي اوسلو",
    "بولندا": "بولندا بولندي وارسو",
    "المجر": "المجر المجريه بودابست اوربان",
    "اليونان": "اليونان يوناني اثينا",
    "أوكرانيا": "اوكرانيا اوكراني كييف زيلينسكي",
    "روسيا": "روسيا روسي موسكو الكرملين بوتين",
    "تركيا": "تركيا تركيه التركي انقره اسطنبول اردوغان",
    "إسرائيل": "اسرائيل اسرائيلي تل_ابيب نتنياهو",
    "إيران": "ايران ايراني طهران",
    "أفغانستان": "افغانستان افغاني كابل كابول طالبان",
    "باكستان": "باكستان باكستاني اسلام_اباد",
    "الهند": "الهند هندي نيودلهي",
    "الصين": "الصين صيني بكين",
    "اليابان": "اليابان ياباني طوكيو",
    "كوريا الجنوبية": "كوريا_الجنوبيه الكوري_الجنوبي الكوريه_الجنوبيه",
    "كوريا الشمالية": "كوريا_الشماليه الكوري_الشمالي الكوريه_الشماليه بيونغ_يانغ",
    "إندونيسيا": "اندونيسيا اندونيسي جاكرتا",
    "أستراليا": "استراليا استرالي سيدني",
    "كندا": "كندا كندي اوتاوا",
    "المكسيك": "المكسيك مكسيكي",
    "البرازيل": "البرازيل برازيلي",
    "الأرجنتين": "الارجنتين ارجنتيني",
    "فنزويلا": "فنزويلا فنزويلي كاراكاس كراكاس مادورو",
    "كوبا": "كوبا كوبي هافانا",
    "جنوب أفريقيا": "جنوب_افريقيا جنوب_افريقي",
    "نيجيريا": "نيجيريا نيجيري",
    "إثيوبيا": "اثيوبيا اثيوبي اديس_ابابا",
}
COUNTRIES = ARAB | WORLD


def norm(text):
    text = re.sub(r"عُمان", "سلطنة عمان", text)
    text = re.sub(r"[\u064b-\u0652\u0640]", "", text)
    return text.translate(str.maketrans("أإآةى", "اااهي"))


def pattern(word):
    word = word.replace("_", r"\s")
    stem = "(?:ال|لل)" + word[2:] if word.startswith("ال") else "(?:ال|لل)?" + word
    return stem + ("(?:ه|ين|ون|ات|ان|تين)?" if word.endswith("ي") else "")  # اللواحق للنسبة فقط: «الرياضة» ليست «الرياض»


RULES = {c: re.compile(r"(?<!\w)[وفبلك]?(?:" + "|".join(map(pattern, words.split())) + r")(?!\w)") for c, words in COUNTRIES.items()}


def find(text):
    text = re.sub(r"جنوب السودان|كوبا امريكا|ام[ري]ي?كا (?:اللاتينيه|الجنوبيه|الشماليه)", " ", norm(text))
    return [c for c, rule in RULES.items() if rule.search(text)]


ENGLISH = {
    "السعودية": "Saudi Arabia|Saudi|Saudis|Riyadh|Jeddah|Mecca", "الإمارات": "UAE|United Arab Emirates|Emirati|Dubai|Abu Dhabi|Sharjah",
    "الكويت": "Kuwait|Kuwaiti", "قطر": "Qatar|Qatari|Doha", "البحرين": "Bahrain|Bahraini|Manama", "عُمان": "Oman|Omani|Muscat",
    "اليمن": "Yemen|Yemeni|Sanaa|Houthi|Houthis", "العراق": "Iraq|Iraqi|Baghdad|Basra|Erbil", "سوريا": "Syria|Syrian|Syrians|Damascus|Aleppo",
    "الأردن": "Jordan|Jordanian", "لبنان": "Lebanon|Lebanese|Beirut", "فلسطين": "Palestine|Palestinian|Palestinians|Gaza|West Bank|Hamas",
    "مصر": "Egypt|Egyptian|Egyptians|Cairo", "السودان": "Sudan|Sudanese|Khartoum|Darfur", "ليبيا": "Libya|Libyan|Tripoli|Benghazi",
    "تونس": "Tunisia|Tunisian|Tunis", "الجزائر": "Algeria|Algerian|Algiers", "المغرب": "Morocco|Moroccan|Rabat|Casablanca",
    "موريتانيا": "Mauritania|Mauritanian", "الصومال": "Somalia|Somali|Mogadishu", "جيبوتي": "Djibouti", "جزر القمر": "Comoros",
}
ENGLISH |= {
    "أمريكا": r"United States|US|U\.S|USA|America|American|Americans|Washington|White House|Trump",
    "بريطانيا": r"United Kingdom|UK|Britain|British|England|London",
    "فرنسا": r"France|French|Paris|Macron",
    "ألمانيا": r"Germany|German|Germans|Berlin",
    "إيطاليا": r"Italy|Italian|Italians|Rome|Milan",
    "إسبانيا": r"Spain|Spanish|Madrid|Barcelona",
    "البرتغال": r"Portugal|Portuguese|Lisbon",
    "هولندا": r"Netherlands|Dutch|Amsterdam",
    "بلجيكا": r"Belgium|Belgian",
    "سويسرا": r"Switzerland|Swiss",
    "السويد": r"Sweden|Swedish|Stockholm",
    "النرويج": r"Norway|Norwegian|Oslo",
    "بولندا": r"Poland|Polish|Warsaw",
    "المجر": r"Hungary|Hungarian|Budapest",
    "اليونان": r"Greece|Greek|Athens",
    "أوكرانيا": r"Ukraine|Ukrainian|Ukrainians|Kyiv|Zelenskyy|Zelensky",
    "روسيا": r"Russia|Russian|Russians|Moscow|Kremlin|Putin",
    "تركيا": r"Turkey|Türkiye|Turkiye|Turkish|Ankara|Istanbul|Erdogan",
    "إسرائيل": r"Israel|Israeli|Israelis|Tel Aviv|Netanyahu",
    "إيران": r"Iran|Iranian|Iranians|Tehran",
    "أفغانستان": r"Afghanistan|Afghan|Kabul|Taliban",
    "باكستان": r"Pakistan|Pakistani|Islamabad",
    "الهند": r"India|Indian|New Delhi",
    "الصين": r"China|Chinese|Beijing",
    "اليابان": r"Japan|Japanese|Tokyo",
    "كوريا الجنوبية": r"South Korea|South Korean|Seoul",
    "كوريا الشمالية": r"North Korea|North Korean|Pyongyang",
    "إندونيسيا": r"Indonesia|Indonesian|Jakarta",
    "أستراليا": r"Australia|Australian|Sydney",
    "كندا": r"Canada|Canadian|Ottawa",
    "المكسيك": r"Mexico|Mexican",
    "البرازيل": r"Brazil|Brazilian",
    "الأرجنتين": r"Argentina|Argentine|Argentinian",
    "فنزويلا": r"Venezuela|Venezuelan|Caracas|Maduro",
    "كوبا": r"Cuba|Cuban|Havana",
    "جنوب أفريقيا": r"South Africa|South African",
    "نيجيريا": r"Nigeria|Nigerian",
    "إثيوبيا": r"Ethiopia|Ethiopian|Addis Ababa",
}
NAMES_EN = {c: words.split("|")[0] for c, words in ENGLISH.items()}
RULES_EN = {c: re.compile(rf"\b(?:{words})\b") for c, words in ENGLISH.items()}


def find_en(text):
    text = re.sub(r"South Sudan|(?:Latin|South|North) America|New Mexico", " ", text)
    return [c for c, rule in RULES_EN.items() if rule.search(text)]
