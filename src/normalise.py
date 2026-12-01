"""Light-weight normalisation of drug names, toxicities and mechanisms.
Extend SYNONYMS (or data/synonyms.json) as you meet new aliases."""
import json
import os
import re

SYNONYMS = {
    "paracetamol": "acetaminophen", "apap": "acetaminophen", "tylenol": "acetaminophen",
    "adriamycin": "doxorubicin",
    "vpa": "valproic acid", "valproate": "valproic acid", "sodium valproate": "valproic acid",
    "inh": "isoniazid", "rifampin": "rifampicin", "mtx": "methotrexate", "hd-mtx": "methotrexate",
    "co-amoxiclav": "amoxicillin-clavulanate", "augmentin": "amoxicillin-clavulanate",
    "amoxicillin/clavulanate": "amoxicillin-clavulanate", "amoxicillin clavulanate": "amoxicillin-clavulanate",
    "cyclosporine": "cyclosporine a", "ciclosporin": "cyclosporine a", "cyclosporin a": "cyclosporine a",
    "cyclosporin": "cyclosporine a", "csa": "cyclosporine a",
    "dilantin": "phenytoin", "diclofenac sodium": "diclofenac",
}
_extra = os.path.join(os.path.dirname(__file__), "..", "data", "synonyms.json")
if os.path.exists(_extra):
    SYNONYMS.update({k.lower(): v.lower() for k, v in json.load(open(_extra)).items()})


def norm_drug(x):
    if not x:
        return ""
    s = re.sub(r"\s*\(.*?\)", "", str(x)).strip().lower()
    s = re.sub(r"[\s\.,;:]+$", "", s)
    return SYNONYMS.get(s, s)


TOX_CATEGORIES = [
    (r"cholesta|bile duct|biliary", "cholestatic liver injury"),
    (r"steato|fatty liver|nafld|masld", "hepatic steatosis"),
    (r"liver failure|acute liver failure|fulminant", "acute liver failure"),
    (r"autoimmune|immune[- ]mediated", "immune-mediated liver injury"),
    (r"fibrosis|cirrhosis", "liver fibrosis / cirrhosis"),
    (r"mitochondrial tox", "mitochondrial toxicity"),
    (r"hepatotox|liver injury|hepatic injury|hepatocellular|\bdili\b|liver damage|liver tox|"
     r"elevated (liver|alt|ast)|transaminase", "drug-induced liver injury"),
]


def tox_category(x):
    s = (x or "").lower()
    for rx, label in TOX_CATEGORIES:
        if re.search(rx, s):
            return label
    return s.strip() or None


def is_liver(x):
    return bool(re.search(r"liver|hepat|biliary", (x or "").lower()))


MECH_CATEGORIES = [
    (r"reactive metabolite|bioactivat|electrophil|napqi|quinone|covalent|adduct", "reactive metabolite formation"),
    (r"glutathione|\bgsh\b", "glutathione depletion"),
    (r"oxidative stress|\bros\b|reactive oxygen|lipid peroxid|nrf2|antioxidant", "oxidative stress"),
    (r"mitochond|respiratory chain|oxidative phosphorylation|β-oxidation|beta-oxidation", "mitochondrial dysfunction"),
    (r"immun|\bhla\b|t[- ]cell|autoimmun|hypersensitiv|macrophage|neutrophil|kupffer|cytokine|\bil-\d+", "immune-mediated"),
    (r"inflammat|nf-?κb|nf-?kb|\btnf|nlrp3|toll-like|\btlr\d", "inflammation"),
    (r"bile|cholesta|\bbsep\b|\bfxr\b|mrp2", "bile acid / cholestasis"),
    (r"apopto|necro|ferropto|pyropto|caspase|cell death", "apoptosis / cell death"),
    (r"endoplasmic|er stress|unfolded protein|\bupr\b|integrated stress", "ER stress"),
    (r"steato|lipid|fatty|triglycerid|ppar", "lipid metabolism disruption"),
    (r"\bcyp\s?\d|cytochrome p450|metaboli", "metabolism (CYP)"),
    (r"fibro|stellate|collagen|tgf", "fibrogenesis"),
    (r"dna damage|genotox", "DNA damage"),
]


def mechanism_categories(text):
    s = (text or "").lower()
    cats = [label for rx, label in MECH_CATEGORIES if re.search(rx, s)]
    return cats or (["other / unspecified"] if s.strip() else [])
