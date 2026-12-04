#!/usr/bin/env bash
# Batch 4: Texas TDLR business-type licenses; Colorado business entities in good standing. Paged + count-verified.
cd "$(dirname "$0")/.."
S="python3 scripts/fetch_socrata.py"
$S tx_tdlr_licenses data.texas.gov 7358-krk7 --where "license_type in ('A/C Contractor','Electrical Contractor','Electrical Sign Contractor','Appliance Installation Contractor','Elevator Contractor','Full Service Establishment','Mini Establishment','Manicurist/Esthetician Establishment','Esthetician Establishment','Manicurist Establishment','Eyelash Extension Establishment','Hair Weaving  Establishment','Mobile Establishment','Cosmetology Private School','Barber School','Professional Employer Organization','Professional Employer Organization (Limited license)','Service Company','Service Contract Provider','Used Auto Parts Recycler','Distributor/Wholesaler','Licensed Breeder','Water Well Driller/Pump Installer','Auctioneer','Elevator Responsible Party')"
$S co_business_entities data.colorado.gov 4ykn-tg5h --where "entitystatus in ('Good Standing','Exists','Effective','Noncompliant')"
