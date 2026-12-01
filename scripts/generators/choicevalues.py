"""Keeps the portal forms' logic and saved values in English when an applicant uses the portal in Spanish or Vietnamese.

A radio button or checkbox group hands the flow the *label* of the chosen option, and once the labels are translated
that label is Spanish or Vietnamese: "No, soy nuevo ante la Junta" instead of "No, I'm new to the Board". Every
decision, formula or saved value that tested or stored the English label would then go wrong.

So each choice field built on the flow's own choices gets a formula, forT_<FieldName>Value (the field's name without
underscores), that compares the answer with each choice resource (a choice resource follows the translation too) and
returns the English label, which is what the field returned before translation. Then:

- decisions, assignments, record creates and updates, subflow and action inputs, and other formulas use the formula
  instead of the field, so they keep seeing English;
- conditional visibility on screens keeps the field (a formula isn't reactive on the screen it reads) and compares it
  with the choice resource instead of the English label text (a rule that compares with a choice's stored value, such
  as "New", already works in every language and is left alone);
- display text keeps the field, so the applicant sees their own language.

Safe to run again: a field that already has its formula is left alone, and a reference already moved is not touched.
Run it after any generator or hand edit that rewrites a portal flow (schoolforms.py, disclaimer.py, or a Flow Builder
save).

Run: python3 -I scripts/generators/choicevalues.py [force-app/main/default]
"""
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

NS = 'http://soap.sforce.com/2006/04/metadata'
XSI = 'http://www.w3.org/2001/XMLSchema-instance'
ET.register_namespace('', NS)
ET.register_namespace('xsi', XSI)
Q = lambda t: f'{{{NS}}}{t}'

CHOICE_FIELD_TYPES = {'RadioButtons', 'MultiSelectCheckboxes', 'DropdownBox', 'MultiSelectPicklist'}
MULTI = {'MultiSelectCheckboxes', 'MultiSelectPicklist'}


def portal_flows(base):
    """Flows on the LSBC LPI site's pages and every subflow they call, sorted. Managed flows are skipped."""
    names = set()
    for view in glob.glob(os.path.join(base, 'experiences/LSBC_LPI1/views/*.json')):
        names.update(re.findall(r'"flowName"\s*:\s*"([^"]+)"', open(view).read()))
    todo, seen = [n for n in names if '__' not in n], set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        path = os.path.join(base, 'flows', name + '.flow-meta.xml')
        if not os.path.exists(path):
            continue
        seen.add(name)
        todo += re.findall(r'<flowName>([^<]+)</flowName>', open(path).read())
    return sorted(seen)


def quote(text):
    if '"' not in text:
        return f'"{text}"'
    if "'" not in text:
        return f"'{text}'"
    raise SystemExit(f'choice label has both quote marks: {text}')


def formula_name(field):
    return 'forT_' + field.replace('_', '') + 'Value'


def walk_fields(parent):
    for f in parent.findall(Q('fields')):
        yield f
        yield from walk_fields(f)


def patch(root):
    choices, stored = {}, {}
    for c in root.findall(Q('choices')):
        choices[c.findtext(Q('name'))] = c.findtext(Q('choiceText')) or ''
        stored[c.findtext(Q('name'))] = c.findtext(Q('value') + '/' + Q('stringValue'))
    formulas = {f.findtext(Q('name')): f for f in root.findall(Q('formulas'))}
    parents = {child: p for p in root.iter() for child in p}

    def inside(el, tag):
        while el in parents:
            el = parents[el]
            if el.tag == Q(tag):
                return True
        return False

    fields = []
    for screen in root.findall(Q('screens')):
        for f in walk_fields(screen):
            if f.findtext(Q('fieldType')) not in CHOICE_FIELD_TYPES:
                continue
            refs = [r.text for r in f.findall(Q('choiceReferences')) if r.text in choices]
            if refs:
                fields.append((f.findtext(Q('name')), f.findtext(Q('fieldType')), refs))

    added, moved, visibility, warnings = 0, 0, 0, []
    for name, ftype, refs in fields:
        fname = formula_name(name)
        labels = {choices[r]: r for r in refs}
        if fname not in formulas:
            if ftype in MULTI:
                expr = '{!' + name + '}'
                for r in sorted(refs, key=lambda r: -len(choices[r])):
                    expr = f'SUBSTITUTE({expr}, {{!{r}}}, {quote(choices[r])})'
                desc = ('The options ticked in ' + name + ', in English whatever language the portal is shown in. '
                        'Logic and saved values use this; screens show the field itself.')
            else:
                expr = '{!' + name + '}'
                for r in reversed(refs):
                    expr = f'IF({{!{name}}} = {{!{r}}}, {quote(choices[r])}, {expr})'
                desc = ('The option chosen in ' + name + ', in English whatever language the portal is shown in. '
                        'Logic and saved values use this; screens show the field itself.')
            el = ET.Element(Q('formulas'))
            for tag, text in (('name', fname), ('description', desc), ('dataType', 'String'), ('expression', expr)):
                ET.SubElement(el, Q(tag)).text = text
            children = list(root)
            existing = root.findall(Q('formulas'))
            if existing:
                at = children.index(existing[0])
            else:
                after = {'interviewLabel', 'isAdditionalPermissionRequiredToRun', 'isTemplate', 'label', 'loops',
                         'migratedFromWorkflowRuleName', 'orchestratedStages', 'processMetadataValues', 'processType',
                         'recordCreates', 'recordDeletes', 'recordLookups', 'recordRollbacks', 'recordUpdates',
                         'runInMode', 'screens', 'sourceTemplate', 'stages', 'start', 'startElementReference',
                         'status', 'steps', 'subflows', 'textTemplates', 'timeZoneSidKey', 'transforms',
                         'triggerOrder', 'variables', 'waits'}
                at = next(i for i, c in enumerate(children) if c.tag.split('}')[1] in after)
            root.insert(at, el)
            formulas[fname] = el
            added += 1

        token = '{!' + name + '}'
        for other, fel in formulas.items():
            if other == fname:
                continue
            expr = fel.find(Q('expression'))
            if expr is not None and token in (expr.text or ''):
                expr.text = expr.text.replace(token, '{!' + fname + '}')
                moved += 1
        for el in list(root.iter()):
            if el.tag not in (Q('elementReference'), Q('leftValueReference')) or el.text != name:
                continue
            if inside(el, 'visibilityRule'):
                cond = parents[el]
                right = cond.find(Q('rightValue'))
                sv = right.find(Q('stringValue')) if right is not None else None
                if sv is None:
                    continue
                target = labels.get(sv.text or '')
                if target is None and sv.text in {stored[r] for r in refs if stored[r] != choices[r]}:
                    continue
                if target is None:
                    warnings.append(f'{name}: visibility compares with "{sv.text}", which is no choice label')
                    continue
                right.remove(sv)
                ET.SubElement(right, Q('elementReference')).text = target
                visibility += 1
            elif inside(el, 'screens'):
                continue
            else:
                el.text = fname
                moved += 1
    return len(fields), added, moved, visibility, warnings


def main(base):
    total = 0
    for api in portal_flows(base):
        path = os.path.join(base, 'flows', api + '.flow-meta.xml')
        before = open(path).read()
        root = ET.fromstring(before.encode())
        n, added, moved, vis, warnings = patch(root)
        for w in warnings:
            print('  WARNING', api, w)
        if not (added or moved or vis):
            continue
        body = ET.tostring(root, encoding='unicode', short_empty_elements=False)
        open(path, 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n' + body + '\n')
        total += 1
        print(f'patched {api}: {n} choice fields, {added} formulas added, {moved} references moved, '
              f'{vis} visibility rules')
    print(total, 'flows patched')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'force-app/main/default')
