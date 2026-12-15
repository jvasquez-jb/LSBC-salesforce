"""Generates the name change flows. Usage: python3 -I namechange.py <flows dir>

- ScreenFlowCaseNameChangeRequest (portal, label "Change My Name"): a licensee asks to change their name, uploads proof
  (a marriage certificate, divorce decree or court order) and pays a duplicate license fee for each license they hold,
  because each is reprinted with the new name. Follows the portal form pattern (as Change My Address): a draft holds the
  documents until the licensee certifies, then the form creates a Case (Type Name Change) in the General Inquiries queue,
  moves the documents to it, adds the fees and runs the payment step (Elavon link and receipt). Save for later works on
  the name screen. The last screen links back to My Applications instead of a Finish button.
- ScreenFlowCaseApplyNameChange (staff, the Apply Name Change action on Case): after checking the proof, staff rename the
  person (the old last name goes to Maiden Name when the change is by marriage), the person's licenses go to the print
  queue as duplicates, the proof is accepted and the Case closes.

The fee is the Fee Schedule's '<License type> Duplicate License' row for each Louisiana license the person holds (Active),
or the generic 'Duplicate License' row. The duplicate rule (Fee Duplicate License) is not called: a duplicate already taken
this period doesn't block a name change, and each license is charged once (Jonathan, 15 Dec 2026).

Person accounts only, like Change My Address.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flowlib as F

e, val, conn, loc = F.e, F.val, F.conn, F.loc
REF, STR, BOOL, NUM, cond = F.REF, F.STR, F.BOOL, F.NUM, F.cond
MY_APPS = '/LPI/s/view-license-permit-status'
BACK_LINK = f'<p><a class="lsbc-button" target="_self" href="{MY_APPS}">Back to My Applications</a></p>'
PAUSED_TEXT = ('<p><b>Your application is saved.</b></p><p>To pick it up where you left off, go to '
               f'<a target="_self" href="{MY_APPS}">My Applications</a> and choose Continue. Saved applications are '
               'kept for 30 days from when you last worked on them, then deleted.</p>')
DISCLAIMER = '<p class="lsbc-disclaimer">{!$Label.ApplicationFraudDisclaimer}</p>'
OUT = sys.argv[1]


def reset():
    for k in list(F.els):
        F.els[k] = []
    for k in ['recordUpdates', 'recordDeletes', 'subflows', 'actionCalls']:
        F.els[k] = []


def update(name, label, idref, objname, assigns, nxt, fault):
    x = f'<recordUpdates><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}{conn(fault, "faultConnector")}'
    x += f'<filterLogic>and</filterLogic><filters><field>Id</field><operator>EqualTo</operator><value><elementReference>{idref}</elementReference></value></filters>'
    for f, v in assigns:
        x += f'<inputAssignments><field>{f}</field><value>{val(v)}</value></inputAssignments>'
    F.els['recordUpdates'].append(x + f'<object>{objname}</object></recordUpdates>')


def update_many(name, label, ref, nxt, fault):
    F.els['recordUpdates'].append(f'<recordUpdates><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}'
                                  f'{conn(fault, "faultConnector")}<inputReference>{ref}</inputReference></recordUpdates>')


def delete_one(name, label, idref, objname, nxt, desc):
    F.els['recordDeletes'].append(
        f'<recordDeletes><name>{name}</name><description>{e(desc)}</description><label>{e(label)}</label>{loc()}{conn(nxt)}'
        f'<filterLogic>and</filterLogic><filters><field>Id</field><operator>EqualTo</operator><value><elementReference>{idref}</elementReference></value></filters>'
        f'<object>{objname}</object></recordDeletes>')


def subflow(name, label, flow, inputs, nxt, outputs=()):
    x = f'<subflows><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}<flowName>{flow}</flowName>'
    for n, v in inputs:
        x += f'<inputAssignments><name>{n}</name><value>{val(v)}</value></inputAssignments>'
    for n in outputs:
        x += f'<outputAssignments><assignToReference>{n}</assignToReference><name>{n}</name></outputAssignments>'
    F.els['subflows'].append(x + '</subflows>')


def fee_lookup(name, label, fee_name, nxt):
    F.els['actionCalls'].append(
        f'<actionCalls><name>{name}</name><label>{e(label)}</label>{loc()}<actionName>FeeSchedule</actionName>'
        f'<actionType>runDecisionMatrix</actionType>{conn(nxt)}<flowTransactionModel>CurrentTransaction</flowTransactionModel>'
        f'<inputParameters><name>FeeName</name><value>{val(fee_name)}</value></inputParameters>'
        f'<storeOutputAutomatically>true</storeOutputAutomatically></actionCalls>')


def end_screen(name, label, prefix, html):
    F.screen(name, label, [F.display(f'{prefix}_Message', html + BACK_LINK)], None)
    F.els['screens'][-1] = F.els['screens'][-1].replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>')


def louisiana_time(dt):
    y = f'YEAR(DATEVALUE({dt}))'
    mar = f'(DATE({y}, 3, 8) + MOD(8 - WEEKDAY(DATE({y}, 3, 8)), 7))'
    nov = f'(DATE({y}, 11, 1) + MOD(8 - WEEKDAY(DATE({y}, 11, 1)), 7))'
    dst = f'AND({dt} >= DATETIMEVALUE(TEXT({mar}) & " 08:00:00"), {dt} < DATETIMEVALUE(TEXT({nov}) & " 07:00:00"))'
    return f'{dt} - IF({dst}, 5, 6) / 24'


def write(filename, label, desc, start, run_mode, extra_head=''):
    els = F.els
    body = ''.join(els['actionCalls']) + ''.join(els['assignments']) + ''.join(els['choices']) + ''.join(els['decisions'])
    body += f'<description>{e(desc)}</description><environments>Default</environments>' + ''.join(els['formulas'])
    body += f'<interviewLabel>{e(label)} {{!$Flow.CurrentDateTime}}</interviewLabel>{extra_head}<label>{e(label)}</label>' + ''.join(els['loops'])
    for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
        body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
    body += '<processType>Flow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordDeletes'])
    body += ''.join(els['recordLookups']) + ''.join(els['recordUpdates'])
    body += f'<runInMode>{run_mode}</runInMode>' + ''.join(els['screens'])
    body += f'<start>{loc()}{conn(start)}</start><status>Active</status>' + ''.join(els['subflows']) + ''.join(els['variables']) + '</Flow>\n'
    head = '<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata"><apiVersion>66.0</apiVersion>'
    open(os.path.join(OUT, filename), 'w').write(head + body)
    print('written', filename)


def held_licenses(name, account_ref, nxt, fields):
    """The person's Louisiana licenses that are in force (Active), the ones reprinted with the new name."""
    F.lookup(name, 'Get Held Licenses', 'BusinessLicense', [
        ('AccountId', 'EqualTo', REF(account_ref)), ('Status', 'EqualTo', STR('Active')),
        ('JurisdictionState', 'IsNull', BOOL(True)), ('JurisdictionCountry', 'IsNull', BOOL(True))], fields, nxt, sort='Identifier')


# ---------------------------------------------------------------- Portal: Change My Name
reset()
F.lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'AccountId'],
         'GetApplicant', first=True, sort=None)
F.lookup('GetApplicant', 'Get Applicant', 'Account', [('Id', 'EqualTo', REF('GetRunningUser.AccountId'))],
         ['Id', 'Name', 'FirstName', 'MiddleName', 'LastName', 'IsPersonAccount', 'PersonContactId'],
         'IsTheApplicantAPerson', first=True, sort=None)
F.decision('IsTheApplicantAPerson', 'Is the Applicant a Person?', [
    ('Person', 'Yes', [cond('GetApplicant.IsPersonAccount', 'EqualTo', BOOL(True))], 'GetEarlierDrafts', 'and')], 'NotAvailable')
end_screen('NotAvailable', 'Not Available', 'NA',
    '<h2>Name changes for licensees only</h2><p>This form changes the name of an individual licensee. '
    'To change the name of a salon, school or facility, please contact the Board.</p>')

# Earlier drafts, as the other portal forms do
F.lookup('GetEarlierDrafts', 'Get Earlier Drafts', 'PreliminaryApplicationRef', [
    ('OwnerId', 'EqualTo', REF('$User.Id')), ('IsSubmitted', 'EqualTo', BOOL(False)),
    ('ApplicationName', 'EqualTo', STR('Name Change'))], ['Id', 'SavedApplicationUrl', 'CreatedDate'], 'LoopThroughEarlierDrafts')
F.els['recordLookups'][-1] = F.els['recordLookups'][-1].replace('<sortOrder>Asc</sortOrder>', '<sortOrder>Desc</sortOrder>')
F.loop('LoopThroughEarlierDrafts', 'Loop Through Earlier Drafts', 'GetEarlierDrafts', 'GetEarlierSavedForm', 'IsThereASavedApplication')
F.formula('forT_EarlierGuid', 'String', 'SUBSTITUTE({!LoopThroughEarlierDrafts.SavedApplicationUrl}, "/LPI/s/continue-application?guid=", "")',
          'The earlier draft\'s interview GUID, from its saved-form link.')
F.lookup('GetEarlierSavedForm', 'Get Earlier Saved Form', 'FlowInterview', [
    ('Guid', 'EqualTo', REF('forT_EarlierGuid')), ('InterviewStatus', 'EqualTo', STR('Paused'))], ['Id'],
    'WasTheEarlierDraftSaved', first=True, sort=None)
F.formula('forB_AbandonedDraft', 'Boolean', '{!LoopThroughEarlierDrafts.CreatedDate} < NOW() - 1',
          'A draft over a day old that was never saved for later was abandoned.')
F.decision('WasTheEarlierDraftSaved', 'Was the Earlier Draft Saved for Later?', [
    ('Saved', 'Saved', [cond('GetEarlierSavedForm.Id', 'IsNull', BOOL(False))], 'AddSavedApplication', 'and'),
    ('Abandoned', 'Abandoned', [cond('forB_AbandonedDraft', 'EqualTo', BOOL(True))], 'IsTheDiscardLimitReached', 'and')],
    'LoopThroughEarlierDrafts', 'Neither')
F.formula('forT_SavedFormId', 'String', 'BLANKVALUE({!varT_SavedFormId}, {!GetEarlierSavedForm.Id})',
          'The most recent saved name change (drafts are read newest first).')
F.assignment('AddSavedApplication', 'Add Saved Application', [
    ('varT_SavedDraftIds', 'Add', REF('LoopThroughEarlierDrafts.Id')), ('varT_SavedFormId', 'Assign', REF('forT_SavedFormId'))],
    'LoopThroughEarlierDrafts')
F.decision('IsTheDiscardLimitReached', 'Is the Discard Limit Reached?', [
    ('LimitReached', 'Yes', [cond('varN_DiscardedDrafts', 'GreaterThanOrEqualTo', NUM(3))], 'LoopThroughEarlierDrafts', 'and')],
    'AddDiscardedDraft')
F.els['decisions'][-1] = F.els['decisions'][-1].replace('<label>Is the Discard Limit Reached?</label>',
    '<description>Discards at most 3 abandoned drafts each time the form starts, so an applicant with many abandoned drafts '
    'does not hit the query limit. The rest go next time or in the nightly clean-up.</description><label>Is the Discard Limit Reached?</label>')
F.assignment('AddDiscardedDraft', 'Add Discarded Draft', [('varN_DiscardedDrafts', 'Add', NUM(1))], 'DiscardAbandonedDraft')
subflow('DiscardAbandonedDraft', 'Discard Abandoned Draft', 'SubflowPreliminaryApplicationDiscard',
        [('varT_PreliminaryApplicationId', REF('LoopThroughEarlierDrafts.Id'))], 'LoopThroughEarlierDrafts')
F.decision('IsThereASavedApplication', 'Is There a Saved Application?', [
    ('HasSavedApplication', 'Yes', [cond('varT_SavedFormId', 'IsNull', BOOL(False))], 'SavedApplication', 'and')], 'CreateDraft')
F.screen('SavedApplication', 'Saved Application', [F.display('SV_Message',
    '<h2>You have a saved name change</h2><p><a target="_self" href="/LPI/s/continue-application?interviewId={!varT_SavedFormId}">'
    '<b>Continue your saved name change</b></a> to pick up where you left off. Saved applications are kept for 30 days '
    'from when you last worked on them.</p><p>Or start again. Your saved one, and anything uploaded to it, will be deleted.</p>')],
    'LoopThroughSavedDrafts', next_label='Start again')
F.loop('LoopThroughSavedDrafts', 'Loop Through Saved Drafts', 'varT_SavedDraftIds', 'DiscardSavedDraft', 'CreateDraft')
subflow('DiscardSavedDraft', 'Discard Saved Draft', 'SubflowPreliminaryApplicationDiscard',
        [('varT_PreliminaryApplicationId', REF('LoopThroughSavedDrafts'))], 'LoopThroughSavedDrafts')
F.var('varN_DiscardedDrafts', 'Number', 'How many abandoned drafts this start has discarded.', default=NUM(0), scale=0)
F.var('varT_SavedFormId', 'String', 'The most recent saved name change for the applicant.')
F.var('varT_SavedDraftIds', 'String', 'Saved name changes for the applicant.', coll=True)

F.formula('forT_SavedApplicationUrl', 'String', '"/LPI/s/continue-application?guid=" & {!$Flow.InterviewGuid}',
          'Records this form\'s interview GUID on the draft, as every form does, so a saved form shows on My Applications.')
F.create_one('CreateDraft', 'Create Draft', 'PreliminaryApplicationRef', [
    ('ApplicationName', STR('Name Change')), ('ApplicationType', STR('ApplicationForm')),
    ('OwnerId', REF('$User.Id')), ('IsSubmitted', BOOL(False)), ('SavedApplicationUrl', REF('forT_SavedApplicationUrl'))],
    'GenerateDraftChecklist', 'CouldNotSubmit')
subflow('GenerateDraftChecklist', 'Generate Draft Checklist', 'SubflowDocumentChecklistGenerate', [
    ('varT_ApplicationId', REF('CreateDraft')), ('varT_AccountId', REF('GetApplicant.Id')),
    ('varT_RecordType', STR('Case')), ('varT_ApplicationType', STR('Name Change'))], 'GetHeldLicenses')

# The fee: one duplicate license fee for each license reprinted with the new name
held_licenses('GetHeldLicenses', 'GetApplicant.Id', 'LoopThroughLicenses', ['Id', 'Identifier', 'RegulatoryAuthorizationTypeId'])
F.loop('LoopThroughLicenses', 'Loop Through Licenses', 'GetHeldLicenses', 'GetLicenseType', 'NewName')
F.lookup('GetLicenseType', 'Get License Type', 'RegulatoryAuthorizationType',
         [('Id', 'EqualTo', REF('LoopThroughLicenses.RegulatoryAuthorizationTypeId'))], ['Id', 'Name'], 'LookUpLicenseFee',
         first=True, sort=None)
F.formula('forT_LicenseFeeName', 'String', '{!GetLicenseType.Name} & " Duplicate License"',
          'The Fee Schedule row for this license type\'s duplicate, such as Cosmetologist Duplicate License.')
fee_lookup('LookUpLicenseFee', 'Look Up License Duplicate Fee', REF('forT_LicenseFeeName'), 'IsThereALicenseTypeFee')
F.decision('IsThereALicenseTypeFee', 'Is There a Duplicate Fee for the License Type?', [
    ('HasTypeFee', 'Yes', [cond('LookUpLicenseFee.Amount', 'IsNull', BOOL(False))], 'IsThereAFeeCode', 'and')], 'LookUpGenericFee')
fee_lookup('LookUpGenericFee', 'Look Up Generic Duplicate Fee', STR('Duplicate License'), 'IsThereAFeeCode')
F.formula('forN_LicenseFee', 'Currency', 'IF(ISBLANK({!LookUpLicenseFee.Amount}), {!LookUpGenericFee.Amount}, {!LookUpLicenseFee.Amount})',
          'This license\'s duplicate fee, from its type\'s row or the generic Duplicate License row.', scale=2)
F.formula('forT_LicenseFeeCode', 'String', 'IF(ISBLANK({!LookUpLicenseFee.Amount}), {!LookUpGenericFee.FeeCode}, {!LookUpLicenseFee.FeeCode})',
          'The fee code from whichever row priced the fee.')
F.decision('IsThereAFeeCode', 'Is There a Fee Code?', [
    ('HasCode', 'Yes', [cond('forT_LicenseFeeCode', 'IsBlank', BOOL(False))], 'GetFeeProduct', 'and')], 'AddLicenseFee')
F.lookup('GetFeeProduct', 'Get Fee Product', 'Product2', [('FeeCode__c', 'EqualTo', REF('forT_LicenseFeeCode'))], ['Id'],
         'AddLicenseFee', first=True, sort=None)
F.formula('forT_LicenseFeeLine', 'String',
          '"<li>" & {!GetLicenseType.Name} & " " & {!LoopThroughLicenses.Identifier} & ": $" & TEXT(FLOOR({!forN_LicenseFee})) & "." & RIGHT("0" & TEXT(ROUND(MOD({!forN_LicenseFee}, 1) * 100, 0)), 2) & "</li>"',
          'One license and its fee as a line on the name screen (license type and number are data, shown as stored).')
F.formula('forT_FeeItemName', 'String', '"Duplicate License (name change) " & {!LoopThroughLicenses.Identifier}',
          'The fee item\'s name, with the license it reprints.')
F.formula('forT_ThisYear', 'String', 'TEXT(YEAR({!$Flow.CurrentDate}))', 'The fee items\' year.')
F.assignment('AddLicenseFee', 'Add License Fee', [
    ('varR_FeeItem.Name', 'Assign', REF('forT_FeeItemName')), ('varR_FeeItem.FeeAmount', 'Assign', REF('forN_LicenseFee')),
    ('varR_FeeItem.ForYear__c', 'Assign', REF('forT_ThisYear')),
    ('varR_FeeItem.CalculationInfo', 'Assign', STR('Duplicate license fee from the Fee Schedule: the license is reprinted with the new name.')),
    ('varR_FeeItem.FeeProduct__c', 'Assign', REF('GetFeeProduct.Id')),
    ('varR_FeeItems', 'Add', REF('varR_FeeItem')), ('varN_Total', 'Add', REF('forN_LicenseFee')),
    ('varN_LicenseCount', 'Add', NUM(1)), ('varT_FeeLines', 'Add', REF('forT_LicenseFeeLine'))], 'ClearFeeProduct')
F.assignment('ClearFeeProduct', 'Clear Fee Product', [('GetFeeProduct.Id', 'Assign', STR(''))], 'LoopThroughLicenses')
F.var('varR_FeeItem', 'SObject', 'A fee item being added.', obj='RegulatoryTrxnFeeItem')
F.var('varR_FeeItems', 'SObject', 'The duplicate license fee items, one per license.', coll=True, obj='RegulatoryTrxnFeeItem')
F.var('varN_Total', 'Currency', 'The total of the duplicate license fees.', default=NUM(0), scale=2)
F.var('varN_LicenseCount', 'Number', 'How many licenses are reprinted.', default=NUM(0), scale=0)
F.var('varT_FeeLines', 'String', 'The licenses and their fees, one line each, for the name screen.')
F.formula('forT_FeeList', 'String', '"<ul>" & {!varT_FeeLines} & "</ul><p><b>$" & TEXT(FLOOR({!varN_Total})) & "." & RIGHT("0" & TEXT(ROUND(MOD({!varN_Total}, 1) * 100, 0)), 2) & "</b></p>"',
          'The licenses and fees as a list, then the total.')

F.formula('forB_NoLicenses', 'Boolean', '{!varN_LicenseCount} = 0', 'The applicant holds no license in force: nothing is reprinted and nothing is charged.')
F.screen('NewName', 'New Name', [
    F.display('NN_Intro', '<p>Your name on file: <b>{!GetApplicant.FirstName} {!GetApplicant.MiddleName} {!GetApplicant.LastName}</b></p>'
              '<p>Enter your new name as it appears on your marriage certificate, divorce decree or court order. On the next page, '
              'upload that document. Board staff check it before the change is made.</p>'),
    F.inp('NN_FirstName', 'String', 'New first name', required=True, default=REF('GetApplicant.FirstName'),
          rule=('Use 40 characters or fewer.', 'LEN({!NN_FirstName}) <= 40')),
    F.inp('NN_MiddleName', 'String', 'New middle name (optional)', default=REF('GetApplicant.MiddleName'),
          rule=('Use 40 characters or fewer.', 'LEN({!NN_MiddleName}) <= 40')),
    F.inp('NN_LastName', 'String', 'New last name', required=True,
          rule=('Use 80 characters or fewer.', 'LEN({!NN_LastName}) <= 80')),
    F.inp('NN_ByMarriage', 'Boolean', 'This name change is because of a marriage', help='Your current last name is kept on file as your maiden name.'),
    F.display('NN_Fees', '<p><b>Fees.</b> Each license you hold is reprinted with your new name as a duplicate license, '
              'with the duplicate license fee for each. You pay on the last page.</p>{!forT_FeeList}'),
    F.display('NN_NoFees', '<p><b>Fees.</b> You hold no license in force, so there is nothing to reprint and no fee.</p>'),
    F.display('NN_FraudDisclaimer', DISCLAIMER),
], 'UploadDocuments', next_label='Next')
scr = F.els['screens'][-1]
# A checkbox input is always saved as required (Salesforce refuses false for a Boolean field); unticked is still allowed.
i = scr.index('<name>NN_ByMarriage</name>')
scr = scr[:i] + scr[i:].replace('<isRequired>false</isRequired>', '<isRequired>true</isRequired>', 1)
vis = lambda left, v: f'<visibilityRule><conditionLogic>and</conditionLogic>{cond(left, "EqualTo", BOOL(v))}</visibilityRule>'
scr = scr.replace('<fieldType>DisplayText</fieldType></fields><fields><name>NN_NoFees</name>',
                  f'<fieldType>DisplayText</fieldType>{vis("forB_NoLicenses", False)}</fields><fields><name>NN_NoFees</name>')
i = scr.index('<name>NN_NoFees</name>')
j = scr.index('</fields>', i)
scr = scr[:j] + vis('forB_NoLicenses', True) + scr[j:]
scr = scr.replace('<allowPause>false</allowPause>', '<allowPause>true</allowPause>').replace(
    '<showFooter>true</showFooter>', f'<pauseButtonLabel>Save for later</pauseButtonLabel><pausedText>{e(PAUSED_TEXT)}</pausedText><showFooter>true</showFooter>')
F.els['screens'][-1] = scr

subflow('UploadDocuments', 'Upload Documents', 'SubflowDocumentChecklistUpload', [
    ('varB_IsStaffEntry', BOOL(False)), ('varT_ApplicationId', REF('CreateDraft'))], 'Certification')
subflow('Certification', 'Certification', 'SubflowApplicationCertification', [
    ('varT_AttestationText', STR('')), ('varT_ApplicantName', REF('GetApplicant.Name'))], 'GetGeneralInquiriesQueue',
    outputs=['varB_IsCertified', 'varT_CertifiedName', 'varDT_CertifiedDateTime'])
F.var('varB_IsCertified', 'Boolean', 'Whether the applicant ticked the certification.')
F.var('varT_CertifiedName', 'String', 'The name the applicant typed to certify.')
F.var('varDT_CertifiedDateTime', 'DateTime', 'When the applicant certified.')
F.lookup('GetGeneralInquiriesQueue', 'Get General Inquiries Queue', 'Group',
         [('DeveloperName', 'EqualTo', STR('GeneralInquiries')), ('Type', 'EqualTo', STR('Queue'))], ['Id'],
         'CreateCase', first=True, sort=None)
F.formula('forDT_CertifiedLouisiana', 'DateTime', louisiana_time('{!varDT_CertifiedDateTime}'),
          'When the applicant certified, moved from GMT to Louisiana (Central) time, daylight saving included. Only for display.')
LT = '{!forDT_CertifiedLouisiana}'
MONTHS = ', '.join(f'{i}, "{m}"' for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July',
                                                         'August', 'September', 'October', 'November', 'December'], 1))
F.formula('forT_CertifiedLouisianaTime', 'String',
          f'CASE(VALUE(MID(TEXT({LT}), 6, 2)), {MONTHS}, "") & " " & TEXT(VALUE(MID(TEXT({LT}), 9, 2))) & ", " & LEFT(TEXT({LT}), 4) & " at " & '
          f'TEXT(MOD(VALUE(MID(TEXT({LT}), 12, 2)) + 11, 12) + 1) & ":" & MID(TEXT({LT}), 15, 2) & " " & '
          f'IF(VALUE(MID(TEXT({LT}), 12, 2)) < 12, "AM", "PM")',
          'When the applicant certified, in Louisiana time, for example November 19, 2026 at 9:54 PM.')
F.formula('forT_Description', 'String',
          '"Name change requested on the portal." & BR() & BR() & "From: " & {!GetApplicant.FirstName} & " " & BLANKVALUE({!GetApplicant.MiddleName} & " ", "") & '
          '{!GetApplicant.LastName} & BR() & "To: " & {!NN_FirstName} & " " & IF(ISBLANK(TRIM({!NN_MiddleName})), "", TRIM({!NN_MiddleName}) & " ") & {!NN_LastName} & '
          'IF({!NN_ByMarriage}, " (by marriage: the old last name is kept as the maiden name)", "") & BR() & '
          '"Licenses reprinted: " & TEXT({!varN_LicenseCount}) & ", fees $" & TEXT({!varN_Total}) & BR() & BR() & '
          '"Certified by " & {!varT_CertifiedName} & " on " & {!forT_CertifiedLouisianaTime} & " (Louisiana time)."',
          'The Case description: the old and new name, the licenses reprinted and the certification, so staff see the request at a glance.')
F.formula('forT_MiddleName', 'String', 'TRIM({!NN_MiddleName})', 'The requested middle name, blank when none is given.')
F.create_one('CreateCase', 'Create Name Change Case', 'Case', [
    ('AccountId', REF('GetApplicant.Id')), ('ContactId', REF('GetApplicant.PersonContactId')),
    ('Origin', STR('Web')), ('Type', STR('Name Change')), ('Status', STR('New')),
    ('Subject', STR('Name change request')), ('Description', REF('forT_Description')),
    ('OwnerId', REF('GetGeneralInquiriesQueue.Id')),
    ('RequestedFirstName__c', REF('NN_FirstName')), ('RequestedMiddleName__c', REF('forT_MiddleName')),
    ('RequestedLastName__c', REF('NN_LastName')), ('IsNameChangeByMarriage__c', REF('NN_ByMarriage'))], 'TransferDraft', 'CouldNotSubmit')
subflow('TransferDraft', 'Transfer Draft Documents', 'SubflowPreliminaryApplicationTransfer', [
    ('varT_PreliminaryApplicationId', REF('CreateDraft')), ('varT_ApplicationId', REF('CreateCase'))], 'AreThereFees')
F.decision('AreThereFees', 'Are There Fees?', [
    ('Fees', 'Yes', [cond('varN_LicenseCount', 'GreaterThan', NUM(0))], 'CreateFee', 'and')], 'Payment')
F.create_one('CreateFee', 'Create Fee', 'RegulatoryTrxnFee', [
    ('AccountId', REF('GetApplicant.Id')), ('ParentRecordId', REF('CreateCase')), ('Status', STR('DUE')),
    ('DueDate', REF('$Flow.CurrentDateTime')), ('Description', STR('Name change: duplicate licenses'))], 'LoopThroughFeeItems', 'CouldNotSubmit')
F.loop('LoopThroughFeeItems', 'Loop Through Fee Items', 'varR_FeeItems', 'SetFeeItemParent', 'CreateFeeItems')
F.assignment('SetFeeItemParent', 'Set Fee Item Parent', [
    ('varR_NewItem', 'Assign', REF('LoopThroughFeeItems')), ('varR_NewItem.RegulatoryTrxnFeeId', 'Assign', REF('CreateFee')),
    ('varR_NewItems', 'Add', REF('varR_NewItem'))], 'LoopThroughFeeItems')
F.var('varR_NewItem', 'SObject', 'A fee item with its fee.', obj='RegulatoryTrxnFeeItem')
F.var('varR_NewItems', 'SObject', 'The fee items to create.', coll=True, obj='RegulatoryTrxnFeeItem')
F.create_many('CreateFeeItems', 'Create Fee Items', 'varR_NewItems', 'SetPaymentIds', 'CouldNotSubmit')
F.assignment('SetPaymentIds', 'Set Payment Ids', [('varT_FeeIds', 'Add', REF('CreateFee'))], 'Payment')
F.var('varT_FeeIds', 'String', 'The fee to pay.', coll=True)
F.var('varT_ApplicationIds', 'String', 'The case, whose payment receipt item takes the receipt.', coll=True)
F.assignment('SetCaseId', 'Set Case Id', [('varT_ApplicationIds', 'Add', REF('CreateCase'))], None)
subflow('Payment', 'Payment', 'SubflowApplicationPayment', [
    ('varB_IsStaffEntry', BOOL(False)), ('varT_FeeIds', REF('varT_FeeIds')), ('varT_ApplicationIds', REF('varT_ApplicationIds'))], 'DeleteDraft')
delete_one('DeleteDraft', 'Delete Draft', 'CreateDraft', 'PreliminaryApplicationRef', 'Submitted',
           'The documents have moved to the Case and the fees are on it, so the draft is no longer needed.')
end_screen('Submitted', 'Submitted', 'SUB',
    '<h2>Your name change has been sent</h2><p>Board staff will check your document and change your name. '
    'Your licenses are then reprinted with your new name and mailed to you.</p>')
end_screen('CouldNotSubmit', 'Could Not Submit', 'CNS',
    '<p>Your name change could not be sent. Please try again later or contact the Board.</p>')
# The case Id goes into the payment step's list right after the case is created (TransferDraft runs next)
F.els['assignments'][-1] = F.els['assignments'][-1].replace('</assignments>', conn('TransferDraft') + '</assignments>')
F.els['recordCreates'] = [x.replace('<targetReference>TransferDraft</targetReference>', '<targetReference>SetCaseId</targetReference>')
                          if '<name>CreateCase</name>' in x else x for x in F.els['recordCreates']]

write('ScreenFlowCaseNameChangeRequest.flow-meta.xml', 'Change My Name',
      'Portal flow (Screen Flow: Case Name Change Request). A licensee asks to change their name: they enter the new name, '
      'say whether it is because of a marriage, upload proof (a Proof of Name Change checklist item: marriage certificate, '
      'divorce decree or court order) and certify. Each Louisiana license they hold (Active) is reprinted with the new name as a '
      'duplicate, so the form charges the Fee Schedule\'s duplicate license fee for each (the type\'s Duplicate License row, else '
      'the generic one); the duplicate rule is not called, so a duplicate taken earlier this period doesn\'t block it. The documents '
      'wait on a draft until they certify; then the form creates a Case (Origin Web, Type Name Change) in the General Inquiries '
      'queue with the new name in its Requested fields, moves the documents to it, adds the fee and runs the payment step (Elavon '
      'link and receipt). Save for later, saved and abandoned drafts and the last screen work as on Change My Address. Staff '
      'apply it with Apply Name Change. Person accounts only. Runs in system context like the other portal forms.',
      'GetRunningUser', 'SystemModeWithoutSharing')

# ---------------------------------------------------------------- Staff: Apply Name Change
reset()
F.var('recordId', 'String', 'The name change Case. Named recordId because the quick action passes the record under that name.', inp=True)
F.lookup('GetCase', 'Get Case', 'Case', [('Id', 'EqualTo', REF('recordId'))],
         ['Id', 'CaseNumber', 'Type', 'AccountId', 'NameChangeAppliedDate__c', 'RequestedFirstName__c', 'RequestedMiddleName__c',
          'RequestedLastName__c', 'IsNameChangeByMarriage__c'], 'IsItANameChange', first=True, sort=None)
F.decision('IsItANameChange', 'Is It a Name Change Not Yet Applied?', [
    ('WasApplied', 'Already applied', [cond('GetCase.NameChangeAppliedDate__c', 'IsNull', BOOL(False))], 'AlreadyApplied', 'and'),
    ('NameChange', 'Yes', [cond('GetCase.Type', 'EqualTo', STR('Name Change')),
                           cond('GetCase.RequestedLastName__c', 'IsBlank', BOOL(False))], 'GetPerson', 'and')], 'NotANameChange')
F.lookup('GetPerson', 'Get Person', 'Account', [('Id', 'EqualTo', REF('GetCase.AccountId'))],
         ['Id', 'Name', 'FirstName', 'MiddleName', 'LastName', 'IsPersonAccount', 'MaidenName__pc'], 'IsItAPerson', first=True, sort=None)
F.decision('IsItAPerson', 'Is the Account a Person?', [
    ('Person', 'Yes', [cond('GetPerson.IsPersonAccount', 'EqualTo', BOOL(True))], 'GetDocuments', 'and')], 'NotAPerson')
F.lookup('GetDocuments', 'Get Documents', 'DocumentChecklistItem',
         [('ParentRecordId', 'EqualTo', REF('recordId')), ('PrimaryChecklistItem__c', 'IsNull', BOOL(True))],
         ['Id', 'Name', 'Status', 'DocumentTypeId'], 'GetProofType', first=False, sort='Name')
F.lookup('GetProofType', 'Get Proof of Name Change Type', 'DocumentType', [('DeveloperName', 'EqualTo', STR('ProofOfNameChange'))],
         ['Id'], 'LoopThroughDocuments', first=True, sort=None)
F.loop('LoopThroughDocuments', 'Loop Through Documents', 'GetDocuments', 'AddDocumentLine', 'GetHeldLicenses')
F.formula('forT_DocumentLine', 'String', '"<li><b>" & {!LoopThroughDocuments.Name} & "</b>: " & TEXT({!LoopThroughDocuments.Status}) & "</li>"',
          'One document as a line on the confirmation screen: its name and status.')
F.assignment('AddDocumentLine', 'Add Document Line', [('varT_DocumentLines', 'Add', REF('forT_DocumentLine'))], 'IsItAProofToAccept')
F.decision('IsItAProofToAccept', 'Is It a Proof Not Yet Accepted?', [
    ('ProofToAccept', 'Yes', [cond('LoopThroughDocuments.DocumentTypeId', 'EqualTo', REF('GetProofType.Id')),
                              cond('LoopThroughDocuments.Status', 'NotEqualTo', STR('Accepted'))], 'SetProofToAccept', 'and')],
    'LoopThroughDocuments', 'No')
F.assignment('SetProofToAccept', 'Set Proof to Accept', [
    ('varR_Document.Id', 'Assign', REF('LoopThroughDocuments.Id')), ('varR_Document.Status', 'Assign', STR('Accepted')),
    ('varR_DocumentsToAccept', 'Add', REF('varR_Document'))], 'LoopThroughDocuments')
F.var('varT_DocumentLines', 'String', 'The documents, one line each, for the confirmation screen.')
F.var('varR_Document', 'SObject', 'A proof to accept.', obj='DocumentChecklistItem')
F.var('varR_DocumentsToAccept', 'SObject', 'The proofs not yet accepted, accepted when the change is applied. The payment receipt is reviewed as usual.',
      coll=True, obj='DocumentChecklistItem')
F.formula('forT_Documents', 'String', 'IF(ISBLANK({!varT_DocumentLines}), "No documents uploaded", "<ul>" & {!varT_DocumentLines} & "</ul>")',
          'The case\'s documents with their status, or a note that there are none.')
held_licenses('GetHeldLicenses', 'GetPerson.Id', 'LoopThroughLicenses', ['Id', 'Identifier'])
F.loop('LoopThroughLicenses', 'Loop Through Licenses', 'GetHeldLicenses', 'SetLicenseToPrint', 'ConfirmChange')
F.assignment('SetLicenseToPrint', 'Set License to Print', [
    ('varR_License.Id', 'Assign', REF('LoopThroughLicenses.Id')),
    ('varR_License.PrintRequestedDate__c', 'Assign', REF('$Flow.CurrentDate')),
    ('varR_License.LastDuplicateDate__c', 'Assign', REF('$Flow.CurrentDate')),
    ('varR_Licenses', 'Add', REF('varR_License')), ('varT_LicenseNumbers', 'Add', REF('forT_LicenseNumber'))], 'LoopThroughLicenses')
F.formula('forT_LicenseNumber', 'String', '{!LoopThroughLicenses.Identifier} & " "', 'A license number for the confirmation screen.')
F.var('varR_License', 'SObject', 'A license to reprint.', obj='BusinessLicense')
F.var('varR_Licenses', 'SObject', 'The person\'s licenses in force, reprinted as duplicates with the new name.', coll=True, obj='BusinessLicense')
F.var('varT_LicenseNumbers', 'String', 'The license numbers to reprint, for the confirmation screen.')
F.formula('forT_Licenses', 'String', 'IF(ISBLANK({!varT_LicenseNumbers}), "None", {!varT_LicenseNumbers})', 'The licenses to reprint, or None.')
F.formula('forT_MaidenNote', 'String',
          'IF({!GetCase.IsNameChangeByMarriage__c}, "By marriage: " & {!GetPerson.LastName} & " is kept as the maiden name.", "Not by marriage: the maiden name is left as it is.")',
          'What happens to the maiden name.')
F.screen('ConfirmChange', 'Confirm Change', [
    F.display('CC_Intro', '<p>Case {!GetCase.CaseNumber}</p>'
              '<p><b>Current name</b><br>{!GetPerson.FirstName} {!GetPerson.MiddleName} {!GetPerson.LastName}</p>'
              '<p><b>Requested name</b><br>{!GetCase.RequestedFirstName__c} {!GetCase.RequestedMiddleName__c} {!GetCase.RequestedLastName__c}</p>'
              '<p>{!forT_MaidenNote}</p>'
              '<p><b>Licenses sent to print as duplicates:</b> {!forT_Licenses}</p>'
              '<p><b>Documents</b> (open them on the case\'s Checklist before you apply the change; the payment receipt is reviewed as usual):</p>{!forT_Documents}'),
    F.inp('CC_ProofChecked', 'Boolean', 'I checked the proof of name change and it shows the new name', required=True,
          rule=('Check the proof of name change before applying it.', '{!CC_ProofChecked}')),
], 'IsItAMarriage', next_label='Apply Name Change')
F.decision('IsItAMarriage', 'Is It a Name Change by Marriage?', [
    ('Marriage', 'Yes', [cond('GetCase.IsNameChangeByMarriage__c', 'EqualTo', BOOL(True))], 'UpdatePersonWithMaidenName', 'and')], 'UpdatePerson')
NAMES = [('FirstName', REF('GetCase.RequestedFirstName__c')), ('MiddleName', REF('GetCase.RequestedMiddleName__c')),
         ('LastName', REF('GetCase.RequestedLastName__c'))]
update('UpdatePersonWithMaidenName', 'Set Name and Maiden Name', 'GetPerson.Id', 'Account',
       NAMES + [('MaidenName__pc', REF('GetPerson.LastName'))], 'AreThereLicenses', 'CouldNotApply')
update('UpdatePerson', 'Set Name', 'GetPerson.Id', 'Account', NAMES, 'AreThereLicenses', 'CouldNotApply')
F.decision('AreThereLicenses', 'Are There Licenses to Reprint?', [
    ('Licenses', 'Yes', [cond('varR_Licenses', 'IsEmpty', BOOL(False))], 'SendLicensesToPrint', 'and')], 'CloseCase')
update_many('SendLicensesToPrint', 'Send Licenses to Print', 'varR_Licenses', 'CloseCase', 'CouldNotApply')
update('CloseCase', 'Set Applied Date and Close Case', 'recordId', 'Case', [
    ('NameChangeAppliedDate__c', REF('$Flow.CurrentDate')), ('Status', STR('Closed'))], 'AreThereProofsToAccept', 'CouldNotApply')
F.decision('AreThereProofsToAccept', 'Are There Proofs to Accept?', [
    ('ProofsToAccept', 'Yes', [cond('varR_DocumentsToAccept', 'IsEmpty', BOOL(False))], 'AcceptProofs', 'and')], 'Applied')
update_many('AcceptProofs', 'Set Proofs to Accepted', 'varR_DocumentsToAccept', 'Applied', 'CouldNotApply')
F.screen('Applied', 'Applied', [F.display('AP_Message',
    '<p><b>The name is changed, the licenses are in the print queue (Licenses Ready to Print), the proof is accepted and the case is closed.</b> '
    'The change shows on the person\'s History tab.</p>')], None, next_label='Done')
F.screen('AlreadyApplied', 'Already Applied', [F.display('AA_Message',
    '<p>This name change was already applied on {!GetCase.NameChangeAppliedDate__c}.</p>')], None, next_label='Done')
F.screen('NotANameChange', 'Not a Name Change', [F.display('NNC_Message',
    '<p>Apply Name Change works only on a case of type Name Change with a requested name, as sent from the portal. '
    'For other name changes, edit the account directly.</p>')], None, next_label='Done')
F.screen('NotAPerson', 'Not a Person', [F.display('NAP_Message',
    '<p>This case is not on a person. Salon, school and facility names are changed by editing the account.</p>')],
    None, next_label='Done')
F.screen('CouldNotApply', 'Could Not Apply', [F.display('CNA_Message',
    '<p>The name change could not be applied.</p><p>{!$Flow.FaultMessage}</p>')], None)

write('ScreenFlowCaseApplyNameChange.flow-meta.xml', 'Screen Flow: Case Apply Name Change',
      'Applies a portal name change, from the Apply Name Change action on a Name Change case. Shows the current and requested '
      'name, the licenses to reprint and the documents\' status; once staff confirm they checked the proof, it renames the person '
      '(keeping the old last name as Maiden Name when the change is by marriage), sets each license in force to print as a '
      'duplicate (Print Requested Date and Last Duplicate Date today, as Decide does for a duplicate), sets the case\'s Name Change '
      'Applied Date, closes it and accepts the proof of name change. The payment receipt is reviewed on the checklist as usual. '
      'Refuses cases that are not name changes, are already applied, or are not on a person account.',
      'GetCase', 'SystemModeWithSharing', extra_head='<isAdditionalPermissionRequiredToRun>true</isAdditionalPermissionRequiredToRun>')
