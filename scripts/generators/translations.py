"""The portal's Spanish and Vietnamese text.

Every piece of portal text Salesforce lets us translate sits in one sheet, data/translations/PortalText.csv, with the
columns Key, English, Spanish, Vietnamese. This script keeps the sheet in step with the metadata and writes the
Translation Workbench files from it.

  extract  reads the portal flows (the flows on the LSBC LPI site's pages and their subflows) and the custom labels,
           and updates the sheet: new text is added with blank translations, removed text is dropped, and text whose
           English changed has its translations cleared so it is translated again. Run it after any change to a
           portal flow or label.
  build    writes force-app/main/default/translations/es.translation-meta.xml and vi.translation-meta.xml from the
           filled rows. A translation must keep the English text's merge fields ({!...}) and HTML tags and be under
           1,000 characters, or the build stops and names the row. Text templates are left out: Translation Workbench
           doesn't translate them in screen flows (a flow that needs translated text in a formula uses a custom label).
  site     writes the site's Spanish and Vietnamese into an Experience Builder bundle (default the repo's
           experiences/LSBC_LPI1; pass a retrieved copy's folder to deploy from it) as each component's renditions,
           the form Experience Builder's Import Translation saves. Run it again after portaltheme.py or any page
           change, since rewriting a component drops its renditions.
  cms      adds the Board documents' titles (CMS Documents in the LSBC Portal Content workspace) to the sheet, then
           writes a Spanish and a Vietnamese version of each translated one, same PDF, and publishes them. Data, not
           metadata: run it in each org.
  menus    loads the menu items' translations into the org (NavigationMenuItemLocalization records, data, not
           metadata), for both the draft and the published menu. Run it after any navigation menu deploy (a deploy
           recreates the items) and in production after the site is deployed.
  check    lists the rows still waiting for a translation.

What the sheet covers. Site: the text of each page's components (headings and intros, the home page and footer HTML,
the hero, search placeholders, the Log in button, page titles), keyed Site.<component id>.<attribute>, and the menu
items, keyed Menu.<menu>.<label>. Per flow: choice labels, screen help and button labels, the paused message, each screen
field's label, help text, validation error, and the labels and placeholders of the standard address, email and phone components. Custom
labels in LABELS below. What it does not: text that flow formulas build (the portal's on-screen messages are custom
labels instead, so they are covered), picklist values, and data such as licence type names, which stay in English.

Translations in the org are only ever added or replaced: a row removed from the sheet leaves its old translation in
Setup (Translation Workbench) until someone clears it there, and it is shown only if the English text is still in use.

Run: python3 -I scripts/generators/translations.py extract|build|site [bundle dir]|menus [target org]|cms [target org]|check
"""
import csv
import glob
import json
import os
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from choicevalues import portal_flows  # noqa: E402

BASE = 'force-app/main/default'
SHEET = 'data/translations/PortalText.csv'
LANGS = {'Spanish': 'es', 'Vietnamese': 'vi'}
NS = '{http://soap.sforce.com/2006/04/metadata}'

# Custom labels applicants see. Labels that hold a URL, a number, a file type list or a name are left out.
SKIP_LABELS = {'LicenseGovernorName', 'ElavonPaymentUrl', 'DocumentUploadMaxMegabytes', 'DocumentUploadAllowedTypes',
               # Staff-side and letter values, English only (emails, letters and staff screens stay English)
               'NoReplyEmailAddress', 'InspectorRoutingFallbackEmail', 'LetterheadMailingAddress', 'LetterheadPhone', 'LetterheadWebsite',
               'LetterheadState', 'LetterheadBoardName', 'LetterheadFax',
               # Printed on the license itself, which stays English
               'LicenseNoPhotoOnFile', 'PortalPrintLicenseNoPhoto'}

SCREEN_ATTRS = ['backButtonLabel', 'helpText', 'nextOrFinishButtonLabel', 'pauseButtonLabel', 'pausedText']
# Standard screen components' inputs that are labels or hints. The address component's other inputs are default
# values, never translated.
COMPONENT_INPUTS = {'flowruntime:address': {'addressLabel'}, 'flowruntime:email': {'label', 'placeholder'},
                    'flowruntime:phone': {'label', 'placeholder'}}

SITE = os.path.join(BASE, 'experiences/LSBC_LPI1')
# Component attributes that hold text visitors read. Others (colours, URLs, switches) are left alone.
SITE_TEXT = {'richTextValue', 'titleText', 'subtitleText', 'captionText', 'ctaBtnOneText', 'ctaBtnTwoText',
             'placeholderText', 'buttonText', 'bannerTextWithKnowledge', 'bannerTextWithoutKnowledge'}
SITE_TEXT_BY_COMPONENT = {'forceCommunity:seoAssistant': {'title', 'description'}, 'forceCommunity:headline': {'title'}}
MENUS = ['SFDC_Default_Navigation_LSBC_LPI', 'Default_User_Profile_Menu']
# Profile menu items only admins see, and the language item, which already reads in all three languages.
SKIP_MENU_ITEMS = {'Experience Workspaces', 'Experience Builder', 'Salesforce Setup', 'Language / Idioma / Ngôn ngữ'}


def needs_translation(text):
    """True when the text has words of its own, not only merge fields, labels and tags. An image's alt text counts."""
    if re.search(r'\balt="[^"]*[A-Za-z]{2,}', text or ''):
        return True
    bare = re.sub(r'\{![^}]*\}|<[^>]+>|&nbsp;', ' ', text or '')
    return bool(re.search(r'[A-Za-z]{2,}', bare))


def flow_rows(api):
    root = ET.parse(os.path.join(BASE, 'flows', api + '.flow-meta.xml')).getroot()
    out = []

    def add(key, text):
        if needs_translation(text):
            out.append((f'Flow.{api}.{key}', text))

    for c in root.findall(NS + 'choices'):
        add(f'choice.{c.findtext(NS + "name")}.choiceText', c.findtext(NS + 'choiceText'))
    for s in root.findall(NS + 'screens'):
        sname = s.findtext(NS + 'name')
        for attr in SCREEN_ATTRS:
            add(f'screen.{sname}.{attr}', s.findtext(NS + attr))
        for f in s.iter(NS + 'fields'):
            fname = f.findtext(NS + 'name')
            prefix = f'screen.{sname}.field.{fname}'
            add(prefix + '.fieldText', f.findtext(NS + 'fieldText'))
            add(prefix + '.helpText', f.findtext(NS + 'helpText'))
            add(prefix + '.errorMessage', f.findtext(f'{NS}validationRule/{NS}errorMessage'))
            wanted = COMPONENT_INPUTS.get(f.findtext(NS + 'extensionName') or '', set())
            if wanted:
                for p in f.findall(NS + 'inputParameters'):
                    pname = p.findtext(NS + 'name')
                    if pname in wanted:
                        add(f'{prefix}.input.{pname}', p.findtext(f'{NS}value/{NS}stringValue'))
    return out


def label_rows():
    root = ET.parse(os.path.join(BASE, 'labels/CustomLabels.labels-meta.xml')).getroot()
    out = []
    for lab in root.findall(NS + 'labels'):
        name = lab.findtext(NS + 'fullName')
        if name in SKIP_LABELS:
            continue
        out.append((f'CustomLabel.{name}', lab.findtext(NS + 'value')))
    return out


def site_components(site_dir):
    """(file, component) for every component in the bundle's views and theme layouts."""
    for path in sorted(glob.glob(os.path.join(site_dir, 'views', '*.json')) + glob.glob(os.path.join(site_dir, 'themes', '*.json'))):
        data = json.load(open(path, encoding='utf-8'))
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if node.get('type') == 'component' and 'componentName' in node:
                    yield path, data, node
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)


# A CMS collection's card tag ("PDF download") sits inside its config attribute.
EYEBROW = 'config.eyebrowText'


def collection_eyebrow(attrs):
    cfg = attrs.get('config')
    if isinstance(cfg, dict):
        return ((cfg.get('itemLayoutDefinition') or {}).get('attributes') or {}).get('eyebrowText')
    return None


def site_rows(site_dir=SITE):
    out, seen = [], set()
    for _, _, comp in site_components(site_dir):
        attrs = comp.get('componentAttributes') or {}
        wanted = SITE_TEXT | SITE_TEXT_BY_COMPONENT.get(comp['componentName'], set())
        for attr in sorted(wanted & set(attrs)):
            text = attrs[attr]
            key = f'Site.{comp["id"]}.{attr}'
            if isinstance(text, str) and needs_translation(re.sub(r'<!--.*?-->', '', text, flags=re.S)) and key not in seen:
                seen.add(key)
                out.append((key, text))
        eyebrow = collection_eyebrow(attrs)
        if eyebrow and needs_translation(eyebrow):
            out.append((f'Site.{comp["id"]}.{EYEBROW}', eyebrow))
    return out


def menu_rows():
    out = []
    for menu in MENUS:
        root = ET.parse(os.path.join(BASE, 'navigationMenus', menu + '.navigationMenu-meta.xml')).getroot()
        for item in root.iter(NS + 'navigationMenuItem'):
            label = item.findtext(NS + 'label')
            if label not in SKIP_MENU_ITEMS:
                out.append((f'Menu.{menu}.{label}', label))
    return out


def read_sheet():
    if not os.path.exists(SHEET):
        return []
    with open(SHEET, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def write_sheet(rows):
    os.makedirs(os.path.dirname(SHEET), exist_ok=True)
    with open(SHEET, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=['Key', 'English', 'Spanish', 'Vietnamese'], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def extract():
    current = label_rows()
    for api in portal_flows(BASE):
        current += flow_rows(api)
    current += site_rows() + menu_rows()
    old = {r['Key']: r for r in read_sheet()}
    rows, added, changed = [], 0, 0
    for key, english in current:
        r = old.get(key)
        if r is None:
            r = {'Key': key, 'English': english, 'Spanish': '', 'Vietnamese': ''}
            added += 1
        elif r['English'] != english:
            r = {'Key': key, 'English': english, 'Spanish': '', 'Vietnamese': ''}
            changed += 1
        rows.append(r)
    # The Board documents' rows come from the org (translations.py cms), not from metadata: keep them.
    rows += [r for k, r in old.items() if k.startswith('CMS.')]
    removed = len(set(old) - {k for k, _ in current} - {k for k in old if k.startswith('CMS.')})
    write_sheet(rows)
    print(f'{len(rows)} rows: {added} new, {changed} changed (translations cleared), {removed} removed')


def tokens(text):
    return sorted(re.findall(r'\{![^}]*\}', text)), sorted(re.findall(r'</?([a-zA-Z0-9]+)', text))


def build():
    rows = read_sheet()
    problems = []
    for r in rows:
        for col in LANGS:
            if r[col] and tokens(r[col]) != tokens(r['English']):
                problems.append(f'{r["Key"]} ({col}): merge fields or HTML tags differ from the English')
            if len(r[col]) >= 1000 and r['Key'].split('.')[0] in ('Flow', 'CustomLabel'):
                problems.append(f'{r["Key"]} ({col}): {len(r[col])} characters; a translation must be under 1,000, so '
                                'split the English into two display texts')
    if problems:
        raise SystemExit('Fix these rows first:\n  ' + '\n  '.join(problems))
    for col, code in LANGS.items():
        labels, flows = [], {}
        for r in rows:
            text = r[col]
            if not text:
                continue
            parts = r['Key'].split('.')
            if parts[0] == 'CustomLabel':
                labels.append((parts[1], text))
            elif parts[0] == 'Flow':
                flows.setdefault(parts[1], []).append((parts[2:], text))
        write_translation(code, labels, flows)
        print(f'{code}: {len(labels)} labels, {sum(len(v) for v in flows.values())} flow texts in {len(flows)} flows')


def x(tag, text, indent):
    return f'{" " * indent}<{tag}>{escape(text)}</{tag}>\n'


def write_translation(code, labels, flows):
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n<Translations xmlns="http://soap.sforce.com/2006/04/metadata">\n']
    for name, text in sorted(labels):
        out.append(f'    <customLabels>\n{x("label", text, 8)}{x("name", name, 8)}    </customLabels>\n')
    for api in sorted(flows):
        choices, screens, templates = {}, {}, {}
        for parts, text in flows[api]:
            kind, name = parts[0], parts[1]
            if kind == 'choice':
                choices[name] = text
            elif kind == 'textTemplate':
                templates[name] = text
            else:
                s = screens.setdefault(name, {'attrs': {}, 'fields': {}})
                if parts[2] == 'field':
                    fld = s['fields'].setdefault(parts[3], {'attrs': {}, 'inputs': {}})
                    if parts[4] == 'input':
                        fld['inputs'][parts[5]] = text
                    else:
                        fld['attrs'][parts[4]] = text
                else:
                    s['attrs'][parts[2]] = text
        body = ''
        for name in sorted(choices):
            body += f'            <choices>\n{x("choiceText", choices[name], 16)}{x("name", name, 16)}            </choices>\n'
        for name in sorted(screens):
            s = screens[name]
            body += '            <screens>\n'
            if 'backButtonLabel' in s['attrs']:
                body += x('backButtonLabel', s['attrs']['backButtonLabel'], 16)
            for fname in sorted(s['fields']):
                f = s['fields'][fname]
                body += '                <fields>\n'
                for attr in ('fieldText', 'helpText'):
                    if attr in f['attrs']:
                        body += x(attr, f['attrs'][attr], 20)
                for pname in sorted(f['inputs']):
                    body += (f'                    <inputParameters>\n{x("name", pname, 24)}                        <value>\n'
                             f'{x("stringValue", f["inputs"][pname], 28)}                        </value>\n'
                             f'                    </inputParameters>\n')
                body += x('name', fname, 20)
                if 'errorMessage' in f['attrs']:
                    body += (f'                    <validationRule>\n{x("errorMessage", f["attrs"]["errorMessage"], 24)}'
                             f'                    </validationRule>\n')
                body += '                </fields>\n'
            if 'helpText' in s['attrs']:
                body += x('helpText', s['attrs']['helpText'], 16)
            body += x('name', name, 16)
            for attr in ('nextOrFinishButtonLabel', 'pauseButtonLabel', 'pausedText'):
                if attr in s['attrs']:
                    body += x(attr, s['attrs'][attr], 16)
            body += '            </screens>\n'
        for name in sorted(templates):
            body += f'            <textTemplates>\n{x("name", name, 16)}{x("text", templates[name], 16)}            </textTemplates>\n'
        out.append(f'    <flowDefinitions>\n        <flows>\n{body}        </flows>\n{x("fullName", api, 8)}    </flowDefinitions>\n')
    out.append('</Translations>\n')
    path = os.path.join(BASE, 'translations', f'{code}.translation-meta.xml')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8').write(''.join(out))


def site(site_dir=SITE):
    """Writes each translated component's renditions: one per language, holding its translated attributes."""
    rows = {r['Key']: r for r in read_sheet() if r['Key'].startswith('Site.')}
    by_comp = {}
    for key, r in rows.items():
        _, cid, attr = key.split('.', 2)
        by_comp.setdefault(cid, {})[attr] = r
    changed, done = {}, set()
    for path, data, comp in site_components(site_dir):
        wanted = by_comp.get(comp['id'])
        if not wanted:
            continue
        attrs = comp.get('componentAttributes') or {}
        renditions = [x for x in comp.get('renditions', []) if x.get('id') not in (comp.get('renditionMap') or {}).values()
                      or not any(x.get('id') == (comp.get('renditionMap') or {}).get(c) for c in LANGS.values())]
        rmap = {k: v for k, v in (comp.get('renditionMap') or {}).items() if k not in LANGS.values()}
        for col, code in LANGS.items():
            values = {a: r[col] for a, r in wanted.items() if a != EYEBROW and r[col] and attrs.get(a) == r['English']}
            eb = wanted.get(EYEBROW)
            if eb and eb[col] and collection_eyebrow(attrs) == eb['English']:
                cfg = json.loads(json.dumps(attrs['config']))
                cfg['itemLayoutDefinition']['attributes']['eyebrowText'] = eb[col]
                values['config'] = json.dumps(cfg, ensure_ascii=False)  # rendition values are text
            if not values:
                continue
            rid = str(uuid.uuid5(uuid.NAMESPACE_URL, f'lsbc-portal/rendition/{comp["id"]}/{code}'))
            rmap[code] = rid
            renditions.append({'id': rid, 'renditionValue': {'componentAttributes': values}, 'type': 'renditionComponent'})
        if rmap:
            comp['renditionMap'] = rmap
            comp['renditions'] = renditions
            changed[path] = data
            done.add(comp['id'])
    for path, data in changed.items():
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(json.dumps(data, indent=2, ensure_ascii=False))
    print(f'{len(done)} components translated in {len(changed)} files of {site_dir}')


def sf(args, org):
    cmd = ['sf'] + args + ['--json'] + (['--target-org', org] if org else [])
    res = json.loads(subprocess.run(cmd, capture_output=True, text=True).stdout or '{}')
    if res.get('status') != 0:
        raise SystemExit(f'sf {" ".join(args[:3])} failed: {res.get("message")}')
    return res['result']


def menus(org=None):
    """Upserts NavigationMenuItemLocalization for every item, in each language. Items are matched by label (the org's
    menu developer names differ from the metadata file names). Draft items go first: a translation on a draft item is
    copied to its published item, so the published ones are read again and only the missing ones written."""
    rows = {}
    for r in read_sheet():
        if r['Key'].startswith('Menu.'):
            rows[r['English']] = r
    items = sf(['data', 'query', '-q', 'SELECT Id, Label, Status FROM NavigationMenuItem '
                'WHERE NavigationLinkSet.Network.Name = \'LSBC LPI\''], org)['records']
    n = 0
    for status in ('Draft', 'Live'):
        existing = sf(['data', 'query', '-q', 'SELECT Id, ParentId, Language, Value FROM NavigationMenuItemLocalization '
                       'WHERE Parent.NavigationLinkSet.Network.Name = \'LSBC LPI\''], org)['records']
        have = {(e['ParentId'], e['Language']): e for e in existing}
        for item in items:
            r = rows.get(item['Label'])
            if item['Status'] != status or not r:
                continue
            for col, code in LANGS.items():
                if not r[col]:
                    continue
                old = have.get((item['Id'], code))
                if old and old['Value'] == r[col]:
                    continue
                if old:
                    sf(['data', 'update', 'record', '-s', 'NavigationMenuItemLocalization', '-i', old['Id'],
                        '-v', f'Value=\'{r[col]}\''], org)
                else:
                    sf(['data', 'create', 'record', '-s', 'NavigationMenuItemLocalization', '-v',
                        f'ParentId={item["Id"]} Language={code} Value=\'{r[col]}\''], org)
                n += 1
    print(f'{n} menu item translations written')


CMS_SPACE = 'LSBC Portal Content'


def cms(org=None):
    """The Board documents (CMS Documents in the LSBC Portal Content workspace): adds each document's title to the sheet
    (CMS.<url name>.title, translations blank), then gives every translated document a Spanish and a Vietnamese version
    with the translated title and the same PDF, and publishes them. The workspace needs Spanish and Vietnamese
    (Experience Workspaces > Content Management > the workspace's Settings > Languages)."""
    recs = sf(['data', 'query', '-q', 'SELECT Language, Name, UrlName, ManagedContent.ContentKey, '
               'ManagedContent.ContentTypeFullyQualifiedName, ManagedContent.AuthoredManagedContentSpace.Name '
               'FROM ManagedContentVariant'], org)['records']
    docs = {}
    for v in recs:
        mc = v.get('ManagedContent') or {}
        space = (mc.get('AuthoredManagedContentSpace') or {}).get('Name')
        if mc.get('ContentTypeFullyQualifiedName') != 'sfdc_cms__document' or space != CMS_SPACE:
            continue
        d = docs.setdefault(mc['ContentKey'], {'langs': {}})
        d['langs'][v['Language']] = v['Name']
        if v['Language'] == 'en_US':
            d['url'], d['title'] = v['UrlName'], v['Name']
    rows = read_sheet()
    have = {r['Key']: r for r in rows}
    added = 0
    for key, d in docs.items():
        k = f'CMS.{d["url"]}.title'
        if k not in have:
            row = {'Key': k, 'English': d['title'], 'Spanish': '', 'Vietnamese': ''}
            rows.append(row)
            have[k] = row
            added += 1
        elif have[k]['English'] != d['title']:
            have[k].update({'English': d['title'], 'Spanish': '', 'Vietnamese': ''})
    write_sheet(rows)
    written = []
    for key, d in docs.items():
        r = have[f'CMS.{d["url"]}.title']
        for col, code in LANGS.items():
            if not r[col] or d['langs'].get(code) == r[col]:
                continue
            body = {'title': r[col], 'contentBody': media_body(key, org)}
            if code in d['langs']:
                res = rest(f'/connect/cms/contents/variants/{variant_id(key, code, org)}', 'PUT', body, org)
            else:
                res = rest('/connect/cms/contents/variants', 'POST', dict(body, managedContentKeyOrId=key, language=code), org)
            if isinstance(res, list):
                raise SystemExit(f'{d["url"]} ({code}): {res}')
            written.append(res['managedContentId'])
    if written:
        ids = sorted(set(written))
        res = rest('/connect/cms/contents/publish', 'POST', {'contentIds': ids, 'description': 'Spanish and Vietnamese titles'}, org)
        print('published', str(res)[:150])
    print(f'{len(docs)} documents: {added} new rows in the sheet, {len(written)} language versions written')


def rest(path, method='GET', body=None, org=None):
    cmd = ['sf', 'api', 'request', 'rest', '/services/data/v66.0' + path, '--method', method]
    if body is not None:
        cmd += ['--body', json.dumps(body)]
    if org:
        cmd += ['--target-org', org]
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    return json.loads(out or '{}')


def media_body(key, org):
    """The English version's PDF, reused by the other languages."""
    vid = variant_id(key, 'en_US', org)
    res = rest(f'/connect/cms/contents/variants/{vid}', org=org)
    src = res['contentBody']['sfdc_cms:media']['source']
    return {'sfdc_cms:media': {'source': {'type': src['type'], 'ref': src['ref']}}}


def variant_id(key, code, org):
    recs = sf(['data', 'query', '-q', f"SELECT Id FROM ManagedContentVariant WHERE ManagedContent.ContentKey = '{key}' AND Language = '{code}'"], org)['records']
    return recs[0]['Id']


def check():
    rows = read_sheet()
    for col in LANGS:
        missing = [r['Key'] for r in rows if not r[col]]
        print(f'{col}: {len(rows) - len(missing)} of {len(rows)} translated')
        for k in missing[:20]:
            print('  ', k)


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if command == 'site':
        site(sys.argv[2] if len(sys.argv) > 2 else SITE)
    elif command == 'cms':
        cms(sys.argv[2] if len(sys.argv) > 2 else None)
    elif command == 'menus':
        menus(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        {'extract': extract, 'build': build, 'check': check}[command]()
