#!/usr/bin/env python3
"""Count the automatic stop codes a licence load would open, without loading anything.

python3 -I check_derived_holds.py <load/business_licenses.csv> <sf/auth_types.json> [YYYY-MM-DD]

Reproduces Subflow: Stop Code Sync and the StopCodePerson rule as of 15 Dec 2026 (rules tightened that day):
a person whose licences all lapsed more than 36 months ago is dormant and gets nothing until they apply (no
applications or fees load from CLOSE, so that test is only the licences; a blank Period End counts as recent);
otherwise codes 5 (latest Cosmetologist licence past its Period End), 15 (an operator or instructor licence of
a type the person holds no current licence of, expired more than 36 months; blank Period Ends skipped), 6
(current booth rental permit and no current operator licence), 7 and 9 (current instructor licence and no
current Cosmetologist or Esthetician licence). Closed schools get no code 3. Counts people by their latest expiry. Build the CSV first with build_licenses.py (LSBC_SCOPE=all or current) into a scratch folder.
"""
import calendar, collections, csv, datetime as dt, json, sys

AS_OF = dt.date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else dt.date.today()


def addmonths(d, m):
    y, mo = divmod(d.month - 1 + m, 12)
    y += d.year
    mo += 1
    return dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


LIMIT15 = addmonths(AS_OF, -36)
types = {v: k for k, v in json.load(open(sys.argv[2])).items()}
SHOP = {"Salon", "Manager", "Threading Facility", "Alternative Hair Design Facility"}
OPER = {"Cosmetologist", "Esthetician", "Manicurist"}
RESTO = OPER | {"Cosmetology Instructor", "Esthetician Instructor", "Manicurist Instructor"}
by = collections.defaultdict(list)
BLANK, NULLHOLDERS = [], set()
TRIG = collections.Counter()
for r in csv.DictReader(open(sys.argv[1])):
    pe = r["PeriodEnd"][:10]
    if not pe[:1].isdigit():
        BLANK.append(types[r["RegulatoryAuthorizationTypeId"]])
        NULLHOLDERS.add(r["Account.LegacyKey__c"])
        continue
    by[r["Account.LegacyKey__c"]].append((types[r["RegulatoryAuthorizationTypeId"]], dt.date.fromisoformat(pe)))

res = collections.Counter()
age = collections.defaultdict(collections.Counter)
lic15 = 0
pat = collections.Counter()
schools_closed = 0
for k, ls in by.items():
    ts = {t for t, _ in ls}
    if "School" in ts:
        res["schools"] += 1
        if max(e for t, e in ls if t == "School") < AS_OF:
            schools_closed += 1
        continue
    if ts & SHOP:
        res["shops"] += 1
        continue
    res["persons"] += 1
    cur = {t for t, e in ls if e >= AS_OF}
    latest = max(e for _, e in ls)
    if latest >= AS_OF:
        bucket = "current"
    elif latest >= LIMIT15:
        bucket = "lapsed <3y"
    elif latest >= addmonths(AS_OF, -120):
        bucket = "3-10y"
    elif latest >= addmonths(AS_OF, -240):
        bucket = "10-20y"
    else:
        bucket = ">20y"
    res["bucket " + bucket] += 1
    if latest < LIMIT15 and k not in NULLHOLDERS:
        res["dormant (skipped)"] += 1
        continue

    def latest_of(t):
        es = [e for tt, e in ls if tt == t]
        return max(es) if es else None

    codes = []
    c = latest_of("Cosmetologist")
    if c and c < AS_OF:
        codes.append(5)
    lapsed = [e for t, e in ls if t not in cur and t in RESTO]
    if lapsed and min(lapsed) < LIMIT15:
        codes.append(15)
        lic15 += sum(1 for t, e in ls if t not in cur and t in RESTO and e < LIMIT15)
        if bucket == "current":
            for t in {t for t, e in ls if t not in cur and t in RESTO and e < LIMIT15}:
                TRIG[t] += 1
    if "Cosmetology Instructor" in cur and not (c and c >= AS_OF):
        codes.append(7)
    e2 = latest_of("Esthetician")
    if "Esthetician Instructor" in cur and not (e2 and e2 >= AS_OF):
        codes.append(9)
    if "Booth Rental Permit" in cur and not (cur & OPER):
        codes.append(6)
    if codes:
        res["persons with any derived code"] += 1
        if bucket == "current":
            res["current holders with a code"] += 1
    for code in codes:
        res["code %02d" % code] += 1
        age[code][bucket] += 1
    if codes:
        pat[(tuple(sorted(codes)), bucket, "+".join(sorted(ts)))] += 1

print(f"  licences with blank PeriodEnd: {len(BLANK)} {dict(collections.Counter(BLANK))}")
for key in sorted(res):
    print(f"  {key}: {res[key]}")
print(f"  closed schools (no code 3 since 15 Dec 2026): {schools_closed}")
for code in (5, 15, 6, 7, 9):
    print(f"  code {code:02d} by holder's latest expiry: {dict(age[code])}")
print(f"  licences behind code 15 (non-current type, expired over 36 months): {lic15}")
print(f"  current holders' code 15, by the lapsed type behind it: {dict(TRIG)}")
print("  top patterns:")
for p, n in pat.most_common(10):
    print(f"    {n}  codes {p[0]}  {p[1]}  {p[2]}")
