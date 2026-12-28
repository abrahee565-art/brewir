"""يحدد الدول المذكورة في الخبر من كلماته. تصنيف تقريبي يعتمد على الأسماء والنِّسَب والعواصم."""
import re

COUNTRIES = {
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
    text = re.sub(r"جنوب السودان", " ", norm(text))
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
NAMES_EN = {c: words.split("|")[0] for c, words in ENGLISH.items()}
RULES_EN = {c: re.compile(rf"\b(?:{words})\b") for c, words in ENGLISH.items()}


def find_en(text):
    text = text.replace("South Sudan", " ")
    return [c for c, rule in RULES_EN.items() if rule.search(text)]
