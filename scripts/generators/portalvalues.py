"""Application statuses and types as the portal shows them, in the page's language.

Picklist values are never translated (a translated value would reach the flows' logic), so each value the portal shows
has a custom label, PortalApplicationStatus<Value> or PortalApplicationType<Value> (spaces removed), translated in
data/translations/PortalText.csv. status_text() and type_text() return a flow formula that shows a value through its
label, and the value as stored when it has none (a value added later shows in English until it gets a label).

Used by applicationview.py (View Application) and, through a one-off patch, by the hand-maintained My Applications list
(ScreenFlowIndividualApplicationStatusList). On Hold uses the existing label PortalApplicationsOnHold.

Run python3 -I portalvalues.py <labels file> to add any missing label (English value = the picklist value); then
translations.py extract, fill the Spanish and Vietnamese in the sheet, and translations.py build.
"""
import sys

STATUSES = ['Submitted', 'Application Accepted', 'In Review', 'Inspection Phase', 'Approved', 'Approved with Conditions',
            'Denied', 'Canceled', 'Draft']
TYPES = ['New', 'Renewal', 'Duplicate', 'Affidavit', 'Retake', 'New Location', 'Reopening', 'New Ownership', 'Transfer',
         'Additional Training', 'National Exam', 'National Retake', 'Practical and State', 'Practical and State 1400 Hour',
         'Exam Retake', 'No Show', 'Start of Training']


def label_name(prefix, value):
    return prefix + ''.join(w[:1].upper() + w[1:] for w in value.split())


def _chain(ref, prefix, values, extra=()):
    expr = f'TEXT({ref})'
    pairs = [(v, label_name(prefix, v)) for v in values] + list(extra)
    for value, label in reversed(pairs):
        expr = f'IF(TEXT({ref}) = "{value}", {{!$Label.{label}}}, {expr})'
    return expr


def status_text(ref):
    """Formula: the application status in the page's language."""
    return _chain(ref, 'PortalApplicationStatus', STATUSES, [('On Hold', 'PortalApplicationsOnHold')])


def type_text(ref):
    """Formula: the application type in the page's language."""
    return _chain(ref, 'PortalApplicationType', TYPES)


if __name__ == '__main__':
    path = sys.argv[1]
    s = open(path, encoding='utf-8').read()
    added = []
    for prefix, values, what in [('PortalApplicationStatus', STATUSES, 'status'), ('PortalApplicationType', TYPES, 'type')]:
        for v in values:
            name = label_name(prefix, v)
            if f'<fullName>{name}</fullName>' in s:
                continue
            block = (f'    <labels>\n        <fullName>{name}</fullName>\n        <categories>Portal</categories>\n'
                     f'        <language>en_US</language>\n        <protected>false</protected>\n'
                     f'        <shortDescription>Application {what} {v}</shortDescription>\n        <value>{v}</value>\n    </labels>\n')
            s = s.replace('</CustomLabels>', block + '</CustomLabels>')
            added.append(name)
    open(path, 'w', encoding='utf-8').write(s)
    print('added', len(added), 'labels')
