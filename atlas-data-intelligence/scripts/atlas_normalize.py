"""Atlas Data Intelligence - shared normalization rules.

Title classification, industry classification (NAICS / NPPES taxonomy / SEC
industry group / company-name keywords), and helpers. Pure Python; imported by
the per-source processors and exported to DuckDB as lookup tables.

Decision-maker classes
  owner         Owner, co-owner, proprietor, managing member, managing/general partner
  founder       Founder, co-founder, founding partner
  c_suite       CEO/COO/CFO/CMO/CTO/CIO/CRO/... and President (chief executive of
                most small US corporations; filterable via normalized_title)
  ambiguous     Role may be a decision-maker but cannot be confirmed (bare
                'Executive Officer', 'Principal', 'Partner', 'Member', 'Chairman',
                credentials only such as 'DDS', untitled company officers)
  nonqualifying Directors, VPs, managers, administrators, agents, incorporators,
                secretaries/treasurers, staff - excluded from contact database
"""
import re

FREEMAIL = {
    "gmail.com", "yahoo.com", "hotmail.com", "aol.com", "outlook.com", "icloud.com", "msn.com",
    "comcast.net", "live.com", "att.net", "verizon.net", "sbcglobal.net", "bellsouth.net", "me.com",
    "ymail.com", "mail.com", "charter.net", "cox.net", "earthlink.net", "protonmail.com", "proton.me",
    "gmx.com", "zoho.com", "frontier.com", "frontiernet.net", "windstream.net", "optonline.net",
    "rocketmail.com", "juno.com", "netzero.net", "mac.com", "q.com", "centurylink.net", "embarqmail.com",
    "roadrunner.com", "twc.com", "rr.com", "suddenlink.net", "mchsi.com", "aim.com", "googlemail.com",
}

# ---------------------------------------------------------------- titles
C_SUITE_ABBR = {
    "CEO": "Chief Executive Officer", "COO": "Chief Operating Officer", "CFO": "Chief Financial Officer",
    "CMO": "Chief Marketing Officer", "CTO": "Chief Technology Officer", "CIO": "Chief Information Officer",
    "CRO": "Chief Revenue Officer", "CGO": "Chief Growth Officer", "CSO": "Chief Strategy Officer",
    "CCO": "Chief Commercial Officer", "CDO": "Chief Digital Officer", "CHRO": "Chief Human Resources Officer",
    "CPO": "Chief Product Officer", "CLO": "Chief Legal Officer", "CISO": "Chief Information Security Officer",
    "CNO": "Chief Nursing Officer", "CAO": "Chief Administrative Officer", "CXO": "Chief Experience Officer",
}
HEALTHCARE_ABBR_OVERRIDE = {"CMO": "Chief Medical Officer", "CNO": "Chief Nursing Officer"}

CREDENTIALS = {
    "MD", "DO", "DDS", "DMD", "DPM", "DC", "OD", "DVM", "PHD", "PSYD", "RN", "NP", "PA", "PAC", "LCSW",
    "LMFT", "LPC", "PT", "DPT", "OT", "OTR", "SLP", "CCC", "ESQ", "CPA", "JD", "RPH", "PHARMD", "MS",
    "MA", "MBA", "MSW", "BSN", "FNP", "APRN", "CRNA", "AUD", "LAC", "DNP", "MPH", "FACS", "DR", "BS",
    "BA", "LMHC", "LCPC", "BCBA", "RD", "LD", "CNM", "OTD", "DPT", "MSN", "LPN", "CMA", "ATC", "LP",
}

_NONQUAL_PATTERNS = [
    r"\bVICE[ -]?PRESIDENT\b", r"\bV\.?P\.?\b", r"\bSVP\b", r"\bEVP\b", r"\bAVP\b", r"\bDIRECTOR\b",
    r"\bMANAGER\b", r"\bMGR\b", r"\bADMINISTRAT", r"\bADMIN\b", r"\bSECRETARY\b", r"\bTREASURER\b",
    r"\bASSISTANT\b", r"\bASST\b", r"\bCONSULTANT\b", r"\bREGISTERED AGENT\b", r"\bAGENT\b",
    r"\bINCORPORATOR\b", r"\bORGANIZER\b", r"\bAUTHORIZED\b", r"\bREPRESENTATIVE\b", r"\bSALES\b",
    r"\bBILLING\b", r"\bCREDENTIAL", r"\bCOORDINATOR\b", r"\bSPECIALIST\b", r"\bANALYST\b", r"\bCLERK\b",
    r"\bSUPERVISOR\b", r"\bRECEPTION", r"\bCONTROLLER\b", r"\bCOMPTROLLER\b", r"\bSUPERINTENDENT\b",
    r"\bSTAFF\b", r"\bEMPLOYEE\b", r"\bGENERAL COUNSEL\b", r"\bBOOKKEEP",
    r"\bOFFICER IN CHARGE\b", r"\bCOMPLIANCE\b", r"\bLEAD\b", r"\bHEAD OF\b", r"\bTRUSTEE\b",
    r"\bFILER\b", r"\bPREPARER\b", r"\bCONTACT\b",
    r"\bOPERATOR\b",
]
# Licensed-professional titles: may well be the practice owner, but ownership is not stated -> ambiguous
_PROFESSIONAL_RE = re.compile(r"^(PHYSICIAN|DENTIST|NURSE|NURSE PRACTITIONER|THERAPIST|PHARMACIST|ATTORNEY|ENGINEER|ACCOUNTANT|"
                              r"PSYCHOLOGIST|OPTOMETRIST|CHIROPRACTOR|PODIATRIST|VETERINARIAN|ARCHITECT|PROVIDER|"
                              r"PRACTITIONER|DOCTOR|SURGEON|COUNSELOR|SOCIAL WORKER|PHYSICAL THERAPIST|AUDIOLOGIST)( [A-Z]+)*$")
_NONQUAL_RE = re.compile("|".join(_NONQUAL_PATTERNS))


def _clean(raw):
    t = (raw or "").upper()
    t = re.sub(r"[\.,;:()\[\]\"']", " ", t)
    t = t.replace("&", " AND ").replace("/", " / ").replace("-", " - ")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def classify_title(raw, healthcare=False):
    """Return (normalized_title, decision_maker_class, all_roles).

    normalized_title is the single most senior qualifying role; all_roles lists
    every qualifying role detected (e.g. 'Owner; Chief Executive Officer').
    """
    if raw is None or str(raw).strip() == "":
        return None, "ambiguous", None
    t = _clean(raw)
    t_nodash = t.replace(" - ", " ")
    roles = []
    # historical / not-yet-serving roles ("Past President", "Former CEO", "President-Elect") are never current executives
    if re.search(r"\b(PAST|FORMER|EX|RETIRED|EMERITUS|EMERITA|ELECT|INCOMING|OUTGOING|DECEASED)\b", t_nodash):
        return None, "ambiguous", None

    # a board office ("Board President", "President of the Board", "Board Chair") is governance, not management,
    # unless the title also names an executive role (e.g. "Board President & CEO", "Executive Director and Board Chair")
    if (re.search(r"\bBOARD (PRESIDENT|CHAIR\w*)\b|\bPRESIDENT,? (OF )?(THE )?BOARD\b|\bCHAIR\w*,? (OF )?(THE )?BOARD\b", t_nodash)
            and not re.search(r"\b(CEO|CHIEF|FOUNDER|CO ?FOUNDER|OWNER|MANAGING MEMBER|EXECUTIVE DIRECTOR)\b", t_nodash)):
        return None, "ambiguous", None

    def add(r):
        if r not in roles:
            roles.append(r)

    # founders / owners first (highest priority)
    if re.search(r"\bCO ?FOUNDER\b", t_nodash): add("Co-Founder")
    elif re.search(r"\bFOUNDING PARTNER\b", t_nodash): add("Founder")
    elif re.search(r"\bFOUNDER\b", t_nodash): add("Founder")
    if re.search(r"\bCO ?OWNER\b", t_nodash): add("Co-Owner")
    elif re.search(r"\bBUSINESS OWNER\b", t_nodash): add("Business Owner")
    elif re.search(r"\bMANAGING OWNER\b", t_nodash): add("Managing Owner")
    elif re.search(r"\b(SOLE )?OWNER\b", t_nodash): add("Owner")
    if re.search(r"\b(SOLE )?PROPRIETOR\b", t_nodash): add("Proprietor")
    if re.search(r"\bMANAGING MEMBER\b", t_nodash): add("Managing Member (Owner)")
    if re.search(r"\b(MANAGING|GENERAL|SENIOR|NAMED|EQUITY) PARTNER\b", t_nodash): add("Managing Partner (Owner)")

    # C-suite spelled out: CHIEF ... OFFICER
    for m in re.finditer(r"\bCHIEF ([A-Z ]+?) OFFICER\b", t_nodash):
        words = m.group(1).replace(" AND ", " & ").title()
        add(f"Chief {words} Officer")
    # abbreviations
    for tok in re.findall(r"\b[A-Z]{3,4}\b", t_nodash):
        if tok in C_SUITE_ABBR:
            name = HEALTHCARE_ABBR_OVERRIDE.get(tok) if healthcare and tok in HEALTHCARE_ABBR_OVERRIDE else C_SUITE_ABBR[tok]
            add(name)
    # President (but not Vice President)
    t_novp = re.sub(r"\b(VICE|V|EXECUTIVE VICE|SENIOR VICE|ASSISTANT VICE)[ ]?PRESIDENT\b", "", t_nodash)
    if re.search(r"\bPRES(IDENT)?\b", t_novp):
        add("President")

    if roles:
        r0 = roles[0]
        if r0 in ("Founder", "Co-Founder"):
            cls = "founder"
        elif r0 in ("Owner", "Co-Owner", "Business Owner", "Managing Owner", "Proprietor",
                    "Managing Member (Owner)", "Managing Partner (Owner)"):
            cls = "owner"
        else:
            cls = "c_suite"
        # Order: founder/owner first, then CEO before other chiefs, then President
        def rank(r):
            order = ["Founder", "Co-Founder", "Owner", "Co-Owner", "Business Owner", "Managing Owner",
                     "Proprietor", "Managing Member (Owner)", "Managing Partner (Owner)",
                     "Chief Executive Officer", "President"]
            return order.index(r) if r in order else 50
        roles.sort(key=rank)
        return roles[0], cls, "; ".join(roles)

    # Ambiguous: possibly decision-maker but unconfirmed
    if re.search(r"\b(EXECUTIVE DIRECTOR|PRINCIPAL|PARTNER|MEMBER|SHAREHOLDER|STOCKHOLDER|CHAIR(MAN|WOMAN|PERSON)?|"
                 r"EXECUTIVE OFFICER|OFFICER|GOVERNOR|MANAGING DIRECTOR|PROMOTER|BENEFICIAL|"
                 r"PROPRIETORSHIP|HEAD|PROP)\b", t_nodash) and not _NONQUAL_RE.search(t_nodash.replace("MANAGING DIRECTOR", "")):
        return None, "ambiguous", None
    if re.search(r"\bEXECUTIVE DIRECTOR\b|\bMANAGING DIRECTOR\b", t_nodash):
        return None, "ambiguous", None
    if _PROFESSIONAL_RE.match(t_nodash):
        return None, "ambiguous", None  # licensed professional; ownership unconfirmed
    toks = set(t_nodash.replace(" / ", " ").split())
    if toks and toks <= CREDENTIALS:
        return None, "ambiguous", None  # credential only, e.g. 'DDS'
    return None, "nonqualifying", None


# ---------------------------------------------------------------- industries
# (naics prefix, industry, subindustry) - longest prefix wins
NAICS_MAP = [
    ("11", "Agriculture", None), ("21", "Mining & Energy", None), ("22", "Utilities", None),
    ("23", "Commercial construction", None),
    ("236115", "Residential builders", "Single-family construction"), ("236116", "Residential builders", "Multifamily construction"),
    ("236117", "Residential builders", "For-sale builders"), ("236118", "Residential builders", "Residential remodelers"),
    ("2362", "Commercial construction", "Nonresidential building"), ("237", "Commercial construction", "Heavy & civil engineering"),
    ("2381", "General contractors", "Foundation, structure & exterior"), ("238160", "Roofing", None),
    ("23821", "Electrical contractors", None), ("238220", "HVAC", "Plumbing, heating & air-conditioning contractors"),
    ("2383", "General contractors", "Building finishing"), ("2389", "General contractors", "Other specialty trades"),
    ("31", "Manufacturing", None), ("32", "Manufacturing", None), ("33", "Manufacturing", None),
    ("3261", "Plastics manufacturing", None), ("325211", "Plastics manufacturing", "Resin"),
    ("331", "Metal fabrication", "Primary metals"), ("332", "Metal fabrication", "Fabricated metal products"),
    ("332710", "CNC machining", "Machine shops"), ("33271", "Machine shops", None),
    ("333", "Industrial equipment", "Machinery manufacturing"), ("334", "Electronics manufacturing", None),
    ("335", "Electronics manufacturing", "Electrical equipment"), ("3361", "Automotive manufacturing", "Motor vehicles"),
    ("3362", "Automotive manufacturing", "Bodies & trailers"), ("3363", "Automotive manufacturing", "Parts"),
    ("3364", "Aerospace", "Aerospace products & parts"), ("336992", "Defense manufacturing", "Military armored vehicles"),
    ("332992", "Defense manufacturing", "Ammunition"), ("332993", "Defense manufacturing", "Ammunition"),
    ("332994", "Defense manufacturing", "Small arms"), ("332995", "Defense manufacturing", "Ordnance"),
    ("42", "Wholesale distribution", None), ("423810", "Heavy equipment dealerships", "Construction equipment wholesale"),
    ("44", "Retail", None), ("45", "Retail", None), ("4411", "Automotive dealerships", "New & used car dealers"),
    ("4412", "Automotive dealerships", "Other motor vehicle dealers"), ("441", "Automotive dealerships", None),
    ("454110", "E-commerce", None), ("4541", "E-commerce", None),
    ("48", "Transportation", None), ("49", "Logistics", None), ("484", "Transportation", "Trucking"),
    ("4885", "Logistics", "Freight arrangement"), ("493", "Warehousing", None), ("492", "Logistics", "Couriers"),
    ("51", "Technology", "Information"), ("5112", "Software", None), ("513210", "Software", None),
    ("517", "Telecommunications", None), ("518", "IT services", "Data processing & hosting"),
    ("519", "Technology", "Internet publishing & other information"),
    ("52", "Financial services", None), ("53", "Real estate development", None),
    ("531311", "Property management", "Residential"), ("531312", "Property management", "Nonresidential"),
    ("5313", "Property management", None), ("5311", "Real estate development", "Lessors"),
    ("531390", "Real estate development", "Other real estate"), ("532412", "Heavy equipment dealerships", "Equipment rental"),
    ("54", "Professional services", None), ("5411", "Legal services", None), ("5412", "Accounting", None),
    ("54131", "Architecture", None), ("54132", "Architecture", "Landscape architecture"),
    ("54133", "Engineering", None), ("5415", "IT services", "Computer systems design"),
    ("541511", "Software", "Custom programming"), ("541512", "IT services", "Systems design"),
    ("541519", "IT services", None), ("54181", "Professional services", "Advertising agencies"),
    ("54194", "Veterinary practices", None), ("55", "Professional services", "Management of companies"),
    ("56", "Professional services", "Administrative & support"), ("561730", "Landscaping", None),
    ("5616", "Cybersecurity", "Security services"), ("561621", "Cybersecurity", "Security systems"),
    ("5617", "Professional services", "Building services"), ("562", "Professional services", "Waste management"),
    ("61", "Education", None), ("6111", "Private schools", "Elementary & secondary"),
    ("62", "Healthcare organizations", None), ("6211", "Medical practices", "Physician offices"),
    ("6212", "Dental practices", None), ("6213", "Medical practices", "Other health practitioners"),
    ("622", "Healthcare organizations", "Hospitals"), ("623", "Healthcare organizations", "Nursing & residential care"),
    ("624", "Nonprofits", "Social assistance"), ("71", "Hospitality", "Arts, entertainment & recreation"),
    ("721", "Hospitality", "Accommodation"), ("722", "Restaurants", None),
    ("81", "Professional services", "Other services"), ("8111", "Automotive dealerships", "Auto repair & maintenance"),
    ("813", "Nonprofits", None), ("92", "Government", None),
]
NAICS_MAP.sort(key=lambda r: -len(r[0]))


def industry_from_naics(code):
    if not code:
        return None, None
    c = re.sub(r"\D", "", str(code))
    for p, ind, sub in NAICS_MAP:
        if c.startswith(p):
            return ind, sub
    return None, None


# NPPES healthcare taxonomy -> (industry, subindustry); prefix match on taxonomy code
TAXONOMY_MAP = [
    ("1223", "Dental practices", "Dentist"), ("1224", "Dental practices", "Dental"), ("1225", "Dental practices", "Dental"),
    ("1226", "Dental practices", "Dental"), ("124Q", "Dental practices", "Dental hygiene"), ("126800", "Dental practices", "Dental assistant"),
    ("207", "Medical practices", "Allopathic & osteopathic physicians"), ("208", "Medical practices", "Allopathic & osteopathic physicians"),
    ("193", "Medical practices", "Group practice"), ("261Q", "Healthcare organizations", "Clinic/center"),
    ("152W", "Medical practices", "Optometry"), ("111N", "Medical practices", "Chiropractic"),
    ("213E", "Medical practices", "Podiatry"), ("225", "Medical practices", "Physical/occupational therapy"),
    ("101", "Medical practices", "Behavioral health"), ("103", "Medical practices", "Behavioral health"),
    ("104", "Medical practices", "Behavioral health"), ("106", "Medical practices", "Behavioral health"),
    ("363", "Medical practices", "PA / nurse practitioner"), ("364", "Medical practices", "Clinical nurse specialist"),
    ("367", "Medical practices", "Nurse anesthetist / midwife"), ("231H", "Medical practices", "Audiology"),
    ("235", "Medical practices", "Speech-language"), ("133", "Medical practices", "Nutrition"),
    ("171", "Medical practices", "Other providers"), ("174", "Medical practices", "Other providers"),
    ("2", "Healthcare organizations", None),
    ("251", "Healthcare organizations", "Agencies (home health, hospice)"), ("252", "Healthcare organizations", "Agencies"),
    ("253", "Healthcare organizations", "Agencies"), ("261", "Healthcare organizations", "Ambulatory facility"),
    ("273", "Healthcare organizations", "Hospital units"), ("275", "Healthcare organizations", "Hospital units"),
    ("276", "Healthcare organizations", "Hospital units"), ("281", "Healthcare organizations", "Hospitals"),
    ("282", "Healthcare organizations", "Hospitals"), ("283", "Healthcare organizations", "Hospitals"),
    ("284", "Healthcare organizations", "Hospitals"), ("286", "Healthcare organizations", "Hospitals"),
    ("287", "Healthcare organizations", "Hospitals"), ("291", "Healthcare organizations", "Laboratories"),
    ("292", "Healthcare organizations", "Laboratories"), ("293", "Healthcare organizations", "Laboratories"),
    ("302", "Healthcare organizations", "Managed care"), ("305", "Healthcare organizations", "Managed care"),
    ("31", "Healthcare organizations", "Nursing & custodial care facilities"), ("32", "Healthcare organizations", "Residential treatment"),
    ("33", "Healthcare organizations", "Suppliers (DME, pharmacy, prosthetics)"), ("3336", "Healthcare organizations", "Pharmacy"),
    ("34", "Healthcare organizations", "Transportation services"), ("38", "Healthcare organizations", "Respite care"),
    ("17", "Medical practices", "Other providers"), ("1", "Medical practices", "Other providers"),
]
TAXONOMY_MAP.sort(key=lambda r: -len(r[0]))


def industry_from_taxonomy(code):
    if not code:
        return None, None
    for p, ind, sub in TAXONOMY_MAP:
        if str(code).startswith(p):
            return ind, sub
    return "Healthcare organizations", None


# SEC Form D industry group -> industry
SEC_INDUSTRY_MAP = {
    "Agriculture": ("Agriculture", None), "Airlines and Airports": ("Transportation", "Airlines & airports"),
    "Biotechnology": ("Healthcare organizations", "Biotechnology"), "Business Services": ("Professional services", "Business services"),
    "Coal Mining": ("Mining & Energy", "Coal"), "Commercial": ("Real estate development", "Commercial real estate"),
    "Commercial Banking": ("Financial services", "Banking"), "Computers": ("Technology", "Computers"),
    "Construction": ("Commercial construction", None), "Electric Utilities": ("Utilities", "Electric"),
    "Energy Conservation": ("Mining & Energy", "Energy conservation"), "Environmental Services": ("Professional services", "Environmental services"),
    "Health Insurance": ("Financial services", "Health insurance"), "Hospitals and Physicians": ("Medical practices", "Hospitals & physicians"),
    "Insurance": ("Financial services", "Insurance"), "Investing": ("Financial services", "Investing"),
    "Investment Banking": ("Financial services", "Investment banking"), "Lodging and Conventions": ("Hospitality", "Lodging"),
    "Manufacturing": ("Manufacturing", None), "Oil and Gas": ("Mining & Energy", "Oil & gas"),
    "Other": (None, None), "Other Banking and Financial Services": ("Financial services", None),
    "Other Energy": ("Mining & Energy", None), "Other Health Care": ("Healthcare organizations", None),
    "Other Real Estate": ("Real estate development", None), "Other Technology": ("Technology", None),
    "Other Travel": ("Hospitality", "Travel"), "Pharmaceuticals": ("Healthcare organizations", "Pharmaceuticals"),
    "Pooled Investment Fund": ("Financial services", "Pooled investment fund"), "REITS and Finance": ("Real estate development", "REITs"),
    "Residential": ("Residential builders", "Residential real estate"), "Restaurants": ("Restaurants", None),
    "Retailing": ("Retail", None), "Telecommunications": ("Telecommunications", None),
    "Tourism and Travel Services": ("Hospitality", "Travel services"), "Travel": ("Hospitality", "Travel"),
    "Lodging": ("Hospitality", "Lodging"), "Other Utilities": ("Utilities", None),
}

# Company-name keyword inference (low confidence). First match wins; order matters.
NAME_KEYWORDS = [
    (r"\bDENTAL\b|\bDENTISTRY\b|\bORTHODONT|\bENDODONT|\bPERIODONT|\bORAL SURGERY\b|\bD\.?D\.?S\.?\b|\bD\.?M\.?D\.?\b", "Dental practices", None),
    (r"\bVETERINAR|\bANIMAL HOSPITAL\b|\bANIMAL CLINIC\b|\bPET HOSPITAL\b", "Veterinary practices", None),
    (r"\bMEDICAL\b|\bPHYSICIAN|\bPEDIATRIC|\bCARDIOLOG|\bDERMATOLOG|\bORTHOPED|\bRADIOLOG|\bM\.?D\.?,? P\.?C\.?\b|\bFAMILY PRACTICE\b|\bHEALTH CENTER\b|\bCHIROPRACT|\bPHYSICAL THERAPY\b|\bOPTOMETR", "Medical practices", None),
    (r"\bHOSPITAL\b|\bHEALTHCARE\b|\bHEALTH CARE\b|\bNURSING HOME\b|\bHOME CARE\b|\bPHARMACY\b|\bASSISTED LIVING\b", "Healthcare organizations", None),
    (r"\bARCHITECT", "Architecture", None),
    (r"\bENGINEERING\b|\bENGINEERS\b", "Engineering", None),
    (r"\bPLUMBING\b|\bPLUMBERS?\b", "Plumbing", None),
    (r"\bHVAC\b|\bHEATING\b|\bAIR CONDITIONING\b|\bREFRIGERATION\b", "HVAC", None),
    (r"\bELECTRICAL CONTRACT|\bELECTRICAL SERVICES?\b|\bELECTRICAL CORP|\bELECTRICAL INC|\bELECTRICIANS?\b", "Electrical contractors", None),
    (r"\bROOFING\b|\bROOFERS?\b", "Roofing", None),
    (r"\bLANDSCAP|\bLAWN\b|\bTREE SERVICE|\bTREE EXPERTS\b|\bGARDENING\b", "Landscaping", None),
    (r"\bMACHINE SHOP\b|\bMACHINING\b|\bMACHINE WORKS\b|\bCNC\b|\bPRECISION MACHINE", "Machine shops", None),
    (r"\bFABRICAT|\bWELDING\b|\bSHEET METAL\b|\bIRON WORKS\b|\bSTEEL\b|\bMETAL WORKS\b|\bMETALS?\b", "Metal fabrication", None),
    (r"\bPLASTICS?\b|\bPOLYMER", "Plastics manufacturing", None),
    (r"\bAEROSPACE\b|\bAVIONICS\b", "Aerospace", None),
    (r"\bDEFENSE (CONTRACT|SYSTEMS|TECHNOLOG|SOLUTIONS|INDUSTR|PRODUCTS|ELECTRONICS|CORP|INC|LLC)|\bMUNITIONS\b|\bARMAMENT|\bFIREARMS? MANUFACT", "Defense manufacturing", None),
    (r"\bSEMICONDUCTOR|\bCIRCUIT BOARDS?\b|\bPRINTED CIRCUITS?\b|\bELECTRONICS? (MANUFACT|MFG|CORP|INC|INDUSTR|COMPONENTS|ASSEMBL)", "Electronics manufacturing", None),
    (r"\bMANUFACTURING\b|\bMFG\b|\bMANUFACTURERS?\b", "Manufacturing", None),
    (r"\bAUTO SALES\b|\bMOTOR CARS?\b|\bAUTOMOTIVE GROUP\b|\bCHEVROLET\b|\bTOYOTA\b|\bHONDA\b|\bNISSAN\b|\bHYUNDAI\b|\bSUBARU\b|\bCHRYSLER\b|\bJEEP\b|\bKIA\b|\bMAZDA\b|\bVOLKSWAGEN\b|\bBUICK\b|\bCADILLAC\b|\bLEXUS\b|\bAUTO MALL\b|\bCAR DEALER", "Automotive dealerships", None),
    (r"\bAUTO REPAIR\b|\bAUTO BODY\b|\bCOLLISION\b|\bAUTOMOTIVE\b|\bTIRES?\b", "Automotive dealerships", "Auto repair & service"),
    (r"\bEQUIPMENT SALES\b|\bTRACTOR\b|\bHEAVY EQUIPMENT\b|\bEQUIPMENT RENTAL", "Heavy equipment dealerships", None),
    (r"\bPROPERTY MANAGEMENT\b|\bPROPERTIES MANAGEMENT\b", "Property management", None),
    (r"\bHOME BUILDERS?\b|\bHOMEBUILD|\bCUSTOM HOMES\b|\bREMODEL", "Residential builders", None),
    (r"\bGENERAL CONTRACT|\bCONTRACTING\b|\bCONTRACTORS?\b", "General contractors", None),
    (r"\bCONSTRUCTION\b|\bBUILDERS\b", "Commercial construction", None),
    (r"\bREALTY\b|\bREAL ESTATE\b|\bDEVELOPMENT\b|\bDEVELOPERS?\b|\bPROPERTIES\b", "Real estate development", None),
    (r"\bCYBER", "Cybersecurity", None),
    (r"\bSAAS\b", "SaaS", None),
    (r"\bSOFTWARE\b|\bAPPS?\b|\bLABS\b", "Software", None),
    (r"\bIT SERVICES\b|\bIT SOLUTIONS\b|\bCOMPUTERS?\b|\bNETWORKS?\b|\bMANAGED SERVICES\b|\bDATA SYSTEMS\b", "IT services", None),
    (r"\bTELECOM|\bCOMMUNICATIONS\b|\bWIRELESS\b|\bFIBER\b", "Telecommunications", None),
    (r"\bTECHNOLOG|\bTECH\b|\bDIGITAL\b|\bINTERACTIVE\b|\bAI\b", "Technology", None),
    (r"\bLOGISTICS\b|\bFREIGHT\b|\bSHIPPING\b|\bCOURIER", "Logistics", None),
    (r"\bTRUCKING\b|\bTRANSPORTATION\b|\bTRANSPORT\b|\bHAULING\b|\bMOVERS\b|\bMOVING\b|\bCARTING\b", "Transportation", None),
    (r"\bWAREHOUS|\bSTORAGE\b|\bFULFILLMENT\b", "Warehousing", None),
    (r"\bWHOLESALE|\bDISTRIBUTORS?\b|\bDISTRIBUTION\b|\bSUPPLY\b|\bSUPPLIES\b|\bIMPORTS?\b|\bEXPORTS?\b|\bTRADING\b", "Wholesale distribution", None),
    (r"\bRESTAURANT|\bPIZZ|\bDINER\b|\bCAFE\b|\bGRILL\b|\bBAKERY\b|\bDELI\b|\bSUSHI\b|\bKITCHEN\b|\bTAVERN\b|\bBISTRO\b|\bTAQUERIA\b|\bBURGER|\bCATERING\b|\bBAR\b|\bPUB\b", "Restaurants", None),
    (r"\bHOTEL\b|\bMOTEL\b|\bRESORT\b|\bINN\b|\bHOSPITALITY\b|\bLODGING\b|\bBED AND BREAKFAST\b", "Hospitality", None),
    (r"\bLAW OFFICES?\b|\bLAW FIRM\b|\bLAW GROUP\b|\bATTORNEYS?\b|\bLEGAL\b|\bESQ\b|\bLAW\b", "Legal services", None),
    (r"\bC\.?P\.?A\.?S?\b|\bACCOUNTING\b|\bACCOUNTANTS?\b|\bTAX SERVICES?\b|\bBOOKKEEPING\b|\bTAX PREP", "Accounting", None),
    (r"\bMONTESSORI\b|\bPREPARATORY\b|\bDAY SCHOOL\b|\bPRIVATE SCHOOL\b|\bCHRISTIAN SCHOOL\b", "Private schools", None),
    (r"\bSCHOOL\b|\bACADEMY\b|\bLEARNING\b|\bEDUCATION|\bTUTORING\b|\bINSTITUTE\b", "Education", None),
    (r"\bE-?COMMERCE\b|\bONLINE STORE\b|\bONLINE SHOP\b", "E-commerce", None),
    (r"\bSTORES?\b|\bBOUTIQUE\b|\bSHOP\b|\bMARKET\b|\bOUTLET\b|\bJEWEL|\bFURNITURE\b|\bLIQUOR|\bWINE & SPIRITS\b|\bPHARMACY\b|\bGROCERY\b", "Retail", None),
    (r"\bFOUNDATION\b|\bCHURCH\b|\bMINISTR|\bCHARIT|\bASSOCIATION\b|\bSOCIETY\b|\bTEMPLE\b|\bCONGREGATION\b", "Nonprofits", None),
    (r"\bSALONS?\b|\bBARBER|\bHAIR\b|\bNAILS?\b|\bDAY SPA\b|\bMED SPA\b|\bTANNING\b|\bMASSAGE\b|\bBEAUTY\b|\bLASH|\bBROWS?\b|\bWAXING\b|\bTATTOO", "Personal care services", None),
    (r"\bCONSULTING\b|\bCONSULTANTS\b|\bADVISORS\b|\bADVISORY\b|\bMARKETING\b|\bAGENCY\b|\bSTAFFING\b|\bSERVICES\b", "Professional services", None),
]
_NAME_RE = [(re.compile(p), i, s) for p, i, s in NAME_KEYWORDS]


def industry_from_name(name):
    if not name:
        return None, None
    n = str(name).upper()
    for rx, ind, sub in _NAME_RE:
        if rx.search(n):
            return ind, sub
    return None, None


def domain_from_url(url):
    if not url:
        return None
    u = str(url).strip().lower()
    u = re.sub(r"^[a-z]+://", "", u).split("/")[0].split("?")[0].split(":")[0]
    if u.startswith("www."):
        u = u[4:]
    if "." not in u or " " in u or len(u) < 4:
        return None
    if u in ("facebook.com", "instagram.com", "linkedin.com", "yelp.com", "twitter.com", "x.com", "google.com",
             "sites.google.com", "business.site", "linktr.ee", "youtube.com", "tiktok.com", "wixsite.com"):
        return None
    return u


def email_domain(email):
    if not email or "@" not in str(email):
        return None
    return str(email).strip().lower().split("@")[-1]


def is_business_email(email):
    d = email_domain(email)
    return bool(d) and d not in FREEMAIL and "." in d


US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
    "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA",
    "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC", "PR", "GU", "VI", "AS", "MP",
}


def name_case(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    if s.isupper() or s.islower():
        s = " ".join(w.capitalize() if not re.match(r"^(II|III|IV|JR|SR)$", w.upper()) else w.upper() for w in s.split())
        s = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), s)
        s = re.sub(r"\bO'([a-z])", lambda m: "O'" + m.group(1).upper(), s)
    return s


ORG_NAME_RE = re.compile(r"\b(LLC|L\.?L\.?C|INC|CORP|CORPORATION|LTD|L\.?P|LLP|FUND|TRUST|CAPITAL|PARTNERS|HOLDINGS|GP|"
                         r"MANAGEMENT|COMPANY|ASSOCIATES|GROUP|BANK|VENTURES|ADVISORS|INVESTMENTS|PROPERTIES|ESTATE OF|N/A)\b", re.I)
ORG_NAME_SQL = r"(?i)\b(LLC|L\.?L\.?C|INC|CORP|CORPORATION|LTD|L\.?P|LLP|FUND|TRUST|CAPITAL|PARTNERS|HOLDINGS|GP|MANAGEMENT|COMPANY|ASSOCIATES|GROUP|BANK|VENTURES|ADVISORS|INVESTMENTS|PROPERTIES|ESTATE OF)\b"


# UK SIC 2007 (5-digit) -> (industry, subindustry); longest prefix wins
UK_SIC_MAP = [
    ("01", "Agriculture", None), ("02", "Agriculture", None), ("03", "Agriculture", None),
    ("05", "Mining & Energy", None), ("06", "Mining & Energy", None), ("07", "Mining & Energy", None),
    ("08", "Mining & Energy", None), ("09", "Mining & Energy", None),
    ("1", "Manufacturing", None), ("2", "Manufacturing", None), ("30", "Manufacturing", None), ("31", "Manufacturing", None),
    ("32", "Manufacturing", None), ("33", "Industrial equipment", "Repair & installation of machinery"),
    ("222", "Plastics manufacturing", None), ("24", "Metal fabrication", "Basic metals"), ("25", "Metal fabrication", "Fabricated metal products"),
    ("2562", "Machine shops", "Machining"), ("254", "Defense manufacturing", "Weapons & ammunition"),
    ("26", "Electronics manufacturing", None), ("27", "Electronics manufacturing", "Electrical equipment"),
    ("28", "Industrial equipment", "Machinery manufacturing"), ("29", "Automotive manufacturing", None),
    ("303", "Aerospace", None), ("304", "Defense manufacturing", "Military fighting vehicles"),
    ("35", "Utilities", None), ("36", "Utilities", None), ("37", "Utilities", None), ("38", "Professional services", "Waste management"),
    ("39", "Professional services", "Remediation"),
    ("411", "Real estate development", "Development of building projects"), ("412", "Commercial construction", "Construction of buildings"),
    ("42", "Commercial construction", "Civil engineering"), ("43", "General contractors", "Specialised construction"),
    ("4321", "Electrical contractors", None), ("4322", "HVAC", "Plumbing, heat & air-conditioning installation"),
    ("4391", "Roofing", None),
    ("45", "Automotive dealerships", "Motor trade"), ("452", "Automotive dealerships", "Maintenance & repair"),
    ("46", "Wholesale distribution", None), ("4663", "Heavy equipment dealerships", "Mining/construction machinery wholesale"),
    ("47", "Retail", None), ("4791", "E-commerce", "Retail via mail order or internet"),
    ("49", "Transportation", None), ("50", "Transportation", "Water transport"), ("51", "Transportation", "Air transport"),
    ("521", "Warehousing", None), ("522", "Logistics", "Support activities for transportation"),
    ("53", "Logistics", "Postal & courier"), ("55", "Hospitality", "Accommodation"), ("56", "Restaurants", None),
    ("58", "Technology", "Publishing"), ("582", "Software", "Software publishing"), ("59", "Technology", "Media production"),
    ("60", "Technology", "Broadcasting"), ("61", "Telecommunications", None), ("62", "IT services", None),
    ("62011", "Software", "Ready-made interactive leisure software"), ("62012", "Software", "Business & domestic software development"),
    ("63", "IT services", "Information services"), ("64", "Financial services", None), ("65", "Financial services", "Insurance"),
    ("66", "Financial services", None), ("68", "Real estate development", None), ("6832", "Property management", None),
    ("691", "Legal services", None), ("692", "Accounting", None), ("70", "Professional services", "Management consultancy"),
    ("7111", "Architecture", None), ("7112", "Engineering", None), ("712", "Engineering", "Technical testing"),
    ("72", "Professional services", "Research & development"), ("73", "Professional services", "Advertising & market research"),
    ("74", "Professional services", None), ("75", "Veterinary practices", None), ("77", "Professional services", "Rental & leasing"),
    ("7732", "Heavy equipment dealerships", "Construction machinery rental"), ("78", "Professional services", "Employment activities"),
    ("79", "Hospitality", "Travel agency"), ("80", "Cybersecurity", "Security & investigation"), ("81", "Professional services", "Building services"),
    ("813", "Landscaping", None), ("82", "Professional services", "Office administrative & support"), ("84", "Government", None),
    ("85", "Education", None), ("851", "Private schools", "Pre-primary"), ("852", "Private schools", "Primary"),
    ("853", "Private schools", "Secondary"), ("86", "Healthcare organizations", None), ("8621", "Medical practices", "General medical practice"),
    ("8622", "Medical practices", "Specialist medical practice"), ("8623", "Dental practices", None), ("87", "Healthcare organizations", "Residential care"),
    ("88", "Nonprofits", "Social work"), ("90", "Hospitality", "Arts & entertainment"), ("91", "Nonprofits", "Libraries & museums"),
    ("92", "Hospitality", "Gambling"), ("93", "Hospitality", "Sports & recreation"), ("94", "Nonprofits", "Membership organisations"),
    ("95", "Professional services", "Repair"), ("96", "Professional services", "Personal services"),
    ("99999", None, "Dormant company"), ("74990", None, "Non-trading company"),
]
UK_SIC_MAP.sort(key=lambda r: -len(r[0]))


def industry_from_uk_sic(code):
    if not code:
        return None, None
    c = str(code).strip()[:5]
    for p, ind, sub in UK_SIC_MAP:
        if c.startswith(p):
            return ind, sub
    return None, None


# US SIC (1987) -> (industry, subindustry); longest prefix wins. Used for SEC EDGAR issuers.
US_SIC_MAP = [
    ("01", "Agriculture", None), ("02", "Agriculture", None), ("07", "Agriculture", "Agricultural services"),
    ("08", "Agriculture", "Forestry"), ("09", "Agriculture", "Fishing"), ("10", "Mining & Energy", "Metal mining"),
    ("12", "Mining & Energy", "Coal"), ("13", "Mining & Energy", "Oil & gas"), ("14", "Mining & Energy", "Nonmetallic minerals"),
    ("15", "Commercial construction", None), ("152", "Residential builders", None), ("153", "Residential builders", "Operative builders"),
    ("16", "Commercial construction", "Heavy & civil engineering"), ("17", "General contractors", None),
    ("1711", "HVAC", "Plumbing, heating & air-conditioning"), ("1731", "Electrical contractors", None), ("1761", "Roofing", None),
    ("20", "Manufacturing", "Food & beverage"), ("21", "Manufacturing", "Tobacco"), ("22", "Manufacturing", "Textiles"),
    ("23", "Manufacturing", "Apparel"), ("24", "Manufacturing", "Lumber & wood"), ("25", "Manufacturing", "Furniture"),
    ("26", "Manufacturing", "Paper"), ("27", "Manufacturing", "Printing & publishing"), ("28", "Manufacturing", "Chemicals"),
    ("283", "Healthcare organizations", "Pharmaceuticals"), ("2836", "Healthcare organizations", "Biotechnology"),
    ("29", "Mining & Energy", "Petroleum refining"), ("30", "Plastics manufacturing", "Rubber & plastics"),
    ("31", "Manufacturing", "Leather"), ("32", "Manufacturing", "Stone, clay & glass"), ("33", "Metal fabrication", "Primary metals"),
    ("34", "Metal fabrication", "Fabricated metal products"), ("348", "Defense manufacturing", "Ordnance & accessories"),
    ("35", "Industrial equipment", "Industrial machinery"), ("357", "Technology", "Computer & office equipment"),
    ("36", "Electronics manufacturing", None), ("37", "Automotive manufacturing", "Transportation equipment"),
    ("372", "Aerospace", "Aircraft & parts"), ("376", "Aerospace", "Guided missiles & space vehicles"),
    ("38", "Manufacturing", "Instruments"), ("384", "Healthcare organizations", "Medical devices"), ("39", "Manufacturing", "Miscellaneous"),
    ("40", "Transportation", "Railroads"), ("41", "Transportation", "Passenger transit"), ("42", "Transportation", "Trucking & warehousing"),
    ("4213", "Transportation", "Trucking"), ("422", "Warehousing", None), ("44", "Transportation", "Water transportation"),
    ("45", "Transportation", "Air transportation"), ("46", "Mining & Energy", "Pipelines"), ("47", "Logistics", "Transportation services"),
    ("48", "Telecommunications", None), ("49", "Utilities", None), ("50", "Wholesale distribution", "Durable goods"),
    ("51", "Wholesale distribution", "Nondurable goods"), ("52", "Retail", "Building materials"), ("53", "Retail", "General merchandise"),
    ("54", "Retail", "Food stores"), ("55", "Automotive dealerships", None), ("56", "Retail", "Apparel"), ("57", "Retail", "Home furnishings"),
    ("58", "Restaurants", None), ("59", "Retail", None), ("5961", "E-commerce", "Catalog & mail-order"), ("60", "Financial services", "Banking"),
    ("61", "Financial services", "Credit institutions"), ("62", "Financial services", "Securities & commodities"),
    ("63", "Financial services", "Insurance carriers"), ("64", "Financial services", "Insurance agents & brokers"),
    ("65", "Real estate development", None), ("6531", "Property management", "Real estate agents & managers"),
    ("67", "Financial services", "Holding & investment offices"), ("6798", "Real estate development", "REITs"),
    ("70", "Hospitality", "Lodging"), ("72", "Personal care services", None), ("73", "Professional services", "Business services"),
    ("737", "Software", "Computer programming & data processing"), ("7372", "Software", "Prepackaged software"),
    ("7373", "IT services", "Computer integrated systems design"), ("7374", "IT services", "Data processing & hosting"),
    ("75", "Automotive dealerships", "Auto repair & services"), ("78", "Hospitality", "Motion pictures"),
    ("79", "Hospitality", "Amusement & recreation"), ("80", "Healthcare organizations", None), ("801", "Medical practices", "Physician offices"),
    ("802", "Dental practices", None), ("806", "Healthcare organizations", "Hospitals"), ("807", "Healthcare organizations", "Medical laboratories"),
    ("81", "Legal services", None), ("82", "Education", None), ("83", "Nonprofits", "Social services"), ("86", "Nonprofits", "Membership organizations"),
    ("87", "Professional services", "Engineering, accounting, research & management"), ("871", "Engineering", None),
    ("872", "Accounting", None), ("873", "Professional services", "Research & testing"), ("874", "Professional services", "Management consulting"),
    ("91", "Government", None), ("99", None, None),
]
US_SIC_MAP.sort(key=lambda r: -len(r[0]))


def industry_from_us_sic(code):
    c = "".join(ch for ch in str(code or "") if ch.isdigit())
    for p, i, s in US_SIC_MAP:
        if c.startswith(p):
            return i, s
    return None, None


# IRS NTEE (National Taxonomy of Exempt Entities) -> (industry, subindustry); longest prefix wins.
NTEE_MAP = [
    ("A", "Nonprofits", "Arts, culture & humanities"), ("B", "Education", None), ("B2", "Private schools", "Elementary & secondary"),
    ("B4", "Education", "Higher education"), ("B5", "Education", "Graduate & professional schools"), ("B6", "Education", "Adult education"),
    ("B7", "Education", "Libraries"), ("B9", "Education", "Educational services"), ("C", "Nonprofits", "Environment"),
    ("D", "Nonprofits", "Animal-related"), ("D4", "Veterinary practices", "Veterinary services (nonprofit)"),
    ("E", "Healthcare organizations", None), ("E2", "Healthcare organizations", "Hospitals"), ("E3", "Medical practices", "Ambulatory & primary care"),
    ("E32", "Medical practices", "Community clinics"), ("E4", "Healthcare organizations", "Reproductive health"),
    ("E5", "Healthcare organizations", "Rehabilitative care"), ("E6", "Healthcare organizations", "Health support services"),
    ("E7", "Healthcare organizations", "Public health"), ("E8", "Healthcare organizations", "Health (general)"),
    ("E9", "Healthcare organizations", "Nursing facilities"), ("E91", "Healthcare organizations", "Nursing facilities"),
    ("F", "Healthcare organizations", "Behavioral health"), ("G", "Healthcare organizations", "Disease-specific organizations"),
    ("H", "Healthcare organizations", "Medical research"), ("I", "Nonprofits", "Crime & legal"), ("J", "Nonprofits", "Employment"),
    ("K", "Nonprofits", "Food, agriculture & nutrition"), ("L", "Nonprofits", "Housing & shelter"), ("M", "Nonprofits", "Public safety"),
    ("N", "Nonprofits", "Recreation & sports"), ("O", "Nonprofits", "Youth development"), ("P", "Nonprofits", "Human services"),
    ("P7", "Healthcare organizations", "Residential care & adult day programs"), ("Q", "Nonprofits", "International affairs"),
    ("R", "Nonprofits", "Civil rights & advocacy"), ("S", "Nonprofits", "Community improvement"),
    ("S41", "Nonprofits", "Chambers of commerce & business leagues"), ("S4", "Nonprofits", "Business & industry associations"),
    ("T", "Nonprofits", "Philanthropy & grantmaking"), ("U", "Nonprofits", "Science & technology"), ("V", "Nonprofits", "Social science"),
    ("W", "Nonprofits", "Public & societal benefit"), ("X", "Nonprofits", "Religion-related"), ("Y", "Nonprofits", "Mutual & membership benefit"),
    ("Y4", "Nonprofits", "Fraternal societies"), ("Z", "Nonprofits", None),
]
NTEE_MAP.sort(key=lambda r: -len(r[0]))


def industry_from_ntee(code):
    c = str(code or "").upper().strip()
    for p, i, s in NTEE_MAP:
        if c.startswith(p):
            return i, s
    return None, None
