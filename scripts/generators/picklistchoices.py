"""Turns the portal forms' picklist choice sets whose options need translating into the flow's own choices.

A picklist choice set shows a field's picklist values. Translating those values (Translation Workbench, Picklist
Values) does show them in Spanish and Vietnamese, but the screen field then hands the flow the translated label:
tested 2 Dec 2026, a Yes/No radio and dropdown answered "Sí", and IF({!Answer} = "Yes", ...) was false. The forms test
and save these answers in English, so a translated field value would break them.

So these choice sets become one flow choice per value, each with the English label and the picklist's API value as its
stored value. The labels are translated with the flow (translations.py), and choicevalues.py gives each field a
forT_<Field>Value formula that hands the logic the English label again. The fields' own picklist values stay English
(staff screens and data are English).

Values here must match the field's picklist. When a value is added to one of these fields, add it here, rerun this
script, then choicevalues.py and translations.py extract and build.

Record lists are converted the same way: the licence types on Look Up a License and in the out-of-state licences step
(Reciprocity, Temporary Permit), and the programs on Find a School. A record choice set shows record names, which no translation reaches. Their choices store the English record
name, and a lookup by that name (RECORD_LOOKUPS) finds the record the search filters on, so the Ids stay out of the
flow and it works in every org. A licence type or training course added, renamed or retired in the org must be
changed here too (a choice whose name no record has finds nothing).

Look Up a License's and Verify License's results show the licence type through the same translated choices: forT_TypeNameShown (RESULT_TEXT)
swaps the English name for the choice of that name (a choice resource in a formula gives its label in the page's
language), and the result card uses it; a type not listed shows in English. The status is worded by Subflow: Business
License Public Status from custom labels (Deceased reads Inactive), not by choices.

Licence names on Renew and Affidavit (LICENSE_NAMES): a licence's record name is its holder and English type, so
those forms show the translated type and the licence number instead, through the same licence type choices.

Not converted: state and parish lists (names, the same in every language) and staff-only flows.

Run: python3 -I scripts/generators/picklistchoices.py   (safe to rerun: a converted choice set is gone)
"""
import os
import re
import xml.etree.ElementTree as ET

BASE = 'force-app/main/default/flows'

# (stored value, English label). The label is the API value, which the forms save (the field is restricted).
YES_NO = [('Yes', 'Yes'), ('No', 'No')]
GENDER = [('Male', 'Male'), ('Female', 'Female')]  # Male and Female only, as on the printed forms (Erin and William, 2 Dec 2026)
ACCOMMODATIONS = [('Accessible Testing Site', 'Accessible Testing Site'), ('Braille', 'Braille'),
                  ('Reader for Visual Impairment', 'Reader for Visual Impairment'),
                  ('Reader for Learning Disability', 'Reader for Learning Disability'),
                  ('Sign Language Interpreter', 'Sign Language Interpreter'), ('Time and a Half', 'Time and a Half'),
                  ('Double Time', 'Double Time'), ('Separate Testing Area', 'Separate Testing Area'),
                  ('Large Print Test', 'Large Print Test'), ('Other', 'Other')]
EDUCATION = [(v, v) for v in ['8th Grade', '9th Grade', '10th Grade', '11th Grade', '12th Grade', 'GED',
                              'High School Diploma']]
COMPLAINT = [(v, v) for v in ['Unlicensed Practice', 'Unprofessional Conduct', 'Sanitation', 'Injury or Infection',
                              'Service Dispute', 'Other']]

# Record names, as in the org (RegulatoryAuthorizationType.Name; TrnCourse.Name without Continuing Education).
LICENSE_TYPES = [(v, v) for v in [
    'Alternative Hair Design Facility', 'Alternative Hair Design Permit', 'Blow Dry Technician', 'Booth Rental Permit', 'Cosmetologist',
    'Cosmetology Instructor', 'Esthetician', 'Esthetician Instructor', 'Make-up Application', 'Manager', 'Manicurist',
    'Manicurist Instructor', 'Microdermabrasion', 'Military Permit', 'Salon', 'School', 'Shampoo Assistant',
    'Student Registration', 'Temporary Permit', 'Threading Facility', 'Threading Permit']]
# The programs on the Board's list of licensed schools (3 Dec 2026). Find a School was converted before this list changed and
# is now kept by hand: its choices show Instructor and Shampoo Permit, the Board's words, for the courses named Teacher and
# Shampoo Assistant, and its forT_SProgramValue returns the course name (choicevalues.py leaves that formula alone).
PROGRAMS = [('Alternative Hair Design', 'Alternative Hair Design'), ('Blow Dry Technician', 'Blow Dry Technician'),
            ('Cosmetology', 'Cosmetology'), ('Esthetician', 'Esthetician'), ('Teacher', 'Instructor'),
            ('Manicurist', 'Manicurist'), ('Shampoo Assistant', 'Shampoo Permit')]

# Out-of-state licences (Reciprocity, Temporary Permit): licence types in category License, without businesses,
# Manager and Student Registration.
OUT_OF_STATE_TYPES = [(v, v) for v in ['Cosmetologist', 'Cosmetology Instructor', 'Esthetician', 'Esthetician Instructor',
                                       'Manicurist', 'Manicurist Instructor']]

CONVERT = {
    'ScreenFlowIndividualApplicationReciprocity': {'choice_YesNo': YES_NO},
    'SubflowApplicantDetails': {'choice_Gender': GENDER},
    'SubflowAccommodationRequest': {'choice_Accommodations': ACCOMMODATIONS},
    'SubflowSchoolsAttended': {'choice_EducationLevel': EDUCATION},
    'ScreenFlowCasePublicComplaint': {'choice_ComplaintType': COMPLAINT},
    'ScreenFlowBusinessLicensePublicSearch': {'choice_LicenseType': LICENSE_TYPES},
    'ScreenFlowAccountSchoolDirectory': {'choice_Program': PROGRAMS},
    'SubflowOutOfStateLicenses': {'choice_LicenseType': OUT_OF_STATE_TYPES},
    'ScreenFlowBusinessLicenseVerify': {},
    'ScreenFlowBusinessLicenseMyLicenses': {},
}

# flow: [(formula, English text expression, choice prefix, values, line formula to use it in, expression replaced)]
RESULT_TEXT = {
    'ScreenFlowBusinessLicensePublicSearch': [
        ('forT_TypeNameShown', '{!varT_TypeName}', 'choice_LicenseType', LICENSE_TYPES, 'forT_Card', '{!varT_TypeName}'),
    ],
    'ScreenFlowBusinessLicenseVerify': [
        ('forT_TypeNameShown', '{!LoopThroughLicenses.RegulatoryAuthorizationType.Name}', 'choice_LicenseType', LICENSE_TYPES,
         'forT_Card', '{!LoopThroughLicenses.RegulatoryAuthorizationType.Name}'),
    ],
    'ScreenFlowBusinessLicenseMyLicenses': [
        ('forT_TypeNameShown', '{!LoopThroughLicenses.RegulatoryAuthorizationType.Name}', 'choice_LicenseType', LICENSE_TYPES,
         'forT_Card', '{!LoopThroughLicenses.RegulatoryAuthorizationType.Name}'),
    ],
}

# flow: (screen field, object, new lookup, its label, element it goes in front of, [(element, field) that use its Id])
# The new lookup finds the record by the chosen English name; every connector to the element it goes in front of now
# leads to it, and the listed filters or field assignments take its Id instead of the screen field. choicevalues.py
# moves the lookup's filter from the field to forT_<Field>Value.
RECORD_LOOKUPS = {
    'ScreenFlowBusinessLicensePublicSearch': ('S_LicenseType', 'RegulatoryAuthorizationType', 'GetChosenLicenseType',
                                              'Get Chosen License Type', 'GetLicensesByHolderAndType',
                                              [('GetLicensesByHolderAndType', 'RegulatoryAuthorizationTypeId')]),
    'ScreenFlowAccountSchoolDirectory': ('S_Program', 'TrnCourse', 'GetChosenTrainingCourse',
                                         'Get Chosen Training Course', 'GetProgramOfferings',
                                         [('GetProgramOfferings', 'CourseNameId')]),
    'SubflowOutOfStateLicenses': ('L_LicenseType', 'RegulatoryAuthorizationType', 'GetChosenLicenseType',
                                  'Get Chosen License Type', 'GetSameLicense',
                                  [('CreateOutOfStateLicense', 'RegulatoryAuthorizationTypeId'),
                                   ('UpdateOutOfStateLicense', 'RegulatoryAuthorizationTypeId')]),
}

# Licence names on Renew and Affidavit. A licence's record name is its holder's name and English type ("Jane Doe
# Cosmetologist"), so wherever these forms show a licence, they show the translated type and the licence number
# instead. flow: [(loop, formula giving the loop's licence type in the page's language)], then text replacements
# [(formula, English text, new text)] in the formulas that show or match a licence. Affidavit first copies its
# licences into an in-memory list with that label (AFFIDAVIT_LIST), as Renew already does, so its radio list shows it.
LICENSE_NAMES = {
    'ScreenFlowIndividualApplicationRenewal': (
        [('LoopThroughLicensesForRenewal', 'forT_RenewalLicenseTypeShown'),
         ('LoopThroughLicenses', 'forT_LicenseTypeShown'),
         ('LoopThroughLicensesForList', 'forT_ListLicenseTypeShown')],
        [('forT_LicenseChoiceLabel', '{!LoopThroughLicensesForRenewal.Name}', '{!forT_RenewalLicenseTypeShown}'),
         ('forT_LoopLicenseChoiceLabel', '{!LoopThroughLicenses.Name}', '{!forT_LicenseTypeShown}'),
         ('forT_TemporaryPermitLimitRefused', '{!LoopThroughLicenses.Name}', '{!forT_LoopLicenseChoiceLabel}'),
         ('forT_RenewalWaitingMessage', '{!LoopThroughLicenses.Name}', '{!forT_LoopLicenseChoiceLabel}'),
         ('forT_ProblemLine', '{!LoopThroughLicenses.Name}', '{!forT_LoopLicenseChoiceLabel}'),
         ('forT_DuplicateRefused', '{!LoopThroughLicenses.Name}', '{!forT_LoopLicenseChoiceLabel}'),
         ('forT_LicenseLine', '{!LoopThroughLicensesForList.Name} & "</b>: " & {!varT_TypeName} & ", " &',
          '{!forT_ListLicenseTypeShown} & "</b>: " &')]),
    'ScreenFlowIndividualApplicationAffidavit': (
        [('LoopThroughMyLicenses', 'forT_MyLicenseTypeShown'),
         ('LoopThroughLicenses', 'forT_LicenseTypeShown')],
        [('forB_ChosenLicense', '{!LoopThroughLicenses.Name}', '{!forT_LoopLicenseChoiceLabel}')]),
}
AFFIDAVIT_LIST = 'ScreenFlowIndividualApplicationAffidavit'

# A dropdown whose default came in as a record Id: flow: (screen field, object, Id variable, new lookup, its label).
# The lookup runs first and the default becomes the record's English name, the chosen choice's stored value.
DEFAULT_LOOKUPS = {
    'SubflowOutOfStateLicenses': ('L_LicenseType', 'RegulatoryAuthorizationType', 'varT_DefaultLicenseTypeId',
                                  'GetDefaultLicenseType', 'Get Default License Type'),
}

# Top-level flow elements that come after <choices> in a flow file.
AFTER_CHOICES = ['decisions', 'description', 'dynamicChoiceSets', 'environments', 'formulas', 'interviewLabel',
                 'label', 'loops', 'processMetadataValues', 'processType', 'recordCreates', 'recordDeletes',
                 'recordLookups', 'recordUpdates', 'runInMode', 'screens', 'start', 'status', 'subflows', 'variables']


NS = 'http://soap.sforce.com/2006/04/metadata'
XSI = 'http://www.w3.org/2001/XMLSchema-instance'
ET.register_namespace('', NS)
ET.register_namespace('xsi', XSI)
Q = lambda t: f'{{{NS}}}{t}'


def choice_name(set_name, label):
    return set_name + ''.join(w[:1].upper() + w[1:] for w in re.findall(r'[A-Za-z0-9]+', label))


def sub(parent, tag, text=None):
    el = ET.SubElement(parent, Q(tag))
    if text is not None:
        el.text = text
    return el


def convert(api, sets):
    path = os.path.join(BASE, api + '.flow-meta.xml')
    root = ET.parse(path).getroot()
    changed = False
    for set_name, values in sets.items():
        dyn = [d for d in root.findall(Q('dynamicChoiceSets')) if d.findtext(Q('name')) == set_name]
        if not dyn:
            continue
        root.remove(dyn[0])
        names = [choice_name(set_name, label) for _, label in values]
        # New choices go after the last existing choice, or before the first element that follows choices.
        kids = list(root)
        tags = [k.tag.split('}')[1] for k in kids]
        if 'choices' in tags:
            at = max(i for i, t in enumerate(tags) if t == 'choices') + 1
        else:
            at = next((i for i, t in enumerate(tags) if t in AFTER_CHOICES), len(kids))
        for offset, (n, (value, label)) in enumerate(zip(names, values)):
            c = ET.Element(Q('choices'))
            sub(c, 'name', n)
            sub(c, 'choiceText', label)
            sub(c, 'dataType', 'String')
            sub(sub(c, 'value'), 'stringValue', value)
            root.insert(at + offset, c)
        count = 0
        for field in root.iter(Q('fields')):
            refs = list(field.findall(Q('choiceReferences')))
            for i, r in enumerate(refs):
                if r.text == set_name:
                    pos = list(field).index(r)
                    field.remove(r)
                    for k, n in enumerate(names):
                        e = ET.Element(Q('choiceReferences'))
                        e.text = n
                        field.insert(pos + k, e)
                    count += 1
        print(f'{api}: {set_name} -> {len(names)} choices, {count} screen fields')
        changed = True
    if api in RECORD_LOOKUPS:
        changed |= add_record_lookup(root, *RECORD_LOOKUPS[api])
    if api in LICENSE_NAMES:
        changed |= add_license_names(root, api)
    if api in DEFAULT_LOOKUPS:
        changed |= add_default_lookup(root, *DEFAULT_LOOKUPS[api])
    for spec in RESULT_TEXT.get(api, []):
        changed |= add_result_text(root, *spec)
    if changed:
        body = ET.tostring(root, encoding='unicode', short_empty_elements=False)
        open(path, 'w', encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n' + body + '\n')


def add_choices(root, prefix, values):
    """Adds the choices not already in the flow, after its last choice."""
    have = {c.findtext(Q('name')) for c in root.findall(Q('choices'))}
    tags = [k.tag.split('}')[1] for k in root]
    if 'choices' in tags:
        at = max(i for i, t in enumerate(tags) if t == 'choices') + 1
    else:
        at = next((i for i, t in enumerate(tags) if t in AFTER_CHOICES), len(tags))
    for value, label in values:
        n = choice_name(prefix, label)
        if n in have:
            continue
        c = ET.Element(Q('choices'))
        sub(c, 'name', n)
        sub(c, 'choiceText', label)
        sub(c, 'dataType', 'String')
        sub(sub(c, 'value'), 'stringValue', value)
        root.insert(at, c)
        at += 1


def add_result_text(root, name, english, prefix, values, line, old):
    """A formula that shows an English value through the choice of that name, used in the result line."""
    if any(f.findtext(Q('name')) == name for f in root.findall(Q('formulas'))):
        return False
    add_choices(root, prefix, values)
    cases = ', '.join(f'"{v}", {{!{choice_name(prefix, l)}}}' for v, l in values)
    f = ET.Element(Q('formulas'))
    sub(f, 'name', name)
    sub(f, 'description', 'The value shown in the results, in the language the portal is shown in (the choice of that '
                          'name). A value without a choice shows in English.')
    sub(f, 'dataType', 'String')
    sub(f, 'expression', f'CASE({english}, {cases}, {english})')
    first = next(i for i, k in enumerate(root) if k.tag == Q('formulas'))
    root.insert(first, f)
    row = next(x for x in root.findall(Q('formulas')) if x.findtext(Q('name')) == line)
    expr = row.find(Q('expression'))
    assert old in expr.text, (line, old)
    expr.text = expr.text.replace(old, '{!' + name + '}')
    print(f'  {name}: {line} shows {english} translated')
    return True


def lookup_element(name, label, obj, field, value_ref, target):
    look = ET.Element(Q('recordLookups'))
    sub(look, 'name', name)
    sub(look, 'label', label)
    sub(look, 'locationX', '0')
    sub(look, 'locationY', '0')
    sub(look, 'assignNullValuesIfNoRecordsFound', 'false')
    sub(sub(look, 'connector'), 'targetReference', target)
    sub(look, 'filterLogic', 'and')
    f = sub(look, 'filters')
    sub(f, 'field', field)
    sub(f, 'operator', 'EqualTo')
    sub(sub(f, 'value'), 'elementReference', value_ref)
    sub(look, 'getFirstRecordOnly', 'true')
    sub(look, 'object', obj)
    sub(look, 'queriedFields', 'Id')
    if field == 'Id':
        sub(look, 'queriedFields', 'Name')
    sub(look, 'storeOutputAutomatically', 'true')
    return look


def insert_lookup(root, look):
    first = next((i for i, k in enumerate(root) if k.tag == Q('recordLookups')), None)
    if first is None:
        first = next(i for i, k in enumerate(root) if k.tag.split('}')[1] in AFTER_CHOICES[AFTER_CHOICES.index('recordLookups'):])
    root.insert(first, look)


def has_lookup(root, name):
    return any(l.findtext(Q('name')) == name for l in root.findall(Q('recordLookups')))


def label_formula(name, loop, type_formula, description):
    f = ET.Element(Q('formulas'))
    sub(f, 'name', name)
    sub(f, 'description', description)
    sub(f, 'dataType', 'String')
    sub(f, 'expression', f'IF(ISBLANK({{!{loop}.Identifier}}), {{!{type_formula}}}, {{!{type_formula}}} & " (" & '
                         f'{{!{loop}.Identifier}} & ")")')
    return f


def element(root, tag, name):
    return next((e for e in root.findall(Q(tag)) if e.findtext(Q('name')) == name), None)


def insert_first(root, el, tag):
    """Inserts el before the first element of its type, or before the first later type."""
    tags = [k.tag.split('}')[1] for k in root]
    order = ['assignments', 'choices', 'decisions', 'dynamicChoiceSets', 'formulas', 'loops', 'recordLookups',
             'screens', 'variables']
    later = order[order.index(tag):]
    at = next((i for i, t in enumerate(tags) if t in later), len(tags))
    root.insert(at, el)


def add_affidavit_list(root):
    """Affidavit: copies GetMyLicenses into varR_LicenseChoices with the translated label, for the radio list."""
    if element(root, 'loops', 'LoopThroughMyLicenses') is not None:
        return False
    get = element(root, 'recordLookups', 'GetMyLicenses')
    nxt = get.find(Q('connector')).find(Q('targetReference'))
    after = nxt.text
    nxt.text = 'LoopThroughMyLicenses'
    loop = ET.Element(Q('loops'))
    sub(loop, 'name', 'LoopThroughMyLicenses')
    sub(loop, 'label', 'Loop Through My Licenses')
    sub(loop, 'locationX', '0')
    sub(loop, 'locationY', '0')
    sub(loop, 'collectionReference', 'GetMyLicenses')
    sub(loop, 'iterationOrder', 'Asc')
    sub(sub(loop, 'nextValueConnector'), 'targetReference', 'SetLicenseChoice')
    sub(sub(loop, 'noMoreValuesConnector'), 'targetReference', after)
    insert_first(root, loop, 'loops')
    a = ET.Element(Q('assignments'))
    sub(a, 'name', 'SetLicenseChoice')
    sub(a, 'label', 'Set License Choice')
    sub(a, 'description', 'Copies the license into the choice list with its type in the page\'s language and its '
                          'number, so the list reads in the applicant\'s language and the chosen one is matched exactly.')
    sub(a, 'locationX', '0')
    sub(a, 'locationY', '0')
    for target, ref in [('varR_LicenseChoice.Id', 'LoopThroughMyLicenses.Id'),
                        ('varR_LicenseChoice.Name', 'forT_LicenseChoiceLabel'),
                        ('varR_LicenseChoices', 'varR_LicenseChoice')]:
        item = sub(a, 'assignmentItems')
        sub(item, 'assignToReference', target)
        sub(item, 'operator', 'Add' if target == 'varR_LicenseChoices' else 'Assign')
        sub(sub(item, 'value'), 'elementReference', ref)
    sub(sub(a, 'connector'), 'targetReference', 'LoopThroughMyLicenses')
    insert_first(root, a, 'assignments')
    for name, coll, desc in [('varR_LicenseChoice', 'false', 'One license as it shows in the license list.'),
                             ('varR_LicenseChoices', 'true', 'The license list: each license with its type in the '
                                                             'page\'s language and its number.')]:
        v = ET.Element(Q('variables'))
        sub(v, 'name', name)
        sub(v, 'description', desc)
        sub(v, 'dataType', 'SObject')
        sub(v, 'isCollection', coll)
        sub(v, 'isInput', 'false')
        sub(v, 'isOutput', 'false')
        sub(v, 'objectType', 'BusinessLicense')
        insert_first(root, v, 'variables')
    for name, loop, tf, desc in [
            ('forT_LicenseChoiceLabel', 'LoopThroughMyLicenses', 'forT_MyLicenseTypeShown',
             'How a license shows in the license list: its type in the page\'s language and its license number.'),
            ('forT_LoopLicenseChoiceLabel', 'LoopThroughLicenses', 'forT_LicenseTypeShown',
             'The license being checked as it shows in the license list, to match the one chosen.')]:
        insert_first(root, label_formula(name, loop, tf, desc), 'formulas')
    for d in root.findall(Q('dynamicChoiceSets')):
        if d.findtext(Q('name')) == 'choice_Licenses':
            d.find(Q('collectionReference')).text = 'varR_LicenseChoices'
    print('  Affidavit: license list built in memory with translated labels')
    return True


def add_license_names(root, api):
    loops, replacements = LICENSE_NAMES[api]
    if element(root, 'formulas', loops[0][1]) is not None:
        return False
    changed = add_affidavit_list(root) if api == AFFIDAVIT_LIST else False
    add_choices(root, 'choice_LicenseType', LICENSE_TYPES)
    for loop, name in loops:
        typ = f'{{!{loop}.RegulatoryAuthorizationType.Name}}'
        cases = ', '.join(f'"{v}", {{!{choice_name("choice_LicenseType", l)}}}' for v, l in LICENSE_TYPES)
        f = ET.Element(Q('formulas'))
        sub(f, 'name', name)
        sub(f, 'description', 'The license\'s type in the language the portal is shown in (the choice of that name); '
                              'its record name if the type has no choice.')
        sub(f, 'dataType', 'String')
        sub(f, 'expression', f'CASE({typ}, {cases}, {{!{loop}.Name}})')
        insert_first(root, f, 'formulas')
    for fname, old, new in replacements:
        f = element(root, 'formulas', fname)
        expr = f.find(Q('expression'))
        assert old in expr.text, (api, fname, old)
        expr.text = expr.text.replace(old, new)
    print(f'  {api}: licenses show their translated type and number')
    return True


def add_record_lookup(root, field, obj, name, label, before, uses):
    """Puts a lookup by the chosen name in front of `before`; `uses` take its Id. False if it is already there."""
    if has_lookup(root, name):
        return False
    for t in root.iter(Q('targetReference')):
        if t.text == before:
            t.text = name
    insert_lookup(root, lookup_element(name, label, obj, 'Name', field, before))
    for el_name, el_field in uses:
        el = next(e for e in root if e.findtext(Q('name')) == el_name)
        for item in list(el.findall(Q('filters'))) + list(el.findall(Q('inputAssignments'))):
            if item.findtext(Q('field')) == el_field:
                item.find(Q('value')).find(Q('elementReference')).text = name + '.Id'
    print(f'  {name}: finds {obj} by the chosen name, before {before}')
    return True


def add_default_lookup(root, field, obj, id_var, name, label):
    """Runs a lookup of the default record first and defaults the dropdown to its English name."""
    if has_lookup(root, name):
        return False
    start = root.find(Q('start')).find(Q('connector')).find(Q('targetReference'))
    insert_lookup(root, lookup_element(name, label, obj, 'Id', id_var, start.text))
    start.text = name
    for fl in root.iter(Q('fields')):
        if fl.findtext(Q('name')) == field:
            fl.find(Q('defaultValue')).find(Q('elementReference')).text = name + '.Name'
    print(f'  {name}: {field} defaults to the name of {id_var}')
    return True


if __name__ == '__main__':
    for api in LICENSE_NAMES:
        CONVERT.setdefault(api, {})
    for api, sets in CONVERT.items():
        convert(api, sets)
