#!/usr/bin/env python3
"""Company-only sources -> standardized companies (no people imported).

  sba_ppp_foia       SBA PPP loans (2020-21). Gives NAICS + jobs reported for ~millions of
                     US businesses. Borrowers whose BusinessType is a natural person
                     (sole proprietorship / self-employed / independent contractor) are
                     EXCLUDED entirely: their 'company name' is a personal name at a home address.
  gleif_golden_copy  GLEIF LEI records (CC0). US -> company-only-data, non-US -> international-data.
Usage: python3 scripts/process_company_only.py [ppp gleif]
"""
import glob, subprocess, sys
from pipeline_common import *
from atlas_normalize import industry_from_naics

con = connect()
todo = sys.argv[1:] or ["ppp", "gleif"]

if "ppp" in todo:
    SRC = "sba_ppp_foia"
    LIC = "US Government public domain (SBA PPP FOIA release). Data reflects 2020-2021 loan applications."
    files = sorted(glob.glob(str(ROOT / f"raw-data/{SRC}/*.csv*")))  # raw CSVs are stored gzip-compressed
    con.execute(f"""CREATE TABLE ppp AS SELECT * FROM read_csv({files}, all_varchar=true, header=true, union_by_name=true, ignore_errors=true)
        WHERE BusinessType NOT IN ('Sole Proprietorship','Self-Employed Individuals','Independent Contractors',
                                   'Single Member LLC','Qualified Joint-Venture (spouses)')
          AND BorrowerName IS NOT NULL""")
    excluded = con.execute(f"""SELECT count(*) FROM read_csv({files}, all_varchar=true, header=true, union_by_name=true, ignore_errors=true)
        WHERE BusinessType IN ('Sole Proprietorship','Self-Employed Individuals','Independent Contractors','Single Member LLC','Qualified Joint-Venture (spouses)')""").fetchone()[0]
    codes = [r[0] for r in con.execute("SELECT DISTINCT NAICSCode FROM ppp WHERE NAICSCode IS NOT NULL").fetchall()]
    register_lookup(con, "ppp_naics", codes, industry_from_naics)
    # one row per business (name_key + zip5); keep latest loan, max jobs
    con.execute("""CREATE TABLE ppp2 AS SELECT * FROM (
        SELECT p.*, l.industry, l.subindustry, name_key(p.BorrowerName) nk,
               max(try_cast(p.JobsReported AS INTEGER)) OVER w AS max_jobs, count(*) OVER w AS n_loans,
               row_number() OVER (PARTITION BY name_key(p.BorrowerName), zip5(p.BorrowerZip) ORDER BY try_strptime(p.DateApproved,'%m/%d/%Y') DESC) rn
        FROM ppp p LEFT JOIN ppp_naics l ON l.key = p.NAICSCode
        WINDOW w AS (PARTITION BY name_key(p.BorrowerName), zip5(p.BorrowerZip))) WHERE rn = 1""")
    comp = {"company_id": "hid('ppp:' || nk || '|' || coalesce(zip5(BorrowerZip),''))", "company_name": "proper(BorrowerName)",
            "legal_company_name": "BorrowerName", "dba_name": "FranchiseName", "industry": "industry", "subindustry": "subindustry",
            "industry_basis": "CASE WHEN industry IS NOT NULL THEN 'naics:' || NAICSCode END", "naics_code": "NAICSCode",
            "employee_count": "CASE WHEN max_jobs > 0 THEN CAST(max_jobs AS VARCHAR) || ' (jobs reported to SBA, 2020-21)' END",
            "hq_city": "proper(BorrowerCity)", "hq_state": "BorrowerState", "hq_zip": "zip5(BorrowerZip)", "country": "'US'",
            "business_address": "proper(BorrowerAddress)", "entity_type": "BusinessType",
            "status": "'PPP borrower ' || coalesce(LoanStatus,'') || ' (' || n_loans || ' loan(s))'",
            "source_provider": "'SBA PPP FOIA'", "source_id": f"'{SRC}'", "source_record_id": "LoanNumber",
            "source_url": "'https://data.sba.gov/dataset/ppp-foia'", "source_publication_date": "DATE '2024-09-30'",
            "date_acquired": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'",
            "last_updated": "try_strptime(DateApproved,'%m/%d/%Y')::DATE",
            "year_established": None}
    n = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM ppp2", ROOT / f"company-only-data/sba_ppp_companies.parquet")
    log_processing(ROOT / "company-only-data/sba_ppp_companies.parquet", n, {"excluded_natural_person_borrower_loans": excluded})

if "gleif" in todo:
    SRC = "gleif_golden_copy"
    LIC = "CC0 1.0 (GLEIF Golden Copy)"
    z = glob.glob(str(ROOT / f"raw-data/{SRC}/*.zip"))[0]
    scratch = ROOT / "warehouse" / "scratch_gleif"; scratch.mkdir(parents=True, exist_ok=True)
    subprocess.run(["unzip", "-o", "-q", z, "-d", str(scratch)], check=True)
    csvf = glob.glob(str(scratch / "*.csv"))[0]
    con.execute(f"""CREATE TABLE gl AS SELECT "LEI" lei, "Entity.LegalName" name, "Entity.HeadquartersAddress.FirstAddressLine" addr,
        "Entity.HeadquartersAddress.City" city, "Entity.HeadquartersAddress.Region" region, "Entity.HeadquartersAddress.Country" country,
        "Entity.HeadquartersAddress.PostalCode" zip, "Entity.EntityCategory" cat, "Entity.LegalForm.EntityLegalFormCode" form,
        "Entity.EntityCreationDate" created, "Registration.LastUpdateDate" upd, "Registration.RegistrationStatus" regstatus
      FROM read_csv('{csvf}', all_varchar=true, header=true)
      WHERE "Entity.EntityStatus" = 'ACTIVE' AND coalesce("Entity.EntityCategory",'') NOT IN ('FUND','SOLE_PROPRIETOR','BRANCH')""")
    comp = {"company_id": "hid('lei:' || lei)", "company_name": "proper(name)", "legal_company_name": "name",
            "industry": "name_industry(name)", "subindustry": "name_subindustry(name)",
            "industry_basis": "CASE WHEN name_industry(name) IS NOT NULL THEN 'company_name_keywords' END",
            "year_established": "year(try_cast(created AS TIMESTAMP))", "hq_city": "proper(city)",
            "hq_state": "CASE WHEN country='US' THEN split_part(region,'-',2) END", "hq_zip": "CASE WHEN country='US' THEN zip5(zip) ELSE zip END",
            "country": "country", "business_address": "proper(addr)", "entity_type": "coalesce(cat,'') || ' / ELF ' || coalesce(form,'')",
            "status": "'LEI ' || regstatus", "source_provider": "'GLEIF'", "source_id": f"'{SRC}'", "source_record_id": "lei",
            "source_url": "'https://search.gleif.org/#/record/' || lei", "source_publication_date": "DATE '2026-12-04'",
            "date_acquired": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'", "last_updated": "try_cast(upd AS TIMESTAMP)::DATE"}
    n_us = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM gl WHERE country = 'US'", ROOT / "company-only-data/gleif_us_companies.parquet")
    n_int = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM gl WHERE country <> 'US'", ROOT / "international-data/gleif_international_companies.parquet")
    Path(csvf).unlink()
