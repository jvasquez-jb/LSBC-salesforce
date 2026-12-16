"""Generate LSBC record pages in the format of AccountRecordPage
(header + two equal columns: Details|History left; object tabs, Files|Notes|Chatter, Activities right)."""
import json, os, sys
from xml.sax.saxutils import escape

OUT = sys.argv[1]
DESCRIBE = sys.argv[2]

def caps(obj):
    d = json.load(open(os.path.join(DESCRIBE, obj + '.json')))['result']
    rels = {c['relationshipName'] for c in d['childRelationships'] if c['relationshipName']}
    return {'act': 'ActivityHistories' in rels and obj not in NO_NOTES, 'hist': 'Histories' in rels and obj not in NO_HISTORY_LIST,
            'feed': d.get('feedEnabled', False), 'rels': rels}

NO_NOTES = {'DocumentChecklistItem', 'RecordAlert'}
# Field history is tracked on checklist items, but Salesforce offers no history related list for them (use a report).
NO_HISTORY_LIST = {'DocumentChecklistItem'}
FRONT_TABS = {'Relationships', 'Exams and Accommodations'}
PERSON = ('{!Record.IsPersonAccount}', 'true')
BUSINESS = ('{!Record.IsPersonAccount}', 'false')
SCHOOL = ('{!Record.RecordType.DeveloperName}', 'School')

# Lists shared by several pages. ('ADV', list) is the list from the page layout shown as an enhanced list, which shows
# every layout column (a plain related list shows only four). Fees, payments and checklist items can't be dynamic lists: Fees isn't
# enabled for them, a dynamic list can't show a payment's number, and checklist lists show Document Type Name (the label). Their columns are set on each layout.
CHECKLIST = ('ADV', 'DocumentChecklistItemPR')
FEES = ('ADV', 'RegulatoryTrxnFees')

# object: (label, description, actions, [ (tab title, [(relatedList, visibility)]) ])
PAGES = {
 'BusinessLicense': ('Business License Record Page',
   'Staff view of a license or permit: its details and history, the applications made against it, and its fees. Header: Print License and Mark Printed while the license is Ready to Print.',
   # Print License and Mark Printed show only while the license waits to print (Active, print requested, not printed since),
   # the rule the Licenses Ready to Print list uses; both still leave out a holder with an active stop code.
   ['Edit', ('CustomButton.BusinessLicense.PrintLicense', ('{!Record.IsReadyToPrint__c}', 'true')),
    ('BusinessLicense.MarkPrinted', ('{!Record.IsReadyToPrint__c}', 'true'))],
   [('Applications', [('IndividualApplicationPermit', None), ('BusinessLicenseApplicationPermit', None)]),
    ('Fees', [(FEES, None)])]),
 'IndividualApplication': ('Individual Application Record Page',
   'Staff view of an application from a person: its details, document checklist and fees.',
   ['IndividualApplication.Decide', 'IndividualApplication.UploadDocuments', 'IndividualApplication.PlaceOnHold', 'IndividualApplication.ReleaseHold', 'EditIARecord', 'IndividualApplication.GenerateLetter'],
   [('Checklist', [(CHECKLIST, None)]),
    ('Fees', [(FEES, None)])]),
 'BusinessLicenseApplication': ('Business License Application Record Page',
   'Staff view of an application for an establishment or school: its details, document checklist and fees.',
   ['BusinessLicenseApplication.Decide', 'BusinessLicenseApplication.UploadDocuments', 'BusinessLicenseApplication.PlaceOnHold', 'BusinessLicenseApplication.ReleaseHold', 'EditRecord', 'BusinessLicenseApplication.GenerateLetter'],
   [('Checklist', [(CHECKLIST, None)]),
    ('Fees', [(FEES, None)])]),
 'RegulatoryTrxnFee': ('Regulatory Transaction Fee Record Page',
   'Staff view of a fee: what is owed, its items by year, and how much is paid.',
   ['Edit'],
   [('Fee Items', [('RegulatoryTrxnFeeItems', None)])]),
 'RegulatoryTrxnFeeItem': ('Regulatory Transaction Fee Item Record Page',
   'Staff view of one fee line: its year and the payments allocated to it. Change Year moves it to another license year.',
   ['Edit', 'RegulatoryTrxnFeeItem.ChangeYear'],
   [('Payment Allocations', [('PaymentAllocations__r', None)])]),
 'Payment__c': ('Payment Record Page',
   'Staff view of a payment received: amount, how it is split across fees, and any refund.',
   ['Payment__c.Refund', 'Edit'],
   [('Allocations', [('Allocations__r', None)])]),
 'PaymentAllocation__c': ('Payment Allocation Record Page',
   'Staff view of one share of a payment applied to a fee line. Deleting it re-totals the fee it paid. Reverse Allocation (Finance) takes it back off the fee with a reason.',
   ['PaymentAllocation__c.ReverseAllocation', 'Edit', 'Delete'],
   [('Reversals', [('Reversals__r', None)])]),
 'RegulatoryCodeViolation': ('Regulatory Code Violation Record Page',
   'Staff view of a violation: who is cited, its fee and its documents.',
   ['Edit'],
   [('Fees', [(FEES, None)]),
    ('Checklist', [(CHECKLIST, None)])]),
 'PublicComplaint': ('Public Complaint Record Page',
   'Staff view of a complaint: the Cases working it and the people involved.',
   ['Edit'],
   [('Cases', [('ComplaintCaseComplaint', None)]),
    ('Participants', [('PublicComplaintParticipants', None)])]),
 'Case': ('Case Record Page',
   'Staff view of a Case: complaints, violations, documents and comments; emails are in Activities. Header: New Violation, Record Complaint, and Apply Address Change or Apply Name Change on a case of that type.',
   # Apply Address Change and Apply Name Change show only on a case of their own type.
   ['Edit', 'Case.NewViolation', 'Case.RecordComplaint', ('Case.ApplyAddressChange', ('{!Record.Type}', 'Address Change')),
    ('Case.ApplyNameChange', ('{!Record.Type}', 'Name Change'))],
   [('Complaints', [('ComplaintCaseCase', None)]),
    ('Violations', [('Violations__r', None)]),
    # Case's checklist list can't go on its page layout (Salesforce rejects it), so it is a dynamic list.
    ('Checklist', [(('DYN', 'DocumentChecklistItemPR', 'Document Checklist Items', ['Name', 'DocumentTypeName__c', 'Status', 'IsRequired']), None)]),
    ('Comments', [('CaseComments', None)])]),
 'RecordAlert': ('Record Alert Record Page',
   'Staff view of a stop code (hold): its category, holder, and when it started and ended. 12/31/4000 means no end date.',
   ['RecordAlert.EndStopCode', 'Edit'], []),
 'PersonExamination': ('Person Examination Record Page',
   'Staff view of one examination attempt: result, date and documents.',
   ['Edit'],
   [('Checklist', [(CHECKLIST, None)])]),
 'TrainingCourseParticipant': ('Training Course Participant Record Page',
   'Staff view of a student enrollment at a school, with its hours.',
   ['Edit'], []),
 'Accreditation': ('Accreditation Record Page',
   'Staff view of an approval or bond: school status, surety bonds, and CE provider and credential evaluator approvals by year.',
   ['Edit'], []),
 'CourseOffering': ('Course Offering Record Page',
   "Staff view of a school's program: approved hours, enrolled students and student applications.",
   ['Edit'],
   [('Students', [('TCPCourseOffering', None)]),
    ('Student Applications', [('StudentApplications__r', None)]),
    ('Checklist', [(CHECKLIST, None)])]),
 'DocumentChecklistItem': ('Document Checklist Item Record Page',
   'Staff view of one required document: its status, the file, and Board comments.',
   ['Edit'], []),
 'Account': ('Account Record Page',
   'Staff view of a person or business: licenses, applications, fees and payments, stop codes, violations and Cases, and the course offerings of a school. Person and business accounts see the related lists that apply to them.',
   ['Edit', ('Account.ReviewPortalSignUp', ('{!Record.PortalSignUpStatus__pc}', 'Pending Approval')), ('Account.NewApplication', PERSON), 'Account.NewLicense', 'Account.RecordPayment', 'Account.GenerateLetter', 'Account.AddStopCode', ('Account.NewViolationPractitioner', PERSON), ('Account.NewViolationEstablishment', BUSINESS)],
   [('Relationships', [('PersonAccountContactRelations', PERSON), ('AccountContactRelations', BUSINESS)]),
    ('Exams and Accommodations', [(('DYN', 'PersonPersonExamContact', 'Person Examinations', ['Name', 'Examination', 'ExaminationDate', 'AttemptNumber__c', 'Result'], ['New']), PERSON),
                                  (('DYN', 'PersonDisabilities', 'Accommodation Requests', ['Name', 'Status', 'Accommodations__c', 'IsAccommodationRequired'], ['New']), PERSON),
                                  (('FLOW', 'ScreenFlowAccountPersonLanguages'), PERSON)]),
    ('Licenses', [('BusinessLicenses', BUSINESS), (('DYN', 'Accreditations', 'Accreditations', ['Name', 'Type', 'AccreditingBody', 'Status', 'EffectiveTo'], ['New']), BUSINESS), (('DYN', 'BusinessLicenses', 'Licenses', ['Name', 'Identifier', 'RegulatoryAuthorizationType', 'Status', 'PeriodEnd']), PERSON)]),
    ('Applications', [(('DYN', 'IndividualApplicationAccount', 'Individual Applications', ['Name', 'LicenseType', 'ApplicationType', 'Status', 'AppliedDate']), PERSON),
                      (('DYN', 'BusinessLicenseApplicationAccount', 'Business License Applications', ['Name', 'LicenseType', 'ApplicationType', 'Status', 'AppliedDate']), BUSINESS)]),
    ('Fees and Payments', [(FEES, None), (('ADV', 'PaymentsReceived__r'), None)]),
    # Stop codes as a read-only table for every desk (ScreenFlowAccountStopCodes, from stopcodes.py; a desk that can't read
    # stop codes sees a short message), then the alert card for OmniStudio users (CARD_RULE).
    ('Stop Codes', [(('FLOW', 'ScreenFlowAccountStopCodes'), None), ('ALERTCARD', None)]),
    ('Training', [(('DYN', 'PersonTCPContact', 'Training Course Participants', ['Name', 'CourseOffering', 'EntryType__c', 'TotalHours', 'StartDate', 'EndDate', 'ReceivedDate__c'], ['New'], ('StartDate', 'Descending')), PERSON),
                  (('DYN', 'CourseOfferings__r', 'Course Offerings', ['Name', 'Description', 'ApprovedHours__c', 'StartDate', 'EndDate'], ['New']), SCHOOL)]),
    ('Violations', [('PractitionerViolations__r', PERSON), ('EstablishmentViolations__r', BUSINESS)]),
    ('Cases', [('Cases', None)])]),
}

class Page:
    def __init__(self, obj):
        self.obj = obj; self.n = {}; self.regions = []
    def ident(self, comp):
        base = comp.replace(':', '_')
        self.n[base] = self.n.get(base, 0) + 1
        return base if self.n[base] == 1 else f'{base}{self.n[base]}'
    def comp(self, name, props=(), vis=None, value_lists=None):
        x = '        <itemInstances>\n            <componentInstance>\n'
        for k, vals in (value_lists or {}).items():
            x += f'                <componentInstanceProperties>\n                    <name>{k}</name>\n                    <valueList>\n'
            for v in vals:
                v, iv = v if isinstance(v, tuple) else (v, None)
                x += f'                        <valueListItems>\n                            <value>{escape(v)}</value>\n'
                if iv:
                    x += ('                            <visibilityRule>\n                                <criteria>\n'
                          f'                                    <leftValue>{iv[0]}</leftValue>\n                                    <operator>EQUAL</operator>\n'
                          f'                                    <rightValue>{iv[1]}</rightValue>\n                                </criteria>\n                            </visibilityRule>\n')
                x += '                        </valueListItems>\n'
            x += '                    </valueList>\n                </componentInstanceProperties>\n'
        for k, v in props:
            x += f'                <componentInstanceProperties>\n                    <name>{k}</name>\n                    <value>{escape(v)}</value>\n                </componentInstanceProperties>\n'
        x += f'                <componentName>{name}</componentName>\n                <identifier>{self.ident(name)}</identifier>\n'
        if vis:
            x += ('                <visibilityRule>\n                    <criteria>\n'
                  f'                        <leftValue>{vis[0]}</leftValue>\n                        <operator>EQUAL</operator>\n'
                  f'                        <rightValue>{vis[1]}</rightValue>\n                    </criteria>\n                </visibilityRule>\n')
        return x + '            </componentInstance>\n        </itemInstances>\n'
    def region(self, name, items, typ='Facet'):
        self.regions.append(f'    <flexiPageRegions>\n{"".join(items)}        <name>{name}</name>\n        <type>{typ}</type>\n    </flexiPageRegions>\n')
    def related(self, rl, vis=None, override='NONE'):
        return self.comp('force:relatedListSingleContainer', [
            ('parentFieldApiName', f'{self.obj}.Id'), ('relatedListApiName', rl),
            ('relatedListComponentOverride', override), ('rowsToDisplay', '10'), ('showActionBar', 'true')], vis)
    def flow(self, name, vis=None):
        # A screen flow on the page, given the record's Id as recordId.
        args = '[{"label":"recordId","dataType":"String","supportsRecordId":true,"value":"{!Record.Id}"}]'
        return self.comp('flowruntime:interview', [('flowArguments', args), ('flowLayout', 'oneColumn'), ('flowName', name)], vis)
    def dynamic(self, spec, vis=None):
        # A dynamic list shows the actions of the same list on the page layout. A list that can't be on the
        # layout gets its actions here (a fifth item, e.g. ['New']), or it shows no New button. Salesforce never shows
        # New on a person account's Licenses (Organization) list, so licenses are added with the New License action.
        # An optional sixth item sorts the list: (field, 'Ascending' or 'Descending').
        _, rl, label, fields, *rest = spec
        acts = rest[0] if rest else None
        sort_field, sort_order = rest[1] if len(rest) > 1 else ('__DEFAULT__', 'Default')
        lists = {'relatedListFieldAliases': fields}
        if acts:
            lists = {'actionNames': acts, **lists}
        return self.comp('lst:dynamicRelatedList', [
            ('maxRecordsToDisplay', '10'), ('parentFieldApiName', f'{self.obj}.Id'),
            ('relatedListApiName', rl), ('relatedListDisplayType', 'ADVGRID'), ('relatedListLabel', label),
            ('showActionBar', 'true'), ('sortFieldAlias', sort_field), ('sortFieldOrder', sort_order)], vis,
            value_lists=lists)
    def tab(self, title, body, active=None):
        p = [('active', active)] if active is not None else []
        return self.comp('flexipage:tab', p + [('body', body), ('title', title)])
    def tabset(self, facet, vis=None):
        return self.comp('flexipage:tabset', [('label', 'Tabs'), ('tabs', facet)], vis)

# Pages whose Details tab shows the layout's sections as field sections instead of the layout panel, so a section
# can be hidden record by record: {object: {section label: (booleanFilter, [(left value, right value), ...])}}.
# Public Complaint: the complainant shows only when the complaint isn't confidential or the user may see it.
SECTION_RULES = {
    # Case: the requested address shows only on an Address Change case.
    'Case': {'Address Change': ('1', [('{!Record.Type}', 'Address Change')]),
             # The requested name shows only on a Name Change case.
             'Name Change': ('1', [('{!Record.Type}', 'Name Change')]),
             # The complainant shows unless the complaint is confidential; holders of View Confidential Complainant
             # always see it, and a case that isn't a complaint shows it as usual.
             'Complainant': ('1 OR 2 OR 3', [('{!Record.IsComplainantConfidential__c}', 'false'),
                                             ('{!$Permission.CustomPermission.ViewConfidentialComplainant}', 'true'),
                                             ('{!Record.Type}', 'NE', 'Complaint')])},
    'PublicComplaint': {'Complainant': ('1 OR 2', [('{!Record.IsReporterConfidential}', 'false'),
                                                   ('{!$Permission.CustomPermission.ViewConfidentialComplainant}', 'true')])},
}

# Components hidden record by record: {object: (booleanFilter, [(left, operator, right), ...])}, applied to the
# Details panel and the Files list. Accommodation documentation (health information) shows only to holders of
# View Accommodation Documents; other checklist items show as usual.
HIDE_RULES = {
    'DocumentChecklistItem': ('1 OR 2', [('{!Record.Name}', 'NE', 'Documentation for Disability Related Needs'),
                                         ('{!$Permission.CustomPermission.ViewAccommodationDocuments}', 'EQUAL', 'true')]),
}

# The same rule on the header: without View Accommodation Documents, the accommodation documentation item shows no
# Status and no Edit, only a note saying who can open it (NOTE_RULES).
HEADER_HIDE = {'DocumentChecklistItem'}
# Pages with a Path (status chevrons) under the header; the Paths themselves come from paths.py. Document
# Checklist Item, Business License and Regulatory Trxn Fee can't have one (Salesforce refuses the object).
PATH_OBJECTS = {'IndividualApplication', 'BusinessLicenseApplication', 'Case', 'PublicComplaint', 'RegulatoryCodeViolation'}
NOTE_RULES = {
    'DocumentChecklistItem': ('<p>This is accommodation documentation (health information). Only the Testing and Reciprocity '
                              'desks, Program Managers and administrators can open or change it.</p>',
                              ('1 AND 2', [('{!Record.Name}', 'EQUAL', 'Documentation for Disability Related Needs'),
                                           ('{!$Permission.CustomPermission.ViewAccommodationDocuments}', 'EQUAL', 'false')])),
}
# Stop codes need the user permission Record Alert Access (security.py gives it to the desks that read stop codes).
# Without it the Alerts box and the Stop Codes tab would show an access error, so they are hidden.
ALERT_RULE = ('1', [('{!$Permission.StandardPermission.FSCAlertFrameworkUserAccess}', 'EQUAL', 'true')])
# The alert card (header Alerts box and Stop Codes tab) also needs an OmniStudio seat and read access to the card's
# definition, which only administrators have (OmniStudio Designer): staff would see an access error, so it shows only to
# OmniStudio users who may read stop codes. Stop codes are on a stop code's holder through WhatId, which Salesforce
# offers no related list for.
CARD_RULE = ('(1 OR 2) AND 3', [('{!$Permission.StandardPermission.OmniStudioRuntime}', 'EQUAL', 'true'),
                                ('{!$Permission.StandardPermission.OmniStudioDesigner}', 'EQUAL', 'true'),
                                ALERT_RULE[1][0]])
TAB_RULES = {}

def with_rule(comp, rule):
    """Adds a several-criteria visibility rule to a component built by Page.comp."""
    crit = ''.join('                    <criteria>\n'
                   f'                        <leftValue>{escape(l)}</leftValue>\n                        <operator>{op}</operator>\n'
                   f'                        <rightValue>{escape(r)}</rightValue>\n                    </criteria>\n' for l, op, r in rule[1])
    bf = f'                    <booleanFilter>{rule[0]}</booleanFilter>\n' if len(rule[1]) > 1 else ''  # one filter: none
    vis = f'                <visibilityRule>\n{bf}{crit}                </visibilityRule>\n'
    return comp.replace('            </componentInstance>\n', vis + '            </componentInstance>\n', 1)

def layout_sections(p, obj):
    """The object's page layout as Dynamic Forms field sections, with SECTION_RULES visibility."""
    import glob
    import re as _re
    path = sorted(glob.glob(os.path.join(os.path.dirname(OUT.rstrip('/')), 'layouts', f'{obj}-*.layout-meta.xml')))[0]
    lay = open(path).read()
    out = []
    for si, sec in enumerate(_re.findall(r'<layoutSections>(.*?)</layoutSections>', lay, _re.S)):
        label = _re.search(r'<label>([^<]*)</label>', sec).group(1)
        cols = _re.findall(r'<layoutColumns>(.*?)</layoutColumns>', sec, _re.S)
        fields = [[(f, b) for b, f in _re.findall(r'<behavior>(\w+)</behavior>\s*<field>([\w.]+)</field>', c)] for c in cols]
        if not any(fields):
            continue
        col_items = []
        for ci, flds in enumerate(fields):
            facet = f'Facet-{obj}-s{si}c{ci}'
            items = ''.join(
                '        <itemInstances>\n            <fieldInstance>\n                <fieldInstanceProperties>\n'
                '                    <name>uiBehavior</name>\n'
                f'                    <value>{"readonly" if b == "Readonly" else "required" if b == "Required" else "none"}</value>\n'
                '                </fieldInstanceProperties>\n'
                f'                <fieldItem>Record.{f}</fieldItem>\n                <identifier>Record{f.replace(".", "")}Field</identifier>\n'
                '            </fieldInstance>\n        </itemInstances>\n' for f, b in flds)
            p.regions.append(f'    <flexiPageRegions>\n{items}        <name>{facet}</name>\n        <type>Facet</type>\n    </flexiPageRegions>\n')
            col_items.append(p.comp('flexipage:column', [('body', facet)]))
        cols_facet = f'Facet-{obj}-s{si}'
        p.region(cols_facet, col_items)
        comp = p.comp('flexipage:fieldSection', [('columns', cols_facet), ('horizontalAlignment', 'false'), ('label', label)])
        rule = SECTION_RULES.get(obj, {}).get(label)
        if rule:
            # A criterion is (left, right), meaning EQUAL, or (left, operator, right).
            crit = ''.join('                    <criteria>\n'
                           f'                        <leftValue>{escape(c[0])}</leftValue>\n                        <operator>{"EQUAL" if len(c) == 2 else c[1]}</operator>\n'
                           f'                        <rightValue>{c[-1]}</rightValue>\n                    </criteria>\n' for c in rule[1])
            bf = f'                    <booleanFilter>{rule[0]}</booleanFilter>\n' if len(rule[1]) > 1 else ''
            vis = f'                <visibilityRule>\n{bf}{crit}                </visibilityRule>\n'
            comp = comp.replace('            </componentInstance>\n', vis + '            </componentInstance>\n', 1)
        out.append(comp)
    return out

def build(obj):
    label, desc, actions, tabs = PAGES[obj]
    c = caps(obj); p = Page(obj)
    for t, lists in tabs:
        for rl, _ in lists:
            name_ = rl[1] if isinstance(rl, tuple) else rl
            assert name_ == 'ALERTCARD' or (isinstance(rl, tuple) and rl[0] == 'FLOW') or name_ in c['rels'], f'{obj}: no related list {name_}'
    header = [p.comp('force:highlightsPanel', [('collapsed', 'false'), ('enableActionsConfiguration', 'true'),
        ('enableActionsInNative', 'true'), ('hideChatterActions', 'true'), ('hideSlackAction', 'false'),
        ('numVisibleActions', '7')], value_lists={'actionNames': actions})]
    if obj in HEADER_HIDE:
        header = [with_rule(header[0], HIDE_RULES[obj])]
    if obj in PATH_OBJECTS:
        header.append(p.comp('runtime_sales_pathassistant:pathAssistant', []))
    if obj in NOTE_RULES:
        text, rule = NOTE_RULES[obj]
        header.append(with_rule(p.comp('flexipage:richText', [('decorate', 'true'), ('richTextValue', text)]), rule))
    if obj == 'Account':
        header.append(with_rule(p.comp('runtime_omnistudio:flexcard', [
            ('exposedAttributes', '{"Limit":"3","ChildLimit":"5","AggregateAlerts":false}'),
            ('flexcardName', 'ServiceExcellenceAlertCard')]), CARD_RULE))
    p.region('header', header, 'Region')
    left = []
    if obj == 'Account':
        p.region('duplicatesTabContent', [p.comp('runtime_sales_merge:mergeCandidatesPreviewCard', [('displayOption', 'BOTH')])])
        p.region('duplicatesTabs', [p.tab('Duplicates', 'duplicatesTabContent')])
        # Business accounts only: no duplicate rule covers person accounts, so the card would only say so.
        left.append(p.tabset('duplicatesTabs', BUSINESS))
    detail = layout_sections(p, obj) if obj in SECTION_RULES else [p.comp('force:detailPanel')]
    if obj in HIDE_RULES:
        detail = [with_rule(c, HIDE_RULES[obj]) for c in detail]
    p.region('detailTabContent', detail)
    main = [p.tab('Standard.Tab.detail', 'detailTabContent', 'true')]
    # History is the record's field history (who changed which field, from what to what). Calls, tasks and
    # emails stay in the Activities panel on the right.
    hist = 'Histories' if c['hist'] else None
    if hist:
        p.region('historyTabContent', [p.related(hist)])
        main.append(p.tab('History', 'historyTabContent', 'false'))
    p.region('maintabs', main)
    left.append(p.tabset('maintabs'))
    p.region('leftcol', left, 'Region')
    right = []
    if tabs:
        ts = []
        # Relationships and Exams and Accommodations sit first but don't open by default.
        first = next((i for i, (t, _) in enumerate(tabs) if t not in FRONT_TABS), 0)
        for i, (title, lists) in enumerate(tabs):
            body = ''.join(w for w in title.title() if w.isalnum()) + 'TabContent'
            body = body[0].lower() + body[1:]
            p.region(body, [with_rule(p.comp('runtime_omnistudio:flexcard', [
                ('exposedAttributes', '{"Limit":"25","ChildLimit":"5","AggregateAlerts":false}'),
                ('flexcardName', 'ServiceExcellenceAlertCard')]), CARD_RULE) if rl == 'ALERTCARD'
                else p.flow(rl[1], vis) if isinstance(rl, tuple) and rl[0] == 'FLOW'
                else p.related(rl[1], vis, 'ADVGRID') if isinstance(rl, tuple) and rl[0] == 'ADV'
                else p.dynamic(rl, vis) if isinstance(rl, tuple) else p.related(rl, vis) for rl, vis in lists])
            t = p.tab(title, body, 'true' if i == first else None)
            ts.append(with_rule(t, TAB_RULES[(obj, title)]) if (obj, title) in TAB_RULES else t)
        p.region('objectTabs', ts)
        right.append(p.tabset('objectTabs'))
    if obj == 'RecordAlert':
        p.region('rightcol', right, 'Region')
        return finish(p, obj, label, desc)
    files = p.related('AttachedContentDocuments')
    p.region('filesTabContent', [with_rule(files, HIDE_RULES[obj]) if obj in HIDE_RULES else files])
    if obj not in NO_NOTES:
        p.region('notesTabContent', [p.related('AttachedContentNotes')])
    ft = [p.tab('Files', 'filesTabContent', 'true')]
    if obj not in NO_NOTES:
        ft.append(p.tab('Notes', 'notesTabContent'))
    if c['feed']:
        p.region('chatterTabContent', [p.comp('forceChatter:recordFeedContainer')])
        ft.append(p.tab('Chatter', 'chatterTabContent'))
    p.region('filesTabs', ft)
    right.append(p.tabset('filesTabs'))
    if c['act']:
        p.region('activityTabContent', [p.comp('runtime_sales_activities:activityPanel', [('showLegacyActivityComposer', 'false')])])
        p.region('sidebartabs', [p.tab('Activities', 'activityTabContent', 'true')])
        right.append(p.tabset('sidebartabs'))
    p.region('rightcol', right, 'Region')
    return finish(p, obj, label, desc)

def finish(p, obj, label, desc):
    name = obj.replace('__c', '') + 'RecordPage'
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">\n'
           f'    <description>{escape(desc)}</description>\n' + ''.join(p.regions) +
           f'    <masterLabel>{label}</masterLabel>\n    <sobjectType>{obj}</sobjectType>\n'
           '    <template>\n        <name>flexipage:recordHomeTwoColEqualHeaderTemplateDesktop</name>\n    </template>\n'
           '    <type>RecordPage</type>\n</FlexiPage>\n')
    open(os.path.join(OUT, name + '.flexipage-meta.xml'), 'w').write(xml)
    return name

# Optional third argument: comma-separated objects to build (default: all).
ONLY = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else set(PAGES)
for o in PAGES:
    if o in ONLY:
        print(o, build(o))
