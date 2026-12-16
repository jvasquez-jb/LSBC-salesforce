"""Loads the inspector territories (Service Territories) from data/serviceTerritories/InspectorTerritories.csv.

A new shop or facility application is emailed to the inspector of its territory (Record-Trigger: Business License
Application After Save): the territory whose Postal Codes list the physical address ZIP code, then the territory of the
business's parish, then the fallback mailbox in custom label InspectorRoutingFallbackEmail. One territory per parish;
Jefferson is a parent territory with two children, West Jefferson and East Jefferson, matched by ZIP code only.

The script:
- creates the Operating Hours record "LSBC Office Hours" (America/Chicago) if it is missing: Service Territory requires
  operating hours;
- creates each territory in the file that doesn't exist (matched by Name), active, with its parish, ZIP codes, routing
  email and description, then sets parent territories;
- updates a territory whose parish, ZIP codes, routing email, description or parent differ from the file.
Territories not in the file are left alone. After the first load the territories are William's to maintain in
Salesforce (Service Territories tab); rerun only to repeat the load in another org.

The routing emails in the file are the sandbox's test mailboxes: before loading production, put LSBC's inspector
mailboxes in the file (Deployment Manifest, before deploying to production).

Usage: python3 -I scripts/territories/load_service_territories.py [--target-org <alias>] [--dry-run]
Safe to rerun: a second run finds everything in place and changes nothing.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile

SOURCE = 'data/serviceTerritories/InspectorTerritories.csv'
HOURS = 'LSBC Office Hours'
FIELDS = {'Parish': 'Parish__c', 'PostalCodes': 'PostalCodes__c', 'RoutingEmail': 'RoutingEmail__c', 'Description': 'Description'}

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
    if not records:
        return []
    ids = []
    for i in range(0, len(records), 200):
        res = rest(method, '/services/data/v66.0/composite/sobjects', {'allOrNone': True, 'records': records[i:i + 200]})
        bad = [x for x in res if not x.get('success')] if isinstance(res, list) else [res]
        if bad:
            sys.exit(f'{what} failed: {bad[:3]}')
        ids += [x['id'] for x in res]
    print(f'{what}: {len(records)}')
    return ids


rows = list(csv.DictReader(open(SOURCE, newline='', encoding='utf-8')))
names = {r['Name'] for r in rows}
missing_parents = {r['ParentTerritory'] for r in rows if r['ParentTerritory'] and r['ParentTerritory'] not in names}
if missing_parents:
    sys.exit(f'Parent territories not in the file: {sorted(missing_parents)}')

hours = query(f"SELECT Id FROM OperatingHours WHERE Name = '{HOURS}'")
if hours:
    hours_id = hours[0]['Id']
elif DRY:
    hours_id = None
    print(f'Operating Hours "{HOURS}": to create')
else:
    hours_id = save('POST', [{'attributes': {'type': 'OperatingHours'}, 'Name': HOURS, 'TimeZone': 'America/Chicago',
                              'Description': 'Board office hours. Every inspector territory uses them: Service Territory requires operating hours.'}],
                    'Operating Hours created')[0]

existing = {t['Name']: t for t in query('SELECT Id, Name, ParentTerritoryId, Parish__c, PostalCodes__c, RoutingEmail__c, Description '
                                        'FROM ServiceTerritory')}


def value(r, col):
    return r[col] or None


create = [dict({'attributes': {'type': 'ServiceTerritory'}, 'Name': r['Name'], 'IsActive': True, 'OperatingHoursId': hours_id},
               **{f: value(r, c) for c, f in FIELDS.items()})
          for r in rows if r['Name'] not in existing]
change = []
for r in rows:
    t = existing.get(r['Name'])
    if not t:
        continue
    diff = {f: value(r, c) for c, f in FIELDS.items() if (t[f] or None) != value(r, c)}
    if diff:
        change.append(dict({'attributes': {'type': 'ServiceTerritory'}, 'Id': t['Id']}, **diff))
print(f'Territories: {len(create)} to create, {len(change)} to update')
if DRY:
    sys.exit(0)
for r, new_id in zip([r for r in rows if r['Name'] not in existing], save('POST', create, 'Territories created')):
    existing[r['Name']] = {'Id': new_id, 'ParentTerritoryId': None}
save('PATCH', change, 'Territories updated')

parents = []
for r in rows:
    want = existing[r['ParentTerritory']]['Id'] if r['ParentTerritory'] else None
    if existing[r['Name']].get('ParentTerritoryId') != want:
        parents.append({'attributes': {'type': 'ServiceTerritory'}, 'Id': existing[r['Name']]['Id'], 'ParentTerritoryId': want})
save('PATCH', parents, 'Parent territories set')
print('Done.')
