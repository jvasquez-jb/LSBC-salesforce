#!/usr/bin/env python3
"""Fill School on migrated exam results (PersonExamination.School__c), one-off after the exam load.

Usage: LSBC_MIGRATION_DIR=<folder> python3 -I backfill_exam_schools.py <lsbc_deid.sqlite> [--target-org <alias>]
  -> load/person_examination_schools.csv (Id, School__c), then load it with
     sf data update bulk --sobject PersonExamination --file <that file> --wait 30

CLOSE keeps the school on an exam row for only 40 graded attempts, so the school is the student's CLOSE
registration (REGISTRATIONS) at the time of the exam: the latest registration on or before the exam date, else the
student's first registration. Results whose person never registered at a school (reciprocity, out-of-state training)
stay blank. Only results with no School are touched. The output holds Salesforce Ids only.
Needs sf/account_ids.csv (refresh_sf_inputs.py) for the person and school accounts.
"""
import collections, csv, os, re, sqlite3, subprocess, sys

root = os.environ["LSBC_MIGRATION_DIR"]
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
org = sys.argv[sys.argv.index("--target-org") + 1] if "--target-org" in sys.argv else None

accounts = list(csv.DictReader(open(os.path.join(root, "sf", "account_ids.csv"))))
legacy_by_contact = {r["PersonContactId"]: r["LegacyKey__c"] for r in accounts if r["PersonContactId"]}
account_by_legacy = {r["LegacyKey__c"]: r["Id"] for r in accounts}
applicant_by_legacy = {k: a for a, k in db.execute("SELECT src1, legacy_key FROM XW_PERSON")}
school_key = {(a, str(b)): k for a, b, k in db.execute("SELECT src1, src2, legacy_key FROM XW_SCHOOL")}

registrations = collections.defaultdict(list)
for app, day, cert, seq in db.execute("SELECT APP_APPLICANT_ID, REGISTRATION_DATE, SCH_CERT_NBR_NUM, SCH_SEQ_NUM FROM REGISTRATIONS"):
    school = account_by_legacy.get(school_key.get((cert, str(seq))))
    if school:
        registrations[app].append(((day or "")[:10], school))
for regs in registrations.values():
    regs.sort()


def school_at(applicant, day):
    regs = registrations.get(applicant)
    if not regs:
        return None
    found = None
    for reg_day, school in regs:
        if reg_day <= day:
            found = school
    return found or regs[0][1]


export = os.path.join(root, "sf", "person_examinations_no_school.csv")
cmd = ["sf", "data", "export", "bulk", "-q", "SELECT Id, ContactId, ExaminationDate FROM PersonExamination WHERE School__c = null",
       "--output-file", export, "--result-format", "csv", "--wait", "15"]
subprocess.run(cmd + (["--target-org", org] if org else []), capture_output=True, check=True)

stats = collections.Counter()
out = os.path.join(root, "load", "person_examination_schools.csv")
with open(out, "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["Id", "School__c"])
    for r in csv.DictReader(open(export)):
        applicant = applicant_by_legacy.get(legacy_by_contact.get(r["ContactId"]))
        if not applicant:
            stats["person not migrated from CLOSE"] += 1
            continue
        school = school_at(applicant, (r["ExaminationDate"] or "")[:10])
        if not school:
            stats["no school registration in CLOSE"] += 1
            continue
        w.writerow([r["Id"], school])
        stats["filled"] += 1
# Load files must never carry a nine-digit value outside the mock 000 range.
assert not re.search(r"(?<![0-9A-Za-z])(?!000)\d{9}(?![0-9A-Za-z])", open(out).read()), "nine-digit value in load file"
print(dict(stats), "->", out)
