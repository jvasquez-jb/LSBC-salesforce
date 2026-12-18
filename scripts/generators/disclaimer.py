"""Adds the fraud disclaimer to every screen of the portal application forms that no generator writes, and takes the
general upload limit out of the Documents screen's introduction.

The nine Apply forms (and the subflows whose screens the forms show: applicant details, accommodation request, exam
no-show notice, education, out-of-state licenses, documents, certification and payment) are maintained by hand
(flowkit.py, which wrote them, is not in this repo). The school forms get the same disclaimer from schoolforms.py.
The wording is the custom label ApplicationFraudDisclaimer, so the Board's approved text replaces the sample without
touching the flows. Each screen gets a display text field <prefix>_FraudDisclaimer at the foot, after its own fields.
Safe to run again: a screen that already has it is left alone.

Run: python3 -I scripts/generators/disclaimer.py force-app/main/default/flows
"""
import os
import sys
import xml.etree.ElementTree as ET

NS = 'http://soap.sforce.com/2006/04/metadata'
XSI = 'http://www.w3.org/2001/XMLSchema-instance'
ET.register_namespace('', NS)
ET.register_namespace('xsi', XSI)
Q = lambda t: f'{{{NS}}}{t}'

FLOWS = [
    'ScreenFlowIndividualApplicationReciprocity',
    'ScreenFlowIndividualApplicationRenewal',
    'ScreenFlowIndividualApplicationAffidavit',
    'ScreenFlowIndividualApplicationRetake',
    'ScreenFlowIndividualApplicationThreadingPermit',
    'ScreenFlowIndividualApplicationTemporaryPermit',
    'ScreenFlowBusinessLicenseApplicationShop',
    'ScreenFlowBusinessLicenseApplicationFacility',
    'ScreenFlowBusinessLicenseApplicationSchool',
    'SubflowDocumentChecklistUpload',
    'SubflowApplicationCertification',
    'SubflowApplicantDetails',
    'SubflowAccommodationRequest',
    'SubflowApplicationNoShowAcknowledgement',
    'SubflowSchoolsAttended',
    'SubflowOutOfStateLicenses',
    'SubflowApplicationPayment',
]
DISCLAIMER = '<p class="lsbc-disclaimer">{!$Label.ApplicationFraudDisclaimer}</p>'
LIMIT = '{!$Label.DocumentUploadFileLimit}'


def sub(parent, tag, text=None):
    el = ET.SubElement(parent, Q(tag))
    if text is not None:
        el.text = text
    return el


def patch_screens(root):
    added = 0
    for screen in root.findall(Q('screens')):
        fields = screen.findall(Q('fields'))
        if not fields:
            continue
        prefix = fields[0].findtext(Q('name')).split('_')[0]
        name = prefix + '_FraudDisclaimer'
        # a screen already carrying a disclaimer under another name (RT_ExamsFraudDisclaimer) is left alone
        if any((f.findtext(Q('name')) or '').endswith('FraudDisclaimer') for f in fields):
            continue
        f = ET.Element(Q('fields'))
        sub(f, 'name', name)
        sub(f, 'fieldText', DISCLAIMER)
        sub(f, 'fieldType', 'DisplayText')
        children = list(screen)
        screen.insert(children.index(fields[-1]) + 1, f)
        added += 1
    return added


def patch_upload_intro(root):
    """Takes the general upload limit out of the Documents screen's introduction. The upload component shows it, and
    only when a row on the screen takes the general file types: a photo row says JPG or PNG instead."""
    for formula in root.findall(Q('formulas')):
        if formula.findtext(Q('name')) != 'forT_Intro':
            continue
        expr = formula.find(Q('expression'))
        tail = f' & " " & {LIMIT}'
        if not expr.text.endswith(tail):
            return False
        text = expr.text[:-len(tail)]
        expr.text = text[1:-1] if text.startswith('(') and text.endswith(')') else text
        return True
    raise SystemExit('forT_Intro not found in SubflowDocumentChecklistUpload')


def main(outdir):
    for api in FLOWS:
        path = os.path.join(outdir, api + '.flow-meta.xml')
        tree = ET.parse(path)
        root = tree.getroot()
        n = patch_screens(root)
        limit = api == 'SubflowDocumentChecklistUpload' and patch_upload_intro(root)
        if not n and not limit:
            print('unchanged', api)
            continue
        body = ET.tostring(root, encoding='unicode', short_empty_elements=False)
        open(path, 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n' + body + '\n')
        print(f'patched {api}: {n} screens' + (', upload limit text removed' if limit else ''))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'force-app/main/default/flows')
