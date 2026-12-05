#!/usr/bin/env python3
"""Overture Maps Places -> US business locations (company-only) + international count.

Streams each release file: download (resumable) -> extract US business places ->
write processed part -> delete raw file (re-fetchable; sha256 + URL kept in manifest).
Non-business features (parks, landmarks, natural features, ATMs, public services)
are dropped. Per-row source license (CDLA-Permissive-2.0 / CC0 / Apache-2.0) retained.
"""
import json, re, subprocess, sys
from pipeline_common import *
sys.path.insert(0, str(ROOT / "scripts"))
from fetch import fetch

RELEASE = "2026-11-18.0"
BASE = "https://overturemaps-us-west-2.s3.amazonaws.com/"
SRC = "overture_places"

EXCLUDE = re.compile(r"park|beach|landmark|historic|monument|geographic|land_feature|natural|atm\b|^atm|bus_stop|bus_station|"
                     r"public_toilet|structure|bridge|lake|mountain|trail|playground|cemetery|government|post_office|"
                     r"police|fire_station|public_service|embassy|courthouse|city_hall|library|airport|train_station|"
                     r"parking|campground|forest|river|island|neighborhood|city|town|village|county|state_|region", re.I)
RULES = [
    (r"dental|dentist|orthodont", "Dental practices", None), (r"veterinar|animal_hospital|animal_clinic", "Veterinary practices", None),
    (r"hospital", "Healthcare organizations", "Hospitals"), (r"pharmacy|drugstore", "Healthcare organizations", "Pharmacy"),
    (r"doctor|physician|medical|clinic|health_care|chiropract|optometr|physical_therap|mental_health|diagnostic|urgent_care", "Medical practices", None),
    (r"nursing_home|assisted_living|home_health|senior_care", "Healthcare organizations", "Long-term care"),
    (r"plumb", "Plumbing", None), (r"hvac|heating|air_condition", "HVAC", None), (r"electrician|electrical_contractor", "Electrical contractors", None),
    (r"roofing|roofer", "Roofing", None), (r"landscap|lawn|gardener|tree_service|arborist", "Landscaping", None),
    (r"home_builder|homebuilder|home_developer", "Residential builders", None), (r"general_contractor|construction|contractor|remodel|building_or_construction", "General contractors", None),
    (r"architect", "Architecture", None), (r"engineer", "Engineering", None), (r"property_management", "Property management", None),
    (r"real_estate_develop", "Real estate development", None), (r"real_estate", "Real estate services", None),
    (r"car_dealer|auto_dealer|motorcycle_dealer|rv_dealer|truck_dealer|boat_dealer", "Automotive dealerships", None),
    (r"heavy_equipment|construction_equipment|farm_equipment|tractor", "Heavy equipment dealerships", None),
    (r"auto|car_wash|tire|body_shop|mechanic", "Automotive dealerships", "Auto repair & service"),
    (r"machine_shop|machining", "Machine shops", None), (r"metal_fabricat|welding|sheet_metal|steel", "Metal fabrication", None),
    (r"plastic", "Plastics manufacturing", None), (r"aerospace|aircraft_manufact", "Aerospace", None),
    (r"electronics_manufact|semiconductor", "Electronics manufacturing", None), (r"manufactur|factory|industrial", "Manufacturing", None),
    (r"software|app_develop|web_design|it_service|computer|information_technology|data_center|internet_service", "IT services", None),
    (r"cyber|security_system", "Cybersecurity", None), (r"telecom|mobile_phone_store|cable", "Telecommunications", None),
    (r"freight|logistic|shipping|courier|delivery|moving", "Logistics", None), (r"truck|transport|limo|taxi|bus_service", "Transportation", None),
    (r"warehouse|storage", "Warehousing", None), (r"wholesale|distributor|supplier", "Wholesale distribution", None),
    (r"restaurant|eatery|cafe|coffee|bakery|bar\b|_bar|pub|brewery|food_truck|pizza|diner|caterer|food_court", "Restaurants", None),
    (r"hotel|motel|resort|lodging|bed_and_breakfast|hostel|inn\b|accommodation", "Hospitality", None),
    (r"attorney|law_firm|lawyer|legal", "Legal services", None), (r"accountant|accounting|tax_|bookkeep", "Accounting", None),
    (r"private_school|preschool|montessori", "Private schools", None), (r"school|education|college|university|tutor|academy|training", "Education", None),
    (r"place_of_worship|church|temple|mosque|synagogue|nonprofit|charity|social_or_community|community_center|religious", "Nonprofits", None),
    (r"bank|credit_union|financial|insurance|investment|mortgage|loan", "Financial services", None),
    (r"beauty|salon|spa|barber|nail|fitness|gym|yoga|massage|tattoo|personal", "Personal & consumer services", None),
    (r"marketing|advertising|consult|professional_service|business_office|corporate|staffing|employment|printing|event", "Professional services", None),
    (r"e-?commerce|online_shop", "E-commerce", None), (r"store|shop|retail|boutique|market|outlet|dealer", "Retail", None),
    (r"home_service|cleaning|pest|handyman|locksmith|painting|flooring|carpet|pool|movers|appliance_repair", "Home services", None),
    (r"entertainment|recreation|sport|amusement|cinema|theater|museum|venue|golf|bowling", "Hospitality", "Arts, entertainment & recreation"),
    (r"farm|agricultur|ranch|vineyard", "Agriculture", None),
]
RULES_RE = [(re.compile(p), i, s) for p, i, s in RULES]


def classify(key):
    if key is None:
        return None, None
    if EXCLUDE.search(key):
        return "__EXCLUDE__", None
    for rx, ind, sub in RULES_RE:
        if rx.search(key):
            return ind, (sub or key.split(">")[-1].replace("_", " "))
    return None, key.split(">")[-1].replace("_", " ")


def main():
    files = [l.strip() for l in open(ROOT / "scripts/overture_files.txt") if l.strip()]
    parts = ROOT / "processed-data" / SRC / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    con = connect(threads=3, mem="4GB")
    stats_path = ROOT / "logs" / "overture_stats.jsonl"
    for i, key in enumerate(files):
        out = parts / f"part_{i:03d}.parquet"
        if out.exists():
            continue
        path = fetch(SRC, BASE + key, name=f"part_{i:03d}.parquet")
        if not path:
            continue
        keys = [r[0] for r in con.execute(f"SELECT DISTINCT array_to_string(taxonomy.hierarchy, '>') FROM read_parquet('{path}')").fetchall()]
        register_lookup(con, "ov_map", keys, classify)
        con.execute(f"""COPY (
          SELECT {project(COMPANY_COLUMNS, {
              "company_id": "hid('ovr:' || p.id)", "company_name": "p.names.primary", "legal_company_name": None,
              "dba_name": None, "parent_company": "p.brand.names.primary",
              "company_website": "p.websites[1]", "company_domain": "clean_domain(p.websites[1])",
              "company_email": "CASE WHEN email_dom(p.emails[1]) NOT IN (SELECT domain FROM freemail) THEN clean_email(p.emails[1]) END",
              "business_telephone": "phone10(p.phones[1])", "industry": "m.industry", "subindustry": "m.subindustry",
              "industry_basis": "'overture_taxonomy:' || coalesce(p.taxonomy.primary, '')",
              "hq_city": "proper(p.addresses[1].locality)", "hq_state": "nullif(split_part(p.addresses[1].region, '-', 2), '')",
              "hq_zip": "zip5(p.addresses[1].postcode)", "country": "p.addresses[1].country",
              "business_address": "proper(p.addresses[1].freeform)", "entity_type": "'place:' || coalesce(p.basic_category,'')",
              "status": "coalesce(p.operating_status, 'unknown') || ' | confidence ' || round(p.confidence, 2)",
              "source_provider": "'Overture Maps Foundation (' || coalesce(p.sources[1].dataset,'') || ')'", "source_id": f"'{SRC}'",
              "source_record_id": "p.id", "source_url": f"'s3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/'",
              "source_publication_date": "DATE '2026-11-18'", "date_acquired": f"DATE '{TODAY}'",
              "licensing_restrictions": "coalesce(p.sources[1].license, 'CDLA-Permissive-2.0') || '; attribution: Overture Maps Foundation'",
              "last_updated": "try_cast(p.sources[1].update_time AS TIMESTAMP)::DATE"})}
          FROM read_parquet('{path}') p LEFT JOIN ov_map m ON m.key = array_to_string(p.taxonomy.hierarchy, '>')
          WHERE p.addresses[1].country = 'US' AND p.confidence >= 0.5 AND coalesce(p.operating_status,'open') <> 'permanently_closed'
            AND coalesce(m.industry,'') <> '__EXCLUDE__' AND p.names.primary IS NOT NULL
        ) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)""")
        st = con.execute(f"""SELECT count(*) total, count(*) FILTER (WHERE addresses[1].country='US') us,
                              count(*) FILTER (WHERE addresses[1].country<>'US') intl FROM read_parquet('{path}')""").fetchone()
        kept = con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0]
        with open(stats_path, "a") as f:
            f.write(json.dumps({"part": i, "total": st[0], "us": st[1], "international": st[2], "us_business_kept": kept}) + "\n")
        log_processing(out, kept, {"raw_total": st[0], "raw_us": st[1]})
        Path(path).unlink()
    print("OVERTURE_DONE")


if __name__ == "__main__":
    main()
