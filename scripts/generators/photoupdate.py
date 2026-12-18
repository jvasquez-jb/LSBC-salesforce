"""Generates the portal form Update My Photo (ScreenFlowCasePhotoUpdateRequest) and its page /update-my-photo.
Usage: python3 -I scripts/generators/photoupdate.py force-app/main/default/flows, then choicevalues.py and translations.py extract.

The photo printed on a license (wallet card on the Board's stock, Print my license on the portal) is the person's newest
accepted Photo of Applicant (Apex LicensePhoto). Renewal, duplicate and new licensure forms ask for one only when there is
none; this form lets a licensee add or change it at any time. Linked from My Licenses.

It follows the portal form pattern (as Change My Address): a draft holds the photo until the licensee certifies, then the
form creates a Case (Origin Web, Type Photo Update) in the General Inquiries queue and moves the photo to it. Staff check
the photo on the Case's checklist: accepting it closes the Case (Record-Trigger: Document Checklist Item After Save) and it
prints from then on; returning it leaves the Case open, and the form then asks for a replacement on that Case (a photo
waiting for review gets a message, not a second request). A saved request is offered to continue, abandoned drafts are
discarded (at most three per start), and the last screen links back to My Licenses (Finish would restart the form).
Person accounts only.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flowlib as F

e, val, conn, loc = F.e, F.val, F.conn, F.loc
REF, STR, BOOL, NUM, cond = F.REF, F.STR, F.BOOL, F.NUM, F.cond
MY_LICENSES = '/LPI/s/my-licenses'
BACK_LINK = f'<p><a class="lsbc-button" target="_self" href="{MY_LICENSES}">Back to My Licenses</a></p>'
OUT = sys.argv[1]
for k in ['recordUpdates', 'recordDeletes', 'subflows']:
    F.els[k] = []


def subflow(name, label, flow, inputs, nxt, outputs=()):
    x = f'<subflows><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}<flowName>{flow}</flowName>'
    for n, v in inputs:
        x += f'<inputAssignments><name>{n}</name><value>{val(v)}</value></inputAssignments>'
    for n in outputs:
        x += f'<outputAssignments><assignToReference>{n}</assignToReference><name>{n}</name></outputAssignments>'
    F.els['subflows'].append(x + '</subflows>')


def end_screen(name, label, prefix, html):
    """A last screen without footer buttons: Finish on a portal page restarts the form, so it links back instead."""
    F.screen(name, label, [F.display(f'{prefix}_Message', html + BACK_LINK)], None)
    F.els['screens'][-1] = F.els['screens'][-1].replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>')


F.lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'AccountId'],
         'GetApplicant', first=True, sort=None)
F.lookup('GetApplicant', 'Get Applicant', 'Account', [('Id', 'EqualTo', REF('GetRunningUser.AccountId'))],
         ['Id', 'Name', 'IsPersonAccount', 'PersonContactId'], 'IsTheApplicantAPerson', first=True, sort=None)
F.decision('IsTheApplicantAPerson', 'Is the Applicant a Person?', [
    ('Person', 'Yes', [cond('GetApplicant.IsPersonAccount', 'EqualTo', BOOL(True))], 'GetOpenPhotoCase', 'and')], 'NotAvailable')

# A photo sent earlier and still open: waiting for review, or returned. A returned photo is replaced on the same Case
# (the portal lists applications, not Cases, so this is where the licensee finds it); a new request isn't opened beside it.
F.lookup('GetOpenPhotoCase', 'Get Open Photo Update Case', 'Case', [
    ('AccountId', 'EqualTo', REF('GetApplicant.Id')), ('Type', 'EqualTo', STR('Photo Update')), ('IsClosed', 'EqualTo', BOOL(False))],
    ['Id', 'CaseNumber', 'CreatedDate'], 'IsThereAnOpenPhotoCase', first=True)
F.els['recordLookups'][-1] = F.els['recordLookups'][-1].replace('<sortOrder>Asc</sortOrder>', '<sortOrder>Desc</sortOrder>')
F.decision('IsThereAnOpenPhotoCase', 'Is There an Open Photo Update?', [
    ('OpenCase', 'Yes', [cond('GetOpenPhotoCase.Id', 'IsNull', BOOL(False))], 'GetSentPhoto', 'and')], 'GetEarlierDrafts')
F.lookup('GetSentPhoto', 'Get Sent Photo', 'DocumentChecklistItem', [
    ('ParentRecordId', 'EqualTo', REF('GetOpenPhotoCase.Id')), ('PrimaryChecklistItem__c', 'IsNull', BOOL(True))],
    ['Id', 'Status'], 'WasThePhotoReturned', first=True, sort=None)
F.decision('WasThePhotoReturned', 'Was the Photo Returned?', [
    ('Returned', 'Returned', [cond('GetSentPhoto.Status', 'EqualTo', STR('Rejected'))], 'ReplaceReturnedPhoto', 'and'),
    ('Waiting', 'Waiting for review', [cond('GetSentPhoto.Id', 'IsNull', BOOL(False))], 'PhotoWaiting', 'and')], 'GetEarlierDrafts', 'No photo on it')
subflow('ReplaceReturnedPhoto', 'Replace Returned Photo', 'SubflowDocumentChecklistUpload', [
    ('varB_IsStaffEntry', BOOL(False)), ('varT_ApplicationId', REF('GetOpenPhotoCase.Id')),
    ('varT_IntroText', REF('$Label.PortalPhotoUpdateReturnedIntro'))], 'PhotoResent')
end_screen('PhotoResent', 'Photo Resent', 'RS',
    '<h2>Your new photo has been sent</h2><p>Board staff will check it. Once it is accepted, it prints on your licenses, '
    'including Print my license.</p>')
end_screen('PhotoWaiting', 'Photo Waiting', 'PW',
    '<h2>Your photo is being checked</h2><p>Board staff are checking the photo you sent. Once they accept it, it prints on your '
    'licenses. If they return it, come back to this page to send a new one.</p>')
end_screen('NotAvailable', 'Not Available', 'NA',
    '<h2>Photos for licensees only</h2><p>This form adds the photo printed on an individual license. Salons, schools and '
    'facilities have no photo on their license.</p>')

# Earlier drafts: offer a saved one, discard abandoned ones (at most three per start), as the other portal forms do
F.lookup('GetEarlierDrafts', 'Get Earlier Drafts', 'PreliminaryApplicationRef', [
    ('OwnerId', 'EqualTo', REF('$User.Id')), ('IsSubmitted', 'EqualTo', BOOL(False)),
    ('ApplicationName', 'EqualTo', STR('Photo Update'))], ['Id', 'SavedApplicationUrl', 'CreatedDate'], 'LoopThroughEarlierDrafts')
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
          'The most recent saved photo update (drafts are read newest first).')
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
    '<h2>You have a saved photo update</h2><p><a target="_self" href="/LPI/s/continue-application?interviewId={!varT_SavedFormId}">'
    '<b>Continue your saved photo update</b></a> to pick up where you left off. Saved applications are kept for 30 days '
    'from when you last worked on them.</p><p>Or start again. Your saved one, and anything uploaded to it, will be deleted.</p>')],
    'LoopThroughSavedDrafts', next_label='Start again')
F.loop('LoopThroughSavedDrafts', 'Loop Through Saved Drafts', 'varT_SavedDraftIds', 'DiscardSavedDraft', 'CreateDraft')
subflow('DiscardSavedDraft', 'Discard Saved Draft', 'SubflowPreliminaryApplicationDiscard',
        [('varT_PreliminaryApplicationId', REF('LoopThroughSavedDrafts'))], 'LoopThroughSavedDrafts')
F.var('varN_DiscardedDrafts', 'Number', 'How many abandoned drafts this start has discarded.', default=NUM(0), scale=0)
F.var('varT_SavedFormId', 'String', 'The most recent saved photo update for the applicant.')
F.var('varT_SavedDraftIds', 'String', 'Saved photo updates for the applicant.', coll=True)

F.formula('forT_SavedApplicationUrl', 'String', '"/LPI/s/continue-application?guid=" & {!$Flow.InterviewGuid}',
          'Records this form\'s interview GUID on the draft, as every form does, so a saved form shows on My Applications.')
F.create_one('CreateDraft', 'Create Draft', 'PreliminaryApplicationRef', [
    ('ApplicationName', STR('Photo Update')), ('ApplicationType', STR('ApplicationForm')),
    ('OwnerId', REF('$User.Id')), ('IsSubmitted', BOOL(False)), ('SavedApplicationUrl', REF('forT_SavedApplicationUrl'))],
    'GenerateDraftChecklist', 'CouldNotSubmit')
subflow('GenerateDraftChecklist', 'Generate Draft Checklist', 'SubflowDocumentChecklistGenerate', [
    ('varT_ApplicationId', REF('CreateDraft')), ('varT_AccountId', REF('GetApplicant.Id')),
    ('varT_RecordType', STR('Case')), ('varT_ApplicationType', STR('Photo Update'))], 'UploadDocuments')
subflow('UploadDocuments', 'Upload Photo', 'SubflowDocumentChecklistUpload', [
    ('varB_IsStaffEntry', BOOL(False)), ('varT_ApplicationId', REF('CreateDraft')),
    ('varT_IntroText', REF('$Label.PortalPhotoUpdateIntro'))], 'Certification')
subflow('Certification', 'Certification', 'SubflowApplicationCertification', [
    ('varT_AttestationText', STR('')), ('varT_ApplicantName', REF('GetApplicant.Name'))], 'GetGeneralInquiriesQueue',
    outputs=['varB_IsCertified', 'varT_CertifiedName', 'varDT_CertifiedDateTime'])
F.var('varB_IsCertified', 'Boolean', 'Whether the applicant ticked the certification.')
F.var('varT_CertifiedName', 'String', 'The name the applicant typed to certify.')
F.var('varDT_CertifiedDateTime', 'DateTime', 'When the applicant certified.')
F.lookup('GetGeneralInquiriesQueue', 'Get General Inquiries Queue', 'Group',
         [('DeveloperName', 'EqualTo', STR('GeneralInquiries')), ('Type', 'EqualTo', STR('Queue'))], ['Id'],
         'CreateCase', first=True, sort=None)
F.formula('forT_Description', 'String',
          '"Photo update requested on the portal. Check the photo on the Checklist: accepting it closes this case, and the photo '
          'prints on the person\'s licenses from then on." & BR() & BR() & "Certified by " & {!varT_CertifiedName} & "."',
          'The Case description: what staff do, and the certification.')
F.create_one('CreateCase', 'Create Photo Update Case', 'Case', [
    ('AccountId', REF('GetApplicant.Id')), ('ContactId', REF('GetApplicant.PersonContactId')),
    ('Origin', STR('Web')), ('Type', STR('Photo Update')), ('Status', STR('New')),
    ('Subject', STR('Photo update request')), ('Description', REF('forT_Description')),
    ('OwnerId', REF('GetGeneralInquiriesQueue.Id'))], 'TransferDraft', 'CouldNotSubmit')
subflow('TransferDraft', 'Transfer Draft Documents', 'SubflowPreliminaryApplicationTransfer', [
    ('varT_PreliminaryApplicationId', REF('CreateDraft')), ('varT_ApplicationId', REF('CreateCase'))], 'DeleteDraft')
F.els['recordDeletes'].append(
    f'<recordDeletes><name>DeleteDraft</name><description>The photo has moved to the Case, so the draft is no longer needed '
    f'(there is no payment step).</description><label>Delete Draft</label>{loc()}{conn("Submitted")}'
    f'<filterLogic>and</filterLogic><filters><field>Id</field><operator>EqualTo</operator><value><elementReference>CreateDraft</elementReference></value></filters>'
    f'<object>PreliminaryApplicationRef</object></recordDeletes>')
end_screen('Submitted', 'Submitted', 'SUB',
    '<h2>Your photo has been sent</h2><p>Board staff will check it. Once it is accepted, it prints on your licenses, '
    'including Print my license. Until then your license shows the photo the Board already has, or none.</p>')
end_screen('CouldNotSubmit', 'Could Not Submit', 'CNS',
    '<p>Your photo could not be sent. Please try again later or contact the Board.</p>')

desc = ('Screen Flow: Case Photo Update Request. Portal form Update My Photo (page /update-my-photo, linked from My Licenses): '
        'a licensee uploads a photo of their face (a Photo of Applicant checklist item) for their printed license and certifies. '
        'The photo waits on a draft until they certify; then the form creates a Case (Origin Web, Type Photo Update) in the '
        'General Inquiries queue, moves the photo to it and deletes the draft. Staff accepting the photo closes the Case and the '
        'photo prints from then on (the newest accepted photo is used); returning it leaves the Case open, and the next time the licensee '
        'opens the form it asks them to replace the returned photo on that Case (a photo waiting for review gets a message instead of a second request). Like the other forms, '
        'the draft holds the saved-form link, a saved request is offered to continue, abandoned drafts are discarded (at most '
        'three per start), and the last screen links back to My Licenses. Person accounts only. Runs in system context like the '
        'other portal forms.')
label = 'Update My Photo'
els = F.els
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description><environments>Default</environments>' + ''.join(els['formulas'])
body += f'<interviewLabel>{label} {{!$Flow.CurrentDateTime}}</interviewLabel><label>{label}</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordDeletes'])
body += ''.join(els['recordLookups']) + '<runInMode>SystemModeWithoutSharing</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetRunningUser")}</start><status>Active</status>' + ''.join(els['subflows']) + ''.join(els['variables']) + '</Flow>\n'
head = '<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata"><apiVersion>66.0</apiVersion>'
open(os.path.join(OUT, 'ScreenFlowCasePhotoUpdateRequest.flow-meta.xml'), 'w').write(head + body)
print('written ScreenFlowCasePhotoUpdateRequest.flow-meta.xml')

# The portal page, with the schools forms' page writer (stable ids; keeps a page's translations when rewritten).
import schoolforms
schoolforms.page('updateMyPhoto', 'Update My Photo', 'update-my-photo',
                 'Add or change the photo printed on your license. Board staff check it before it is used.',
                 'ScreenFlowCasePhotoUpdateRequest')
