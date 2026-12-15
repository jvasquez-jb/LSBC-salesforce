"""Generates ScreenFlowIndividualApplicationView.flow-meta.xml (portal label: Application). Usage: python3 -I applicationview.py <flows dir>

The portal page /view-application?applicationId=<Id> (View on My Applications) shows one of the signed-in applicant's own
Individual Applications, read only: the answers as entered, its documents and their status, and its fees and what is paid.

Portal users can't read Individual Application through the portal licence, so the flow runs in system context. Every
lookup is tied to the running user's person account: the application must be on it, or the page says it wasn't found.
Nothing staff-only is shown: decision reason, staff notes (Description), in-person verification, hold reason and date,
status before hold, evaluation agency and course offering links, and Amount Paid on the application.

To show another answer, add it to COMMON or to its record type in FIELDS below (API name, label as the applicant reads
it, kind), rerun this script, then translations.py extract and build. Kinds: text (text or picklist), bool, date,
datetime, number, multi (multi-select picklist: shown as stored).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc
from portalvalues import status_text, type_text

COMMON = [
    ('ApplicationType', 'Application type', 'text'),
    ('Status', 'Status', 'text'),
    ('AppliedDate', 'Submitted', 'datetime'),
    ('ReturnReason__c', 'Reason returned to you', 'text'),
    ('CertifiedName__c', 'Certified by', 'text'),
    ('CertifiedDateTime__c', 'Certified on', 'datetime'),
]
FIELDS = {
    'Reciprocity': [
        ('ApplicationPath__c', 'Application path', 'text'),
        ('OriginatingState__c', 'State of your first license', 'text'),
        ('InitiallyLicensedName__c', 'Name when first licensed', 'text'),
        ('Exams__c', 'Examinations', 'multi'),
        ('TookHandsOnPractical__c', 'Taken a hands-on practical exam', 'text'),
        ('LicenseByApprenticeship__c', 'License by apprenticeship, experience or online training', 'text'),
        ('HasNonTransferableLicenseType__c', 'License of a type the Board does not accept', 'text'),
        ('PriorLicenseAction__c', 'License ever suspended, revoked or denied', 'text'),
        ('DisclosureExplanation__c', 'Explanation', 'text'),
        ('IsLouisianaResident__c', 'Louisiana resident', 'bool'),
        ('NoShowFeeAcknowledged__c', 'No-show fee acknowledged', 'bool'),
    ],
    'NewLicensure': [
        ('PreviouslyLicensed__c', 'Previously licensed', 'bool'),
        ('PriorLicenseAction__c', 'License ever suspended, revoked or denied', 'text'),
        ('DisclosureExplanation__c', 'Explanation', 'text'),
        ('Exams__c', 'Examinations', 'multi'),
    ],
    'Renewal': [
        ('InitiallyLicensedName__c', 'Name when first licensed', 'text'),
        ('AffidavitRecipientState__c', 'Affidavit sent to (state)', 'text'),
        ('AffidavitMailingAddress__c', 'Affidavit mailing address', 'text'),
    ],
    'StudentRegistration': [
        ('ClassStartDate__c', 'Class start date', 'date'),
        ('EnrolledDate__c', 'Date enrolled', 'date'),
        ('AttendanceSchedule__c', 'Attendance schedule', 'text'),
        ('MondayHours__c', 'Monday hours', 'number'),
        ('TuesdayHours__c', 'Tuesday hours', 'number'),
        ('WednesdayHours__c', 'Wednesday hours', 'number'),
        ('ThursdayHours__c', 'Thursday hours', 'number'),
        ('FridayHours__c', 'Friday hours', 'number'),
        ('SaturdayHours__c', 'Saturday hours', 'number'),
        ('SundayHours__c', 'Sunday hours', 'number'),
        ('PreviouslyEnrolledInLouisiana__c', 'Previously enrolled in Louisiana', 'bool'),
        ('PriorEnrollmentExplanation__c', 'Prior enrollment', 'text'),
        ('TotalCompletedHours__c', 'Total completed hours', 'number'),
        ('CompletedDate__c', 'Date completed', 'date'),
        ('ContractualFeesStatus__c', 'Contractual fees', 'text'),
    ],
    'Examination': [
        ('Exams__c', 'Examinations', 'multi'),
        ('NoShowFeeAcknowledged__c', 'No-show fee acknowledged', 'bool'),
    ],
}
# The document kinds (Identification Document Type values): a portal label each, so the chosen kind reads in the page's language.
KINDS = ['DriversLicenseOrStateId', 'Passport', 'SocialSecurityCard', 'MilitaryId', 'BirthCertificate', 'UtilityBill', 'Lease',
         'BankStatement', 'CertificationOfHours', 'CertificationOfReciprocity', 'CertificationOfLicensure', 'NicScoreReport',
         'NicCertificate', 'MarriageCertificate', 'DivorceDecree', 'CourtOrder']

APP = 'GetApplication'
all_fields = sorted({f for f, _, _ in COMMON} | {f for rows in FIELDS.values() for f, _, _ in rows})


def money(x):
    """A currency amount as $1,234.50."""
    v = f'BLANKVALUE({x}, 0)'
    return (f'"$" & IF(FLOOR({v}) >= 1000, TEXT(FLOOR(FLOOR({v}) / 1000)) & "," & RIGHT("00" & TEXT(MOD(FLOOR({v}), 1000)), 3), '
            f'TEXT(FLOOR({v}))) & "." & RIGHT("0" & TEXT(ROUND(({v} - FLOOR({v})) * 100, 0)), 2)')


def mdy(d):
    return f'IF(ISBLANK({d}), "", TEXT(MONTH({d})) & "/" & TEXT(DAY({d})) & "/" & TEXT(YEAR({d})))'


def value_ref(field, kind):
    """The formula (or field) the row shows, created once per field."""
    if kind == 'multi':
        return f'{APP}.{field}'
    name = f'forT_V{field.replace("__c", "")}'
    if name in made:
        return name
    ref = f'{{!{APP}.{field}}}'
    # A picklist answer of Yes or No reads in the page's language, as the checkbox answers do; other values stay as stored.
    yes_no = (f'IF(TEXT({ref}) = "Yes", {{!$Label.PortalUploadYes}}, IF(TEXT({ref}) = "No", {{!$Label.PortalUploadNo}}, TEXT({ref})))')
    if field == 'Status':
        yes_no = status_text(ref)
    elif field == 'ApplicationType':
        yes_no = type_text(ref)
    expr = {'text': yes_no if field not in TEXT_FIELDS else ref,
            'bool': f'IF({ref}, {{!$Label.PortalUploadYes}}, {{!$Label.PortalUploadNo}})',
            'date': mdy(ref),
            'datetime': mdy(f'DATEVALUE({ref} - 6/24)'),
            'number': f'IF(ISBLANK({ref}), "", TEXT({ref}))'}[kind]
    formula(name, 'String', expr, f'{field} as the applicant reads it.')
    made.add(name)
    return name


TEXT_FIELDS = {'InitiallyLicensedName__c', 'DisclosureExplanation__c', 'AffidavitMailingAddress__c', 'PriorEnrollmentExplanation__c',
               'CertifiedName__c'}
made = set()


def row(prefix, field, label, kind, rt=None):
    ref = value_ref(field, kind)
    shown = f'{{!{ref}}}'
    conds = []
    if rt:
        conds.append(cond('GetRecordType.DeveloperName', 'EqualTo', STR(rt)))
    if kind != 'multi':
        has = 'forB_Has' + ref[len('forT_V'):]
        if has not in made:
            formula(has, 'Boolean', f'LEN({{!{ref}}}) > 0', f'{field} has a value to show.')
            made.add(has)
        conds.append(cond(has, 'EqualTo', BOOL(True)))
    else:
        conds.append(cond(f'{APP}.{field}', 'IsNull', BOOL(False)))
    vis = f'<visibilityRule><conditionLogic>and</conditionLogic>{"".join(conds)}</visibilityRule>'
    html = f'<p class="lsbc-answer"><b>{e(label)}:</b> {shown}</p>'
    return f'<fields><name>{prefix}_{field.replace("__c", "")}</name><fieldText>{e(html)}</fieldText><fieldType>DisplayText</fieldType>{vis}</fields>'


var('applicationId', 'String', 'The application to show, from the page address (?applicationId=).', inp=True)
var('varT_DocumentRows', 'String', 'One table row per document.')
var('varT_FeeRows', 'String', 'One table row per fee.')

lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'AccountId'], APP, first=True, sort=None)
lookup(APP, 'Get Application', 'IndividualApplication',
       [('Id', 'EqualTo', REF('applicationId')), ('AccountId', 'EqualTo', REF('GetRunningUser.AccountId'))],
       ['Id', 'Name', 'RecordTypeId', 'LicenseTypeId'] + all_fields, 'IsItTheirApplication', first=True, sort=None)
decision('IsItTheirApplication', 'Is It the Applicant\'s Own Application?', [
    ('Theirs', 'Yes', [cond('GetRunningUser.AccountId', 'IsNull', BOOL(False)), cond(f'{APP}.Id', 'IsNull', BOOL(False))], 'GetRecordType', 'and')],
    'NotFound')
lookup('GetRecordType', 'Get Record Type', 'RecordType', [('Id', 'EqualTo', REF(f'{APP}.RecordTypeId'))], ['Id', 'DeveloperName'],
       'GetLicenseType', first=True, sort=None)
lookup('GetLicenseType', 'Get License Type', 'RegulatoryAuthorizationType', [('Id', 'EqualTo', REF(f'{APP}.LicenseTypeId'))], ['Id', 'Name'],
       'GetDocuments', first=True, sort=None)

# Documents: original items only (extra files follow their item), with the kind chosen and the status
lookup('GetDocuments', 'Get Documents', 'DocumentChecklistItem',
       [('ParentRecordId', 'EqualTo', REF(f'{APP}.Id')), ('PrimaryChecklistItem__c', 'IsNull', BOOL(True))],
       ['Id', 'Name', 'Status', 'IsSentToBoard__c', 'IdentificationDocumentType__c'], 'LoopThroughDocuments', sort='CreatedDate')
loop('LoopThroughDocuments', 'Loop Through Documents', 'GetDocuments', 'AddDocumentRow', 'GetFees')
D = '{!LoopThroughDocuments.IdentificationDocumentType__c}'
kinds = ' & '.join(f'IF(INCLUDES({D}, "{k}"), {{!$Label.PortalDocumentKind{k}}} & "; ", "")' for k in KINDS)
formula('forT_DocumentKinds', 'String', kinds, 'The kinds of document the applicant chose for this item, in the page\'s language, each followed by "; ".')
formula('forT_DocumentStatus', 'String',
        'IF(TEXT({!LoopThroughDocuments.Status}) = "Accepted", {!$Label.PortalUploadStatusAccepted}, '
        'IF(TEXT({!LoopThroughDocuments.Status}) = "Rejected", {!$Label.PortalUploadStatusRejected}, '
        'IF(TEXT({!LoopThroughDocuments.Status}) = "Pending", {!$Label.PortalUploadStatusPending}, {!$Label.PortalUploadStatusNew})))',
        'The document\'s status in the page\'s language.')
formula('forT_DocumentRow', 'String',
        '"<tr><td>" & SUBSTITUTE({!LoopThroughDocuments.Name}, "<", "&lt;") & "</td><td>" & '
        'IF(LEN({!forT_DocumentKinds}) > 2, LEFT({!forT_DocumentKinds}, LEN({!forT_DocumentKinds}) - 2), "") & "</td><td>" & {!forT_DocumentStatus} & "</td></tr>"',
        'One document row: name, the kind chosen, status.')
assignment('AddDocumentRow', 'Add Document Row', [('varT_DocumentRows', 'Add', REF('forT_DocumentRow'))], 'LoopThroughDocuments')

# Fees on the application and what is paid
lookup('GetFees', 'Get Fees', 'RegulatoryTrxnFee', [('ParentRecordId', 'EqualTo', REF(f'{APP}.Id'))],
       ['Id', 'Name', 'Description', 'TotalFeeAmount', 'AmountPaid__c', 'Status'], 'LoopThroughFees', sort='CreatedDate')
loop('LoopThroughFees', 'Loop Through Fees', 'GetFees', 'AddFeeRow', 'ShowApplication')
F = 'LoopThroughFees'
formula('forC_FeeBalance', 'Currency', f'BLANKVALUE({{!{F}.TotalFeeAmount}}, 0) - BLANKVALUE({{!{F}.AmountPaid__c}}, 0)', 'What is still to pay on the fee.', scale=2)
formula('forT_FeeRow', 'String',
        f'"<tr><td>" & BLANKVALUE({{!{F}.Description}}, {{!$Label.PortalFeesFee}}) & "<br>" & {{!{F}.Name}} & "</td><td>" & {money("{!" + F + ".TotalFeeAmount}")}'
        f' & "</td><td>" & {money("{!" + F + ".AmountPaid__c}")} & "</td><td>" & '
        f'IF({{!forC_FeeBalance}} <= 0, {{!$Label.PortalFeesPaid}}, IF(TEXT({{!{F}.Status}}) = "PARTIALLY_PAID", '
        f'SUBSTITUTE({{!$Label.PortalFeesPartlyPaid}}, "{{0}}", {money("{!forC_FeeBalance}")}), {{!$Label.PortalFeesDue}})) & "</td></tr>"',
        'One fee row: description and number, amount, paid, status.')
assignment('AddFeeRow', 'Add Fee Row', [('varT_FeeRows', 'Add', REF('forT_FeeRow'))], 'LoopThroughFees')

back = display('AV_Back', '<p><a class="lsbc-button" target="_self" href="/LPI/s/view-license-permit-status">Back to My Applications</a></p>')
fields = [display('AV_Heading', '<h2>{!GetLicenseType.Name}</h2><p>{!GetApplication.Name}</p><h3>Your answers</h3>')]
fields += [row('AVC', f, l, k) for f, l, k in COMMON]
for rt, rows in FIELDS.items():
    fields += [row(f'AV{rt}', f, l, k, rt) for f, l, k in rows]
formula('forB_HasDocuments', 'Boolean', 'LEN({!varT_DocumentRows}) > 0', 'The application has documents.')
formula('forB_HasFees', 'Boolean', 'LEN({!varT_FeeRows}) > 0', 'The application has fees.')
has_docs = cond('forB_HasDocuments', 'EqualTo', BOOL(True))
no_docs = cond('forB_HasDocuments', 'EqualTo', BOOL(False))
fields.append('<fields><name>AV_Documents</name><fieldText>' + e('<h3>Documents</h3><table class="lsbc-table"><thead><tr><th>Document</th><th>Kind</th><th>Status</th></tr></thead><tbody>{!varT_DocumentRows}</tbody></table>')
              + f'</fieldText><fieldType>DisplayText</fieldType><visibilityRule><conditionLogic>and</conditionLogic>{has_docs}</visibilityRule></fields>')
fields.append('<fields><name>AV_NoDocuments</name><fieldText>' + e('<h3>Documents</h3><p>This application has no documents.</p>')
              + f'</fieldText><fieldType>DisplayText</fieldType><visibilityRule><conditionLogic>and</conditionLogic>{no_docs}</visibilityRule></fields>')
has_fees = cond('forB_HasFees', 'EqualTo', BOOL(True))
fields.append('<fields><name>AV_Fees</name><fieldText>' + e('<h3>Fees</h3><table class="lsbc-table"><thead><tr><th>Fee</th><th>Amount</th><th>Paid</th><th>Status</th></tr></thead><tbody>{!varT_FeeRows}</tbody></table>')
              + f'</fieldText><fieldType>DisplayText</fieldType><visibilityRule><conditionLogic>and</conditionLogic>{has_fees}</visibilityRule></fields>')
fields.append(back)
screen('ShowApplication', 'Application', fields, None)
screen('NotFound', 'Not Found', [display('NF_Message', '<p>{!$Label.PortalApplicationViewNotFound}</p>'),
                                 back.replace('<name>AV_Back</name>', '<name>NF_Back</name>')], None)

desc = ('Screen Flow: Individual Application View. Portal page View Application (/view-application?applicationId=), opened from View on My '
        'Applications: one of the signed-in applicant\'s own Individual Applications, read only, with the answers as entered (the fields '
        'listed for its record type in scripts/generators/applicationview.py), its documents (the kind chosen and the status) and its fees '
        '(amount, paid, status). Runs in system context because the portal licence cannot read applications; the application must be on '
        'the running user\'s person account, or the page says it was not found. Staff-only fields are never shown.')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description>'
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>Application {!$Flow.CurrentDateTime}</interviewLabel><label>Application</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordLookups'])
body += '<runInMode>SystemModeWithoutSharing</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetRunningUser")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
# No footer: the pages end with Back to My Applications, never Finish (Finish restarts the flow)
body = body.replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>')
open(sys.argv[1] + '/ScreenFlowIndividualApplicationView.flow-meta.xml', 'w').write(head + body)
print('written')
