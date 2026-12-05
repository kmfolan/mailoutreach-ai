#!/usr/bin/env python3
"""NYC HPD Local Law 44 development teams (data.cityofnewyork.us 6anw-twe4) -> companies + principals.

Each housing project that receives City financial assistance must report its developer (borrower legal entity),
general contractor and subcontractors, and each entity's "Principal Owners" and "Principal Officers".
  individualrole Owner / Both / Owner and Officer  -> OWNER (HPD lists the person as a principal owner)
  individualrole Officer -> HPD's officer equivalence (CEO/CFO/COO) if given, else the actual title, via the shared
                            title rules; an officer with no title -> ambiguous
Individuals' addresses were not downloaded for use: company location comes from the entity's own row.
The project date is in another table, so currency is unknown; the latest project per person+company is kept.
NYC Open Data terms of use (free reuse).
"""
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL

SRC = "nyc_ll44_development_team"
US = ",".join(f"'{x}'" for x in "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split())
CA = ",".join(f"'{x}'" for x in "PQ QC ON BC AB MB SK NS NB NL PE".split())
NAMES = {"ALABAMA":"AL","ALASKA":"AK","ARIZONA":"AZ","ARKANSAS":"AR","CALIFORNIA":"CA","COLORADO":"CO","CONNECTICUT":"CT","DELAWARE":"DE",
  "DISTRICT OF COLUMBIA":"DC","FLORIDA":"FL","GEORGIA":"GA","HAWAII":"HI","IDAHO":"ID","ILLINOIS":"IL","INDIANA":"IN","IOWA":"IA","KANSAS":"KS",
  "KENTUCKY":"KY","LOUISIANA":"LA","MAINE":"ME","MARYLAND":"MD","MASSACHUSETTS":"MA","MICHIGAN":"MI","MINNESOTA":"MN","MISSISSIPPI":"MS",
  "MISSOURI":"MO","MONTANA":"MT","NEBRASKA":"NE","NEVADA":"NV","NEW HAMPSHIRE":"NH","NEW JERSEY":"NJ","NEW MEXICO":"NM","NEW YORK":"NY",
  "NORTH CAROLINA":"NC","NORTH DAKOTA":"ND","OHIO":"OH","OKLAHOMA":"OK","OREGON":"OR","PENNSYLVANIA":"PA","RHODE ISLAND":"RI",
  "SOUTH CAROLINA":"SC","SOUTH DAKOTA":"SD","TENNESSEE":"TN","TEXAS":"TX","UTAH":"UT","VERMONT":"VT","VIRGINIA":"VA","WASHINGTON":"WA",
  "WEST VIRGINIA":"WV","WISCONSIN":"WI","WYOMING":"WY","PUERTO RICO":"PR"}
ST = "CASE " + " ".join(f"WHEN upper(trim(st)) = '{k}' THEN '{v}'" for k, v in NAMES.items()) + f" WHEN upper(trim(st)) IN ({US}) THEN upper(trim(st)) END"
# Housing Development Fund Corporations and other not-for-profit sponsors have no owners in the equity sense
NONPROFIT = r"\bHDFC\b|HOUSING DEVELOPMENT FUND|NOT[- ]FOR[- ]PROFIT|NONPROFIT|\bCHURCH\b|\bFOUNDATION\b|\bMINISTR|\bDIOCESE\b"
LIC = "NYC Open Data Terms of Use (free reuse; no warranty). Outreach subject to CAN-SPAM/TCPA."
con = connect(threads=4, mem="4GB")
con.execute(f"CREATE TABLE raw AS SELECT * FROM read_csv('{ROOT}/raw-data/{SRC}/pages/page_*.csv', all_varchar=true, header=true, union_by_name=true)")
TRADE = {"Electrical": ("Electrical contractors", None), "Plumbing": ("Plumbing", None), "HVAC": ("HVAC", None),
         "Roofing": ("Roofing", None), "Elevator": ("General contractors", "Elevator contractors")}
trade_case = "CASE " + " ".join(f"WHEN trim(tradetype) = '{k}' THEN '{v[0]}'" for k, v in TRADE.items()) + " ELSE 'Commercial construction' END"
con.execute(f"""CREATE TABLE ent AS SELECT upper(trim(entityname)) k, arg_max(trim(entityname), try_cast(projectid AS INT)) name,
      arg_max(type, try_cast(projectid AS INT)) etype, arg_max(city, try_cast(projectid AS INT)) city,
      arg_max(state, try_cast(projectid AS INT)) st, arg_max(zip, try_cast(projectid AS INT)) zip,
      arg_max(tradetype, try_cast(projectid AS INT)) tradetype, max(try_cast(projectid AS INT)) last_project, count(DISTINCT projectid) n_projects
    FROM raw WHERE entityindividualindicator = 'Entity' AND nullif(trim(entityname), '') IS NOT NULL GROUP BY 1""")
# parents named by individuals but with no entity row still become companies (no location)
con.execute("""INSERT INTO ent SELECT upper(trim(parententityname)), any_value(trim(parententityname)), any_value(type), NULL, NULL, NULL, NULL,
                 max(try_cast(projectid AS INT)), count(DISTINCT projectid)
               FROM raw WHERE entityindividualindicator = 'Individual' AND nullif(trim(parententityname), '') IS NOT NULL
                 AND upper(trim(parententityname)) NOT IN (SELECT k FROM ent) GROUP BY 1""")
IND = f"CASE etype WHEN 'BORROWER LEGAL ENTITY' THEN coalesce(name_industry(name), 'Real estate development') WHEN 'GENERAL CONTRACTOR' THEN 'General contractors' ELSE {trade_case} END"
comp = {
    "company_id": "hid('ll44:' || k)", "company_name": "proper(name)", "legal_company_name": "name", "industry": IND,
    "subindustry": "CASE WHEN etype = 'SUB CONTRACTOR' AND tradetype IS NOT NULL AND length(tradetype) < 60 THEN trim(tradetype) WHEN etype = 'BORROWER LEGAL ENTITY' THEN 'Affordable housing developers' END",
    "industry_basis": "'ll44_team_role:' || lower(etype)", "hq_city": "proper(city)", "hq_state": ST,
    "hq_zip": "zip5(zip)", "country": f"CASE WHEN st IS NULL OR ({ST}) IS NOT NULL THEN 'US' WHEN upper(trim(st)) IN ({CA}, 'QUEBEC', 'CANADA', 'ONTARIO') THEN 'CA' END", "entity_type": "'Local Law 44 ' || lower(etype)",
    "status": "'on ' || n_projects || ' HPD-assisted project team(s); latest project id ' || last_project",
    "source_provider": "'NYC Department of Housing Preservation and Development'", "source_id": f"'{SRC}'", "source_record_id": "k",
    "source_url": "'https://data.cityofnewyork.us/d/6anw-twe4'", "licensing_restrictions": f"'{LIC}'",
    "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM ent", ROOT / f"processed-data/{SRC}/companies.parquet")

con.execute(f"""CREATE TABLE ppl AS SELECT upper(trim(parententityname)) pk, trim(firstname) fn, trim(lastname) ln,
      lower(trim(individualrole)) role, nullif(trim(individualtitle), '') title, nullif(trim(individualofficerequivalence), '') equiv,
      try_cast(projectid AS INT) pid
    FROM raw WHERE entityindividualindicator = 'Individual' AND nullif(trim(parententityname), '') IS NOT NULL
      AND nullif(trim(firstname), '') IS NOT NULL AND nullif(trim(lastname), '') IS NOT NULL
      AND NOT regexp_matches(upper(lastname || ' ' || firstname), '{ORG_NAME_SQL}')
    QUALIFY row_number() OVER (PARTITION BY upper(trim(parententityname)), upper(trim(firstname)), upper(trim(lastname)) ORDER BY try_cast(projectid AS INT) DESC) = 1""")
con.execute("""ALTER TABLE ppl ADD COLUMN eff VARCHAR; UPDATE ppl SET eff = CASE
      WHEN regexp_matches(role, '^(owner|both|owner and officer|owner ?/ ?officer)$') THEN 'Owner'
      WHEN equiv IS NOT NULL AND regexp_matches(upper(equiv), '\\b(CEO|CFO|COO|CHIEF|PRESIDENT|MANAGING MEMBER)\\b') THEN equiv
      WHEN title IS NOT NULL THEN title
      WHEN role NOT IN ('officer', '') AND role IS NOT NULL THEN role END""")
register_title_map(con, [r[0] for r in con.execute("SELECT DISTINCT eff FROM ppl WHERE eff IS NOT NULL").fetchall()])
con.execute(f"""CREATE TABLE ppl2 AS SELECT p.*, CASE WHEN p.eff = 'Owner' AND regexp_matches(p.pk, '{NONPROFIT}') THEN 'ambiguous' WHEN p.eff = 'Owner' THEN 'owner' WHEN p.eff IS NULL THEN 'ambiguous'
        WHEN t.dm_class IN ('owner','founder','c_suite','ambiguous') THEN t.dm_class ELSE 'drop' END cls,
      CASE WHEN p.eff = 'Owner' THEN 'Owner' ELSE t.normalized_title END nt, CASE WHEN p.eff = 'Owner' THEN 'owner' ELSE t.all_roles END roles
    FROM ppl p LEFT JOIN title_map t ON t.raw_title = p.eff""")
ct = {k: v for k, v in comp.items() if k in {c for c, _ in CONTACT_COLUMNS}}
ct.update({
    "contact_id": "hid(lower(fn || '|' || ln || '|ll44:' || pk))", "first_name": "proper(fn)", "last_name": "proper(ln)",
    "full_name": "proper(fn || ' ' || ln)", "original_job_title": "concat_ws(' / ', 'Principal ' || role, title, CASE WHEN equiv <> title THEN 'equivalent: ' || equiv END)",
    "normalized_job_title": "CASE WHEN cls <> 'ambiguous' THEN nt END", "all_roles": "CASE WHEN cls <> 'ambiguous' THEN roles END",
    "decision_maker_class": "cls",
    "ambiguity_reason": "CASE WHEN cls = 'ambiguous' AND eff = 'Owner' THEN 'Listed as a principal owner of a not-for-profit sponsor (e.g. an HDFC), which has no equity owners' WHEN cls = 'ambiguous' AND eff IS NULL THEN 'Principal officer with no title reported' WHEN cls = 'ambiguous' THEN 'Reported title \"' || eff || '\" does not establish ownership or a C-suite role' END",
    "source_record_id": "pk || ':' || upper(fn) || ':' || upper(ln) || ':project ' || pid",
    "employment_verification_status": "'source_attested:hpd_ll44_project_' || pid", "email_verification_status": "'not_checked'",
    "suppression_status": "'none'", "confidence_score": "CASE WHEN cls IN ('owner','founder','c_suite') THEN 55 ELSE 35 END",
    "notes": "'Listed as principal ' || role || ' of this entity on an HPD Local Law 44 development team (project ' || pid || '); project date not in this table.'",
})
n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM ppl2 JOIN ent ON ent.k = ppl2.pk WHERE cls <> 'drop'",
          ROOT / f"processed-data/{SRC}/contacts.parquet")
by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM read_parquet('{ROOT}/processed-data/{SRC}/contacts.parquet') GROUP BY 1").fetchall())
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp, "by_class": by})
print("companies", n_comp, "contacts", n, by)
