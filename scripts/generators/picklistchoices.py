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

Not converted: state and parish lists (names, the same in every language) and staff-only flows.

Run: python3 -I scripts/generators/picklistchoices.py   (safe to rerun: a converted choice set is gone)
"""
import os
import re
import xml.etree.ElementTree as ET

BASE = 'force-app/main/default/flows'

# (stored value, English label). The label is the API value, which the forms save (the field is restricted).
YES_NO = [('Yes', 'Yes'), ('No', 'No')]
GENDER = [('Male', 'Male'), ('Female', 'Female'), ('Nonbinary', 'Nonbinary'), ('Not Listed', 'Not Listed')]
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

CONVERT = {
    'ScreenFlowIndividualApplicationReciprocity': {'choice_YesNo': YES_NO},
    'SubflowApplicantDetails': {'choice_Gender': GENDER},
    'SubflowAccommodationRequest': {'choice_Accommodations': ACCOMMODATIONS},
    'SubflowSchoolsAttended': {'choice_EducationLevel': EDUCATION},
    'ScreenFlowCasePublicComplaint': {'choice_ComplaintType': COMPLAINT},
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
    if changed:
        body = ET.tostring(root, encoding='unicode', short_empty_elements=False)
        open(path, 'w', encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n' + body + '\n')


if __name__ == '__main__':
    for api, sets in CONVERT.items():
        convert(api, sets)
