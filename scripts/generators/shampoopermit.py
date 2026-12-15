"""Writes the two Shampoo Assistant special permit forms, from the Board's 2026 paper forms (docs/Shampoo Assistant Permit
Applications.pdf, two pages):

  ScreenFlowIndividualApplicationShampooPermit      Shampoo Assistants Special Permit Application: filed when training
                                                    starts. Applicant, trainer (a current Cosmetologist), training salon
                                                    (a current salon license) and the date training begins. No fee, no
                                                    documents. Creates a New Licensure application, Application Type
                                                    Start of Training, which Decide approves without issuing a permit.
  ScreenFlowIndividualApplicationShampooCompletion  Shampoo Assistants Training Completion Application: filed after at
                                                    least 40 hours. The applicant picks their start of training
                                                    application (its Parent Application), the trainer certifies again,
                                                    the ID and Social Security card are uploaded and the $50 fee is paid
                                                    by card through Elavon. Creates a New Licensure application (New),
                                                    which Decide approves by issuing the permit (it expires on the
                                                    holder's birthday, from the Shampoo Assistant license type).

The trainer has no portal login, so the paper's trainer signature is the trainer's certification on the form: a ticked
statement with their typed name and license number (Jonathan, 15 Dec 2026; LSBC to confirm). The applicant certifies
through Subflow: Application Certification. Both forms also open for staff from New Application (input recordId).

Run: python3 -I scripts/generators/shampoopermit.py force-app/main/default/flows
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schoolforms as S
from schoolforms import Flow, display, inp, PHONE, e, LOC

PERMIT_FORM = 'Shampoo Assistants Special Permit Application'
COMPLETION_FORM = 'Shampoo Assistants Training Completion Application'
CHECK = 'The certification must be ticked.'


def start(f, form_name, after):
    """The applicant (staff's chosen person, or the signed-in portal user), the form's earlier drafts (a saved one is
    offered to continue; abandoned ones are discarded, at most three per start), then a new draft and after."""
    f.var('recordId', 'String', 'The applicant\'s Person Account when staff start this form from New Application. Blank on the portal, '
          'where the applicant is the signed-in user.', inp=True)
    f.lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', '=$User.Id')], ['Id', 'AccountId'], 'GetApplicant', first=True)
    f.formula('forT_ApplicantId', 'String', 'IF(ISBLANK({!recordId}), {!GetRunningUser.AccountId}, {!recordId})',
              'The applicant: the person staff chose when they start the form from New Application, otherwise the signed-in portal user.')
    f.formula('forB_IsStaffEntry', 'Boolean', 'NOT(ISBLANK({!recordId}))', 'True when staff are entering the form for an applicant (from New Application).')
    f.lookup('GetApplicant', 'Get Applicant', 'Account', [('Id', 'EqualTo', '=forT_ApplicantId')],
             ['Id', 'FirstName', 'LastName', 'PersonContactId'], 'IsTheApplicantFound', first=True)
    f.decide('IsTheApplicantFound', 'Is the Applicant Found?', [
        ('Found', 'Yes', [('GetApplicant.Id', 'IsNull', False)], 'GetEarlierDrafts', 'and')], 'NotAvailable')
    f.screen('NotAvailable', 'Not Available', [display('NA_Message',
             f'<p>Applications are for people signed in to the portal. Sign in, or call the Board at {PHONE}.</p>')], None, back=False, pause=False)
    f.lookup('GetEarlierDrafts', 'Get Earlier Drafts', 'PreliminaryApplicationRef', [
        ('OwnerId', 'EqualTo', '=$User.Id'), ('IsSubmitted', 'EqualTo', False), ('ApplicationName', 'EqualTo', form_name)],
        ['Id', 'SavedApplicationUrl', 'CreatedDate'], 'LoopThroughEarlierDrafts', sort='CreatedDate')
    f.loop('LoopThroughEarlierDrafts', 'Loop Through Earlier Drafts', 'GetEarlierDrafts', 'GetEarlierSavedForm', 'IsThereASavedApplication')
    f.formula('forT_EarlierGuid', 'String', 'SUBSTITUTE({!LoopThroughEarlierDrafts.SavedApplicationUrl}, "/LPI/s/continue-application?guid=", "")',
              'The earlier draft\'s interview GUID.')
    f.lookup('GetEarlierSavedForm', 'Get Earlier Saved Form', 'FlowInterview', [
        ('Guid', 'EqualTo', '=forT_EarlierGuid'), ('InterviewStatus', 'EqualTo', 'Paused')], ['Id'], 'WasTheEarlierDraftSaved', first=True)
    f.formula('forB_AbandonedDraft', 'Boolean', '{!LoopThroughEarlierDrafts.CreatedDate} < NOW() - 1',
              'A draft over a day old that was never saved for later was abandoned.')
    f.decide('WasTheEarlierDraftSaved', 'Was the Earlier Draft Saved?', [
        ('Saved', 'Saved', [('GetEarlierSavedForm.Id', 'IsNull', False)], 'AddSavedApplication', 'and'),
        ('Abandoned', 'Abandoned', [('forB_AbandonedDraft', 'EqualTo', True)], 'IsTheDiscardLimitReached', 'and')],
        'LoopThroughEarlierDrafts', default_label='In progress')
    f.var('varN_DiscardedDrafts', 'Number', 'How many abandoned drafts this start has discarded.', default=0, scale=0)
    f.decide('IsTheDiscardLimitReached', 'Is the Discard Limit Reached?', [
        ('LimitReached', 'Yes', [('varN_DiscardedDrafts', 'GreaterThanOrEqualTo', 3)], 'LoopThroughEarlierDrafts', 'and')], 'AddDiscardedDraft')
    f.assign('AddDiscardedDraft', 'Add Discarded Draft', [('varN_DiscardedDrafts', 'Add', 1)], 'DiscardAbandonedDraft')
    f.subflow('DiscardAbandonedDraft', 'Discard Abandoned Draft', 'SubflowPreliminaryApplicationDiscard', [
        ('varT_PreliminaryApplicationId', '=LoopThroughEarlierDrafts.Id')], 'LoopThroughEarlierDrafts')
    f.var('varT_SavedDraftIds', 'String', 'The saved drafts of this form.', coll=True)
    f.var('varT_SavedFormId', 'String', 'The paused interview of a saved draft.')
    f.formula('forT_SavedFormId', 'String', 'BLANKVALUE({!varT_SavedFormId}, {!GetEarlierSavedForm.Id})', 'The first saved form found.')
    f.assign('AddSavedApplication', 'Add Saved Application', [
        ('varT_SavedDraftIds', 'Add', '=LoopThroughEarlierDrafts.Id'), ('varT_SavedFormId', 'Assign', '=forT_SavedFormId')], 'LoopThroughEarlierDrafts')
    f.decide('IsThereASavedApplication', 'Is There a Saved Application?', [
        ('HasSavedApplication', 'Yes', [('varT_SavedFormId', 'IsNull', False)], 'SavedApplication', 'and')], 'CreateDraft')
    f.screen('SavedApplication', 'Saved Application', [display('SV_Message',
             f'<h2>You have a saved {form_name.lower()}</h2><p><a target="_self" href="/LPI/s/continue-application?interviewId={{!varT_SavedFormId}}">'
             f'<b>Continue your saved application</b></a> to pick up where you left off. Saved applications are kept for 30 days from when you '
             f'last worked on them.</p><p>Or start again. Your saved one, and anything uploaded to it, will be deleted.</p>')],
             'LoopThroughSavedDrafts', back=False, pause=False, next_label='Start again')
    f.loop('LoopThroughSavedDrafts', 'Loop Through Saved Drafts', 'varT_SavedDraftIds', 'DiscardSavedDraft', 'CreateDraft')
    f.subflow('DiscardSavedDraft', 'Discard Saved Draft', 'SubflowPreliminaryApplicationDiscard', [
        ('varT_PreliminaryApplicationId', '=LoopThroughSavedDrafts')], 'LoopThroughSavedDrafts')
    f.formula('forT_SavedApplicationUrl', 'String', '"/LPI/s/continue-application?guid=" & {!$Flow.InterviewGuid}',
              'Records this form\'s interview GUID on the draft, so a saved form can be found again.')
    f.create('CreateDraft', 'Create Draft', 'PreliminaryApplicationRef', [
        ('ApplicationName', form_name), ('ApplicationType', 'IndividualApplication'), ('OwnerId', '=$User.Id'), ('IsSubmitted', False),
        ('SavedApplicationUrl', '=forT_SavedApplicationUrl')], after)
    f.lookup('GetPermitType', 'Get Shampoo Assistant License Type', 'RegulatoryAuthorizationType', [('Name', 'EqualTo', 'Shampoo Assistant')],
             ['Id', 'Name'], None, first=True)


def back_screen(f, name, label, prefix, html):
    """An error screen that sends the applicant back with the real Back button (CLAUDE.md: a connector back resets radios)."""
    f.el['screens'].append(
        f'<screens><name>{name}</name><label>{e(label)}</label>{LOC}<allowBack>true</allowBack><allowFinish>false</allowFinish>'
        f'<allowPause>false</allowPause><backButtonLabel>Go back</backButtonLabel>'
        + display(prefix + '_Message', html) + display(prefix + '_FraudDisclaimer' + name, S.FRAUD_DISCLAIMER)
        + '<showFooter>true</showFooter><showHeader>false</showHeader></screens>')


def license_check(f, key, label, type_name, number_ref, nxt, not_found_html):
    """A current license of type_name whose number (Identifier) matches what was typed, with or without the L in front:
    a person's licenses are <number>-<code>, so the number matches the start."""
    f.formula(f'forT_{key}Number', 'String',
              f'IF(BEGINS(UPPER(TRIM({{!{number_ref}}})), "L") && ISNUMBER(MID(UPPER(TRIM({{!{number_ref}}})), 2, 1)), '
              f'MID(UPPER(TRIM({{!{number_ref}}})), 2, 80), UPPER(TRIM({{!{number_ref}}})))',
              f'The {label.lower()} number as typed, without spaces or the L printed in front.')
    f.formula(f'forT_{key}Prefix', 'String', f'{{!forT_{key}Number}} & "-"', f'The {label.lower()} number followed by a dash.')
    f.lookup(f'Get{key}Type', f'Get {type_name} License Type', 'RegulatoryAuthorizationType', [('Name', 'EqualTo', type_name)], ['Id'],
             f'Get{key}License', first=True)
    f.lookup(f'Get{key}License', f'Get {label}', 'BusinessLicense', [
        ('Identifier', 'EqualTo', f'=forT_{key}Number'), ('Status', 'EqualTo', 'Active'),
        ('RegulatoryAuthorizationTypeId', 'EqualTo', f'=Get{key}Type.Id'), ('PeriodEnd', 'GreaterThanOrEqualTo', '=$Flow.CurrentDateTime'),
        ('Identifier', 'StartsWith', f'=forT_{key}Prefix')], ['Id', 'Identifier', 'AccountId'], f'Is{key}Current', first=True,
        logic='(1 OR 5) AND 2 AND 3 AND 4')
    f.decide(f'Is{key}Current', f'Is the {label} Current?', [
        (f'{key}Current', 'Yes', [(f'Get{key}License.Id', 'IsNull', False)], nxt, 'and')], f'{key}NotFound')
    back_screen(f, f'{key}NotFound', f'{label} Not Found', key[:2].upper() + 'NF', not_found_html)


def trainer_fields(prefix, statement, defaults=None):
    d = defaults or {}
    return [
        inp(f'{prefix}_TrainerName', 'String', 'Cosmetologist name who will train' if prefix == 'TR' else 'Printed name of cosmetologist who trained',
            required=True, default=d.get('name')),
        inp(f'{prefix}_TrainerLicense', 'String', 'Cosmetologist\'s Louisiana license number', required=True, default=d.get('license'),
            help='The trainer\'s current Cosmetologist license number, as printed on their license.'),
    ], [
        display(f'{prefix}_Statement', statement),
        inp(f'{prefix}_TrainerCertify', 'Boolean', 'I am the cosmetologist named above, and I certify this statement. My typed name and license number are my signature.',
            required=True, rule=(CHECK, f'{{!{prefix}_TrainerCertify}}')),
    ]


def submitted(f, portal_html, staff_html):
    f.decide('IsStaffEnteringTheFormSubmitted', 'Is Staff Entering the Form?', [
        ('StaffEntrySubmitted', 'Yes', [('forB_IsStaffEntry', 'EqualTo', True)], 'Submitted', 'and')], 'SubmittedPortal')
    f.screen('SubmittedPortal', 'Submitted', [display('SUBP_Message', portal_html)], None, back=False, pause=False)
    f.screen('Submitted', 'Submitted (Staff)', [display('SUB_Message', staff_html)], None, back=False, pause=False, next_label='Finish')
    f.screen('CouldNotSave', 'Could Not Save', [display('CNS_Message',
             f'<p><b>The application could not be saved.</b> {{!$Flow.FaultMessage}}</p><p>Go back and try again, or call the Board at {PHONE}.</p>')],
             None, back=True, pause=False)


STAFF_DONE = ('<h2>The application is saved</h2><p>Find it on the person\'s Applications tab. Add any documents still to come with '
              '<b>Upload Documents</b> on the application, and record payments with <b>Record Payment</b>.</p>')


def certification(f, nxt):
    f.subflow('Certification', 'Certification', 'SubflowApplicationCertification', [
        ('varT_AttestationText', ''), ('varT_ApplicantName', '=varT_ApplicantName')], nxt,
        outputs=[('varB_IsCertified', 'varB_IsCertified'), ('varT_CertifiedName', 'varT_CertifiedName'),
                 ('varDT_CertifiedDateTime', 'varDT_CertifiedDateTime')])
    f.var('varB_IsCertified', 'Boolean', 'The applicant certified the form.')
    f.var('varT_CertifiedName', 'String', 'The name the applicant typed to certify.')
    f.var('varDT_CertifiedDateTime', 'DateTime', 'When the applicant certified.')


def applicant_details(f, nxt):
    f.subflow('ApplicantDetails', 'Applicant Details', 'SubflowApplicantDetails', [
        ('varT_AccountId', '=GetApplicant.Id'), ('varB_IsStaffEntry', '=forB_IsStaffEntry'), ('varB_AskGender', False)], nxt,
        outputs=[('varT_ApplicantName', 'varT_ApplicantName')])
    f.var('varT_ApplicantName', 'String', 'The applicant\'s full name, from Applicant Details.')


def record_type(f, nxt):
    f.lookup('GetNewLicensureRecordType', 'Get New Licensure Record Type', 'RecordType', [
        ('SobjectType', 'EqualTo', 'IndividualApplication'), ('DeveloperName', 'EqualTo', 'NewLicensure')], ['Id'], nxt, first=True)


def shampoo_permit(outdir):
    f = Flow('ScreenFlowIndividualApplicationShampooPermit', 'Shampoo Assistant Permit',
             'Screen Flow: Individual Application Shampoo Permit. The Shampoo Assistants Special Permit Application on the portal, filed when '
             'training starts: the applicant\'s details, the trainer (a cosmetologist with a current Cosmetologist license) and the training '
             'salon (a current salon license), both checked when the trainer screen is left, and the date training begins. The trainer certifies '
             'on the form (ticked statement, typed name and license number) and the applicant certifies. Creates a submitted New Licensure '
             'application for the Shampoo Assistant license type, Application Type Start of Training, with no fee and no documents; Decide '
             'approves it without issuing a permit. The permit comes from the Training Completion Application after 40 hours. Keeps a draft '
             'until certify, so it can be saved for later for 30 days. Runs in system context; it only uses the applicant\'s own records. '
             'Staff can also enter it for an applicant from New Application (input recordId).')
    start(f, PERMIT_FORM, 'Intro')
    f.screen('Intro', PERMIT_FORM, [display('IN_Intro',
             '<p><b>SHAMPOO ASSISTANTS SPECIAL PERMIT APPLICATION</b></p>'
             '<p>File this application when your training begins. Your trainer must be a cosmetologist with a current Louisiana license, '
             'and you train at a licensed salon for a minimum of 40 hours in shampooing.</p>'
             '<p><b>Upon completion of 40 hour training, please submit the Training Completion Application along with the required documents '
             'and the $50.00 fee, paid online by card.</b></p>')], 'ApplicantDetails', back=False)
    applicant_details(f, 'Trainer')
    names, cert = trainer_fields('TR',
        '<p>I, <b>{!TR_TrainerName}</b>, at <b>{!TR_SalonName}</b>, will train <b>{!varT_ApplicantName}</b> for a minimum of 40 hours in '
        'shampooing. Training will begin <b>{!TR_StartDate}</b>.</p>')
    f.screen('Trainer', 'Trainer', [display('TR_Heading', '<p><b>To be filled out by Cosmetology Trainer/Salon Trainer</b></p>')] + names + [
        inp('TR_SalonName', 'String', 'Salon name where applicant will be trained', required=True),
        inp('TR_SalonLicense', 'String', 'Salon license number (L#)', required=True,
            help='The salon\'s current Louisiana salon license number, as printed on its license.'),
        inp('TR_StartDate', 'Date', 'Date training will begin', required=True),
    ] + cert, 'GetTrainerType')
    license_check(f, 'Trainer', 'Trainer License', 'Cosmetologist', 'TR_TrainerLicense', 'GetSalonType',
                  '<p><b>We couldn\'t find a current Cosmetologist license with the number {!TR_TrainerLicense}.</b> The trainer must hold a '
                  'current Louisiana Cosmetologist license. Check the number on the trainer\'s license and go back to correct it, or call the '
                  f'Board at {PHONE}.</p>')
    license_check(f, 'Salon', 'Salon License', 'Salon', 'TR_SalonLicense', 'Certification',
                  '<p><b>We couldn\'t find a current salon license with the number {!TR_SalonLicense}.</b> Training must take place at a salon '
                  'with a current Louisiana salon license. Check the number on the salon\'s license and go back to correct it, or call the '
                  f'Board at {PHONE}.</p>')
    certification(f, 'GetNewLicensureRecordType')
    record_type(f, 'GetPermitType')
    f.el['recordLookups'][-1] = f.el['recordLookups'][-1]  # (GetPermitType is defined in start(); wire it below)
    f.el['recordLookups'] = [x.replace('<name>GetPermitType</name><label>Get Shampoo Assistant License Type</label>' + LOC + '<assignNullValuesIfNoRecordsFound>false</assignNullValuesIfNoRecordsFound>',
                                       '<name>GetPermitType</name><label>Get Shampoo Assistant License Type</label>' + LOC + '<assignNullValuesIfNoRecordsFound>false</assignNullValuesIfNoRecordsFound>' + S.conn('CreateApplication'))
                             for x in f.el['recordLookups']]
    f.create('CreateApplication', 'Create Application', 'IndividualApplication', [
        ('RecordTypeId', '=GetNewLicensureRecordType.Id'), ('AccountId', '=GetApplicant.Id'), ('LicenseTypeId', '=GetPermitType.Id'),
        ('Category', 'Permit'), ('ApplicationType', 'Start of Training'), ('Status', 'Submitted'), ('AppliedDate', '=$Flow.CurrentDateTime'),
        ('TrainerName__c', '=TR_TrainerName'), ('TrainerLicenseNumber__c', '=GetTrainerLicense.Identifier'),
        ('TrainingSalonName__c', '=TR_SalonName'), ('TrainingSalonLicenseNumber__c', '=GetSalonLicense.Identifier'),
        ('TrainingStartDate__c', '=TR_StartDate'), ('IsTrainerCertified__c', '=TR_TrainerCertify'),
        ('IsCertified__c', '=varB_IsCertified'), ('CertifiedName__c', '=varT_CertifiedName'), ('CertifiedDateTime__c', '=varDT_CertifiedDateTime')],
        'DeleteDraft', 'CouldNotSave')
    f.delete('DeleteDraft', 'Delete Draft', 'PreliminaryApplicationRef', 'CreateDraft', 'IsStaffEnteringTheFormSubmitted')
    submitted(f, '<h2>Your Shampoo Assistant special permit application has been submitted</h2><p>Your training can begin on the date given. '
                 'Once you have completed at least 40 hours, file the <b>Shampoo Assistants Training Completion Application</b> with your ID, '
                 'your Social Security card and the $50.00 fee. You can follow your application under <b>My Applications</b>.</p>', STAFF_DONE)
    f.write(outdir, 'GetRunningUser')


def shampoo_completion(outdir):
    f = Flow('ScreenFlowIndividualApplicationShampooCompletion', 'Shampoo Assistant Training Completion',
             'Screen Flow: Individual Application Shampoo Completion. The Shampoo Assistants Training Completion Application on the portal, '
             'filed after at least 40 hours of training: the applicant picks their start of training application (Shampoo Assistant, Start of '
             'Training), confirms their details, and the trainer certifies again (printed name, current Cosmetologist license number, ticked '
             'statement). The applicant uploads a state-issued ID or driver\'s license and their Social Security card (checklist template '
             'NewLicensureShampooAssistant), certifies and pays the $50.00 permit fee (Fee Schedule Shampoo Assistant Initial) online by card '
             'through Elavon. Creates a submitted New Licensure application (New) for the Shampoo Assistant license type, its Parent '
             'Application the start of training application; approving it in Decide issues the permit, which expires on the holder\'s '
             'birthday. Keeps a draft until certify, so it can be saved for later for 30 days. Runs in system context; it only uses the '
             'applicant\'s own records. Staff can also enter it for an applicant from New Application (input recordId).')
    start(f, COMPLETION_FORM, 'GetPermitType')
    f.el['recordLookups'] = [x.replace('<name>GetPermitType</name><label>Get Shampoo Assistant License Type</label>' + LOC + '<assignNullValuesIfNoRecordsFound>false</assignNullValuesIfNoRecordsFound>',
                                       '<name>GetPermitType</name><label>Get Shampoo Assistant License Type</label>' + LOC + '<assignNullValuesIfNoRecordsFound>false</assignNullValuesIfNoRecordsFound>' + S.conn('GetStartApplications'))
                             for x in f.el['recordLookups']]
    f.lookup('GetStartApplications', 'Get Start of Training Applications', 'IndividualApplication', [
        ('AccountId', 'EqualTo', '=GetApplicant.Id'), ('LicenseTypeId', 'EqualTo', '=GetPermitType.Id'), ('ApplicationType', 'EqualTo', 'Start of Training'),
        ('Status', 'NotEqualTo', 'Draft'), ('Status', 'NotEqualTo', 'Denied'), ('Status', 'NotEqualTo', 'Canceled')],
        ['Id', 'Name', 'TrainerName__c', 'TrainerLicenseNumber__c', 'TrainingSalonName__c', 'TrainingStartDate__c'], 'AreThereStartApplications', sort='CreatedDate', desc=True)
    f.decide('AreThereStartApplications', 'Is There a Start of Training Application?', [
        ('HasStart', 'Yes', [('GetStartApplications', 'IsEmpty', False)], 'ChooseStart', 'and')], 'NoStartApplication')
    f.screen('NoStartApplication', 'No Start of Training Application', [display('NS_Message',
             '<p>We don\'t have a <b>Shampoo Assistants Special Permit Application</b> from you. File that application when your training '
             f'begins, then this one once you have completed at least 40 hours. If you think this is wrong, call the Board at {PHONE}.</p>')],
             None, back=False, pause=False)
    f.collection_choices('choice_StartApplications', 'GetStartApplications', 'IndividualApplication', 'Name')
    f.screen('ChooseStart', COMPLETION_FORM, [
        display('CS_Intro', '<p><b>SHAMPOO ASSISTANTS TRAINING COMPLETION APPLICATION</b></p><p>File this application once you have completed '
                'at least 40 hours of training. Choose the special permit application you filed when your training began.</p>'
                '<p><b>Required documents:</b> a copy of your state-issued ID or driver\'s license, a copy of your Social Security card, and the '
                '$50.00 fee, paid online by card.</p>'),
        f'<fields><name>CS_Start</name><choiceReferences>choice_StartApplications</choiceReferences><dataType>String</dataType>'
        f'<fieldText>Your special permit application</fieldText><fieldType>DropdownBox</fieldType>'
        f'<inputsOnNextNavToAssocScrn>UseStoredValues</inputsOnNextNavToAssocScrn><isRequired>true</isRequired></fields>',
    ], 'GetStart', back=False)
    f.lookup('GetStart', 'Get Chosen Start of Training Application', 'IndividualApplication', [('Id', 'EqualTo', '=CS_Start')],
             ['Id', 'Name', 'TrainerName__c', 'TrainerLicenseNumber__c', 'TrainingSalonName__c', 'TrainingStartDate__c'], 'GetEarlierCompletion', first=True)
    f.lookup('GetEarlierCompletion', 'Get Earlier Completion Application', 'IndividualApplication', [
        ('ParentApplicationId', 'EqualTo', '=CS_Start'), ('Status', 'NotEqualTo', 'Denied'), ('Status', 'NotEqualTo', 'Canceled'),
        ('Status', 'NotEqualTo', 'Draft')], ['Id', 'Name'], 'IsThereAnEarlierCompletion', first=True)
    f.decide('IsThereAnEarlierCompletion', 'Was the Completion Already Filed?', [
        ('CompletionFiled', 'Yes', [('GetEarlierCompletion.Id', 'IsNull', False)], 'AlreadyFiled', 'and')], 'ApplicantDetails')
    back_screen(f, 'AlreadyFiled', 'Already Filed', 'AF',
                '<p><b>A Training Completion Application for {!GetStart.Name} was already filed ({!GetEarlierCompletion.Name}).</b> You can follow '
                f'it under My Applications. If you need help, call the Board at {PHONE}.</p>')
    applicant_details(f, 'Trainer')
    names, cert = trainer_fields('TC',
        '<p>I, <b>{!TC_TrainerName}</b>, trained <b>{!varT_ApplicantName}</b> for a minimum of 40 hours in shampooing at '
        '<b>{!GetStart.TrainingSalonName__c}</b>, starting <b>{!GetStart.TrainingStartDate__c}</b>.</p>',
        {'name': '=GetStart.TrainerName__c', 'license': '=GetStart.TrainerLicenseNumber__c'})
    f.screen('Trainer', 'Trainer', [display('TC_Heading', '<p><b>To be completed by the cosmetologist who trained you</b></p>')] + names + cert,
             'GetTrainerType')
    license_check(f, 'Trainer', 'Trainer License', 'Cosmetologist', 'TC_TrainerLicense', 'GenerateDraftChecklist',
                  '<p><b>We couldn\'t find a current Cosmetologist license with the number {!TC_TrainerLicense}.</b> The trainer must hold a '
                  'current Louisiana Cosmetologist license. Check the number on the trainer\'s license and go back to correct it, or call the '
                  f'Board at {PHONE}.</p>')
    f.subflow('GenerateDraftChecklist', 'Generate Draft Checklist', 'SubflowDocumentChecklistGenerate', [
        ('varT_ApplicationId', '=CreateDraft'), ('varT_AccountId', '=GetApplicant.Id'), ('varT_RecordType', 'IndividualApplication.NewLicensure'),
        ('varT_LicenseTypeName', 'Shampoo Assistant'), ('varT_ApplicationType', 'New')], 'UploadDocuments')
    f.subflow('UploadDocuments', 'Upload Documents', 'SubflowDocumentChecklistUpload', [
        ('varB_IsStaffEntry', '=forB_IsStaffEntry'), ('varT_ApplicationId', '=CreateDraft')], 'Certification')
    certification(f, 'GetNewLicensureRecordType')
    record_type(f, 'CreateApplication')
    f.create('CreateApplication', 'Create Application', 'IndividualApplication', [
        ('RecordTypeId', '=GetNewLicensureRecordType.Id'), ('AccountId', '=GetApplicant.Id'), ('LicenseTypeId', '=GetPermitType.Id'),
        ('ParentApplicationId', '=CS_Start'), ('Category', 'Permit'), ('ApplicationType', 'New'), ('Status', 'Submitted'),
        ('AppliedDate', '=$Flow.CurrentDateTime'), ('TrainerName__c', '=TC_TrainerName'), ('TrainerLicenseNumber__c', '=GetTrainerLicense.Identifier'),
        ('TrainingSalonName__c', '=GetStart.TrainingSalonName__c'), ('TrainingStartDate__c', '=GetStart.TrainingStartDate__c'),
        ('IsTrainerCertified__c', '=TC_TrainerCertify'), ('IsCertified__c', '=varB_IsCertified'), ('CertifiedName__c', '=varT_CertifiedName'),
        ('CertifiedDateTime__c', '=varDT_CertifiedDateTime')], 'CreateFee', 'CouldNotSave')
    f.create('CreateFee', 'Create Fee', 'RegulatoryTrxnFee', [
        ('AccountId', '=GetApplicant.Id'), ('ParentRecordId', '=CreateApplication'), ('Status', 'DUE'), ('DueDate', '=$Flow.CurrentDateTime'),
        ('Description', 'Shampoo Assistant special permit')], 'LookUpPermitFee', 'CouldNotSave')
    f.action('LookUpPermitFee', 'Look Up Permit Fee', 'FeeSchedule', 'runDecisionMatrix', [('FeeName', 'Shampoo Assistant Initial')], 'GetPermitProduct')
    f.lookup('GetPermitProduct', 'Get Permit Fee Product', 'Product2', [
        ('FeeCode__c', 'EqualTo', '=LookUpPermitFee.FeeCode'), ('FeeCode__c', 'IsNull', False)], ['Id'], 'CreatePermitFeeItem', first=True)
    f.formula('forT_ThisYear', 'String', 'TEXT(YEAR({!$Flow.CurrentDate}))', 'This year, the fee item\'s year.')
    f.create('CreatePermitFeeItem', 'Create Permit Fee Item', 'RegulatoryTrxnFeeItem', [
        ('RegulatoryTrxnFeeId', '=CreateFee'), ('Name', 'Shampoo Assistant Permit'), ('FeeAmount', '=LookUpPermitFee.Amount'),
        ('ForYear__c', '=forT_ThisYear'), ('CalculationInfo', 'Shampoo Assistant special permit fee (Permit), from the Fee Schedule.'),
        ('FeeProduct__c', '=GetPermitProduct.Id')], 'TransferDraft', 'CouldNotSave')
    f.subflow('TransferDraft', 'Transfer Draft', 'SubflowPreliminaryApplicationTransfer', [
        ('varT_PreliminaryApplicationId', '=CreateDraft'), ('varT_ApplicationId', '=CreateApplication')], 'GenerateChecklist')
    f.subflow('GenerateChecklist', 'Generate Checklist', 'SubflowDocumentChecklistGenerate', [
        ('varT_ApplicationId', '=CreateApplication'), ('varT_AccountId', '=GetApplicant.Id'), ('varT_RecordType', 'IndividualApplication.NewLicensure'),
        ('varT_LicenseTypeName', 'Shampoo Assistant'), ('varT_ApplicationType', 'New'), ('varB_LeaveOutReceipt', '=forB_IsStaffEntry')], 'SetPaymentIds')
    f.var('varT_FeeIds', 'String', 'The fees to pay.', coll=True)
    f.var('varT_ApplicationIds', 'String', 'The application the fees are for.', coll=True)
    f.assign('SetPaymentIds', 'Set Payment Ids', [('varT_FeeIds', 'Add', '=CreateFee'), ('varT_ApplicationIds', 'Add', '=CreateApplication')], 'Payment')
    f.subflow('Payment', 'Payment', 'SubflowApplicationPayment', [
        ('varB_IsStaffEntry', '=forB_IsStaffEntry'), ('varT_FeeIds', '=varT_FeeIds'), ('varT_ApplicationIds', '=varT_ApplicationIds')], 'DeleteDraft')
    f.delete('DeleteDraft', 'Delete Draft', 'PreliminaryApplicationRef', 'CreateDraft', 'IsStaffEnteringTheFormSubmitted')
    submitted(f, '<h2>Your Shampoo Assistant training completion application has been submitted</h2><p>The Board will review your documents '
                 'and payment, then mail your Shampoo Assistant special permit. You can follow your application under <b>My Applications</b>.</p>', STAFF_DONE)
    f.write(outdir, 'GetRunningUser')


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'force-app/main/default/flows'
    shampoo_permit(out)
    shampoo_completion(out)
