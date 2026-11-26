"""Rule-based sector tagging for listed policies.

Two signals: the owning ministry (primary) and keywords in the title (adds extra sectors).
Deliberately simple and transparent so anyone can audit why a policy sits in a bucket.
"""
import re

MINISTRY_SECTORS = [
    (r"agricultur|farmers", ["agriculture"]),
    (r"animal husbandry|dairy|fisheries", ["animal-fisheries"]),
    (r"food processing", ["agriculture", "industry-msme"]),
    (r"cooperation", ["rural", "agriculture"]),
    (r"environment|forest|climate", ["environment"]),
    (r"jal shak|water resources|drinking water", ["water-sanitation"]),
    (r"power|new and renewable|petroleum|coal|atomic energy", ["energy"]),
    (r"mines|steel", ["mining"]),
    (r"commerce|industry|textiles|heavy industr|micro, small|chemicals", ["industry-msme"]),
    (r"commerce", ["commerce-trade"]),
    (r"consumer affairs|food and public distribution", ["food-consumer"]),
    (r"corporate affairs", ["corporate"]),
    (r"finance", ["finance-banking"]),
    (r"labour|skill development", ["labour"]),
    (r"health|ayush", ["health"]),
    (r"education|human resource", ["education"]),
    (r"social justice|women and child|minority|tribal|disabilit", ["social-welfare"]),
    (r"rural development|panchayati|north eastern", ["rural"]),
    (r"housing|urban", ["urban"]),
    (r"road transport|railways|civil aviation|shipping|ports", ["transport"]),
    (r"electronics|information technology|communications|information and broadcasting|telecom", ["digital-telecom"]),
    (r"science|earth sciences|space|biotechnology", ["science-tech"]),
    (r"law and justice|legislative|legal affairs|personnel|parliamentary|statistics", ["governance-law"]),
    (r"home affairs", ["home-security"]),
    (r"defence|external affairs", ["defence-external"]),
    (r"culture|tourism|youth affairs|sports", ["culture-tourism"]),
]

TITLE_SECTORS = [
    (r"\b(income[- ]tax|goods and services tax|gst|customs|excise|tariff|central tax|integrated tax|cess|stamp|finance act|taxation)\b", ["taxation"]),
    (r"\b(bank|banking|reserve bank|insurance|securities|sebi|pension|provident|chit|money|currency|coinage|debt|insolvency)\b", ["finance-banking"]),
    (r"\b(waste|plastic|e-waste|biomedical|bio-medical|hazardous|battery|recycl)\w*", ["waste-management", "environment"]),
    (r"\b(pollution|environment|forest|wild ?life|biodiversity|air \(prevention|water \(prevention|ozone|coastal|wetland|noise)\w*", ["environment"]),
    (r"\b(water \(prevention|water supply|drinking water|water resources|river|ganga|dam safety|groundwater|ground water|sanitation|sewer|irrigation|manual scavengers)\w*", ["water-sanitation"]),
    (r"\b(electricity|energy|petroleum|oil|gas|coal|nuclear|atomic|solar)\b", ["energy"]),
    (r"\b(mine|mines|mineral|mining)\b", ["mining"]),
    (r"\b(agricultur|seed|fertili[sz]er|insecticide|pesticide|crop|farm|plant variet|warehous|marketing of agricultural)\w*", ["agriculture"]),
    (r"\b(jute|tea|coffee|rubber|spices|tobacco|coconut|cardamom|sugar|sugarcane)\b", ["agriculture"]),
    (r"\b(cattle|livestock|animal|dairy|milk|fish|veterinar)\w*", ["animal-fisheries"]),
    (r"\b(food|essential commodities|public distribution|consumer|weights and measures|legal metrology|standards of weights)\w*", ["food-consumer"]),
    (r"\b(company|companies|competition|partnership|llp|chartered accountant|cost and works|company secretar)\w*", ["corporate"]),
    (r"\b(export|import|foreign trade|special economic zone|sez)\w*", ["commerce-trade"]),
    (r"\b(industr|factory|factories|msme|micro, small|boilers|explosives|patent|trade marks|copyright|design|bureau of indian standards)\w*", ["industry-msme"]),
    (r"\b(labour|wages|wage|employees|workmen|workers|trade union|industrial disputes|social security|gratuity|maternity benefit|bonus|apprentice|employment|occupational safety)\w*", ["labour"]),
    (r"\b(health|medical|drugs|cosmetics|pharmac|hospital|nursing|dentist|homoeopath|ayurved|unani|mental|epidemic|clinical|blood|organ|transplant|vaccin|tuberculosis|leprosy|surrogacy|pre-conception)\w*", ["health"]),
    (r"\b(university|universities|education|school|college|institute of technology|iit|nit|teacher|scholarship|vidyapeeth|vishwavidyalaya)\w*", ["education"]),
    (r"\b(women|child|children|juvenile|dowry|marriage|adoption|disabilit|persons with|scheduled castes|scheduled tribes|atrocities|minorit|senior citizen|parents|transgender|bonded labour|beggar|untouchab|civil rights)\w*", ["social-welfare"]),
    (r"\b(panchayat|rural|village|employment guarantee|gram)\w*", ["rural"]),
    (r"\b(municipal|urban|housing|real estate|rent|town planning|slum|metro|delhi development)\w*", ["urban"]),
    (r"\b(motor vehicle|road|highway|railway|aircraft|airport|aviation|shipping|merchant|ports?\b|vessel|inland waterway|carriage|tramway|transport)\w*", ["transport"]),
    (r"\b(information technology|telegraph|telecom|wireless|broadcasting|cable television|cinematograph|press and registration|digital|data protection|post office|postal)\w*", ["digital-telecom"]),
    (r"\b(science|research|space|biotechnolog|scientific)\w*", ["science-tech"]),
    (r"\b(constitution|court|judges|advocates|legal services|arbitration|evidence|limitation|civil procedure|criminal procedure|penal|nyaya|sanhita|adhiniyam|right to information|election|representation of the people|lokpal|vigilance|official languages|public servants|administrative tribunal|notaries|oaths|registration)\w*", ["governance-law"]),
    (r"\b(police|prison|arms|explosive|terroris|unlawful activities|citizenship|foreigners|passport|immigration|disaster|fire service|border|narcotic|psychotropic|census|central reserve|security force)\w*", ["home-security"]),
    (r"\b(army|navy|air force|defence|cantonment|armed forces|military|coast guard|extradition|diplomatic|consular|geneva conventions|united nations)\w*", ["defence-external"]),
    (r"\b(museum|archaeolog|monument|antiquit|culture|heritage|sport|tourism|national library|kala|sangeet|lalit)\w*", ["culture-tourism"]),
    (r"\b(land|property|tenancy|acquisition|transfer of property|benami|revenue|survey|estate)\w*", ["land-revenue"]),
]

_m = [(re.compile(p, re.I), s) for p, s in MINISTRY_SECTORS]
_t = [(re.compile(p, re.I), s) for p, s in TITLE_SECTORS]


def sectors_for(ministry: str, title: str) -> list:
    out = []
    for rx, s in _m:
        if ministry and rx.search(ministry):
            out += s
    for rx, s in _t:
        if title and rx.search(title):
            out += s
    if not out:
        out = ["governance-law"]
    seen, res = set(), []
    for s in out:
        if s not in seen:
            seen.add(s)
            res.append(s)
    return res
