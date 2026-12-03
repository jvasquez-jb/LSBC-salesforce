"""Loads the Board's list of licensed schools: which programs each school may teach, and for how many hours.

Source: data/schools/SchoolPrograms2026.csv, from the Board's 2026 list of licensed schools
(http://www.lsbc.louisiana.gov/Board/School/LSBCschools.pdf) with Deborah Johnson's answers of 16 Nov 2026
(Ray J's second school at 1726 Wooddale Ct, the prison schools LCIW and LTCW, 500/600 read as 600, Blow Dry
Technician at The Cosmetology Institute 1,000 hours until its 200-hour curriculum is approved).
Louisiana Academy (550 East Laurel Street, Eunice) is on the printed list but left out: Deborah said on 16 Nov 2026 that it is
closed (Client Questions).

For each row:
- finds the school by SalesforceName (its CLOSE name; RENAMES gives the new name, found under either), or creates it
  as a School account when SalesforceName is blank (none in the 2026 file);
- sets Listed in Find a School (IsListedInFindASchool__c) from Listed (Y/N);
- for each program column above 0, updates the school's offering of that program (Approved Hours, End Date cleared)
  or creates one named "<school> - <program>";
- gives every other offering at the school (a program column of 0, or a program not on the list, such as
  Microdermabrasion) an End Date of now, so Find a School and new registrations stop offering it. Offerings are never
  deleted: student registrations point to them. Continuing Education offerings are left alone.

Schools not in the file are not touched (closed schools and placeholder records stay unticked).

Usage: python3 -I scripts/schools/load_school_programs.py [--target-org <alias>] [--dry-run]
Safe to rerun: a second run finds everything in place and changes nothing.
"""
import csv
import datetime
import json
import os
import subprocess
import sys
import tempfile

SOURCE = 'data/schools/SchoolPrograms2026.csv'
# CSV column -> Training Course name. Instructor and Shampoo Permit are the Board's words for the courses
# named Teacher and Shampoo Assistant.
PROGRAMS = {'Cosmetology': 'Cosmetology', 'Manicurist': 'Manicurist', 'Esthetician': 'Esthetician',
            'Instructor': 'Teacher', 'ShampooPermit': 'Shampoo Assistant',
            'AlternativeHairDesign': 'Alternative Hair Design', 'BlowDryTechnician': 'Blow Dry Technician'}
RENAMES = {'Blue Cliff College - Metairie': 'Gulf Coast College'}
SKIP_COURSES = {'Continuing Education'}

args = sys.argv[1:]
DRY = '--dry-run' in args
ORG = args[args.index('--target-org') + 1] if '--target-org' in args else None


def sf(*a):
    cmd = ['sf', *a, '--json'] + (['--target-org', ORG] if ORG else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = json.loads(r.stdout or '{}')
    if out.get('status', 0) != 0:
        sys.exit(f'sf {" ".join(a[:3])} failed: {out.get("message")}')
    return out.get('result')


def query(soql):
    return sf('data', 'query', '-q', soql)['records']


def rest(method, path, body):
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(body, f)
    try:
        cmd = ['sf', 'api', 'request', 'rest', path, '--method', method, '--body', '@' + f.name] + (['--target-org', ORG] if ORG else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        return json.loads(r.stdout)
    finally:
        os.unlink(f.name)


def save(method, records, what):
    """Creates (POST) or updates (PATCH) records in batches of 200 and stops on the first failure."""
    for i in range(0, len(records), 200):
        res = rest(method, '/services/data/v66.0/composite/sobjects', {'allOrNone': True, 'records': records[i:i + 200]})
        bad = [x for x in res if not x.get('success')] if isinstance(res, list) else [res]
        if bad:
            sys.exit(f'{what} failed: {bad[:3]}')
    print(f'{what}: {len(records)}')


def esc(s):
    return s.replace('\\', '\\\\').replace("'", "\\'")


rows = list(csv.DictReader(open(SOURCE, newline='', encoding='utf-8')))
school_rt = query("SELECT Id FROM RecordType WHERE SobjectType = 'Account' AND DeveloperName = 'School'")[0]['Id']
courses = {c['Name']: c['Id'] for c in query('SELECT Id, Name FROM TrnCourse')}
missing = [c for c in PROGRAMS.values() if c not in courses]
if missing:
    sys.exit(f'Training Courses missing (load data/seed/TrnCourse.json first): {missing}')

names = [r['SalesforceName'] for r in rows if r['SalesforceName']] + [r['BoardName'] for r in rows if not r['SalesforceName']]
names += list(RENAMES.values())
accounts = {a['Name']: a for a in query(
    "SELECT Id, Name, IsListedInFindASchool__c FROM Account WHERE RecordType.DeveloperName = 'School' AND Name IN ("
    + ','.join(f"'{esc(n)}'" for n in names) + ')')}

# 1. New schools
new = []
for r in rows:
    if not r['SalesforceName'] and r['BoardName'] not in accounts:
        new.append({'attributes': {'type': 'Account'}, 'RecordTypeId': school_rt, 'Name': r['BoardName'],
                    'BillingStreet': r['Street'], 'BillingCity': r['City'], 'BillingPostalCode': r['PostalCode'],
                    'BillingStateCode': 'LA', 'BillingCountryCode': 'US', 'Phone': r['Phone'],
                    'IsListedInFindASchool__c': r['Listed'] == 'Y'})
print('New schools:', [a['Name'] for a in new])
if new and not DRY:
    save('POST', new, 'Schools created')
    accounts.update({a['Name']: a for a in query(
        "SELECT Id, Name, IsListedInFindASchool__c FROM Account WHERE RecordType.DeveloperName = 'School' AND Name IN ("
        + ','.join(f"'{esc(a['Name'])}'" for a in new) + ')')})

# 2. Renames and Listed in Find a School
updates, school_of = [], {}
for r in rows:
    current = r['SalesforceName'] or r['BoardName']
    target = RENAMES.get(current, current)
    acc = accounts.get(target) or accounts.get(current)
    if not acc:
        if DRY and not r['SalesforceName']:
            continue
        sys.exit(f'School not found: {current}')
    school_of[r['BoardName']] = (acc['Id'], target)
    change = {}
    if acc['Name'] != target:
        change['Name'] = target
    if acc['IsListedInFindASchool__c'] != (r['Listed'] == 'Y'):
        change['IsListedInFindASchool__c'] = r['Listed'] == 'Y'
    if change:
        updates.append({'attributes': {'type': 'Account'}, 'Id': acc['Id'], **change})
print('School updates:', len(updates), [u.get('Name') for u in updates if 'Name' in u])
if updates and not DRY:
    save('PATCH', updates, 'Schools updated')

# 3. Offerings
ids = [v[0] for v in school_of.values()]
offerings = query('SELECT Id, Name, School__c, CourseNameId, CourseName.Name, ApprovedHours__c, EndDate FROM CourseOffering '
                  'WHERE School__c IN (' + ','.join(f"'{i}'" for i in ids) + ')')
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000+0000')
create, change, end = [], [], []
for r in rows:
    if r['BoardName'] not in school_of:
        continue
    sid, sname = school_of[r['BoardName']]
    mine = [o for o in offerings if o['School__c'] == sid and o['CourseName']['Name'] not in SKIP_COURSES]
    approved = {PROGRAMS[col]: float(r[col] or 0) for col in PROGRAMS if float(r[col] or 0) > 0}
    for course, hours in approved.items():
        have = [o for o in mine if o['CourseName']['Name'] == course]
        if not have:
            create.append({'attributes': {'type': 'CourseOffering'}, 'Name': f'{sname} - {course}', 'School__c': sid,
                           'CourseNameId': courses[course], 'ApprovedHours__c': hours})
        for o in have:
            if o['ApprovedHours__c'] != hours or o['EndDate']:
                change.append({'attributes': {'type': 'CourseOffering'}, 'Id': o['Id'], 'ApprovedHours__c': hours, 'EndDate': None})
    for o in mine:
        if o['CourseName']['Name'] not in approved and not o['EndDate']:
            end.append({'attributes': {'type': 'CourseOffering'}, 'Id': o['Id'], 'EndDate': now})
print(f'Offerings: {len(create)} to create, {len(change)} to update, {len(end)} to end')
if DRY:
    for o in end:
        print('  end', next(x['Name'] for x in offerings if x['Id'] == o['Id']))
    sys.exit(0)
if create:
    save('POST', create, 'Offerings created')
if change:
    save('PATCH', change, 'Offerings updated')
if end:
    save('PATCH', end, 'Offerings ended')
print('Done.')
