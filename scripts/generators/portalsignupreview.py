"""Generates ScreenFlowAccountReviewPortalSignUp.flow-meta.xml (staff, the Review Portal Sign-Up action on a person account).
Usage: python3 -I portalsignupreview.py <flows dir>

Someone new to the Board who signs up on the portal gets a person account with Portal Sign-Up Status Pending Approval and no
login (Sign Up, ScreenFlowAccountPortalRegistration). Staff open the person from the list view New-to-Board Sign-ups Awaiting
Approval and run this action. It shows what the person gave (name, date of birth, contact details, what they are signing up
to do) and anyone already on file with the same name or email, then:

- Approve: creates the portal login with Apex PortalUserRegistration (the portal's welcome email sends the set-password
  link), in the language the person chose, and marks the sign-up Approved. The login is created in its own transaction
  (an Apex action set to start a new transaction), because inserting a user and updating the account together is refused.
- Decline as not a real person or spam: deletes the person account when nothing is attached to it (no application,
  license, case, payment or relation to a business); otherwise marks it Declined. No email is sent.
- Decline for another reason (already on file, other): marks it Declined and emails the person the reason in English.

Every outcome records who reviewed it and when, on the person, and a completed task on the account. Runs in system context
with sharing; security.py restricts it to the desks in the access matrix's Portal Sign-Up Approval block.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flowlib as F

e, val, conn, loc = F.e, F.val, F.conn, F.loc
REF, STR, BOOL, cond = F.REF, F.STR, F.BOOL, F.cond
OUT = sys.argv[1]
for k in ['recordUpdates', 'recordDeletes', 'actionCalls', 'textTemplates']:
    F.els[k] = []


def update(name, label, idref, objname, assigns, nxt, fault):
    x = f'<recordUpdates><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}{conn(fault, "faultConnector")}'
    x += f'<filterLogic>and</filterLogic><filters><field>Id</field><operator>EqualTo</operator><value><elementReference>{idref}</elementReference></value></filters>'
    for f, v in assigns:
        x += f'<inputAssignments><field>{f}</field><value>{val(v)}</value></inputAssignments>'
    F.els['recordUpdates'].append(x + f'<object>{objname}</object></recordUpdates>')


def action(name, label, atype, aname, inputs, nxt, fault, model='CurrentTransaction'):
    x = f'<actionCalls><name>{name}</name><label>{e(label)}</label>{loc()}<actionName>{aname}</actionName><actionType>{atype}</actionType>'
    x += f'{conn(nxt)}{conn(fault, "faultConnector")}<flowTransactionModel>{model}</flowTransactionModel>'
    for n, v in inputs:
        x += f'<inputParameters><name>{n}</name><value>{val(v)}</value></inputParameters>'
    F.els['actionCalls'].append(x + '<storeOutputAutomatically>true</storeOutputAutomatically></actionCalls>')


def template(name, desc, text, plain=False):
    F.els['textTemplates'].append(f'<textTemplates><name>{name}</name><description>{e(desc)}</description>'
                                  f'<isViewedAsPlainText>{"true" if plain else "false"}</isViewedAsPlainText><text>{e(text)}</text></textTemplates>')


def end(name, label, html):
    F.screen(name, label, [F.display(f'{name}_Message', html)], None)


def choice(name, text):
    F.els['choices'].append(f'<choices><name>{name}</name><choiceText>{e(text)}</choiceText><dataType>String</dataType>'
                            f'<value><stringValue>{e(text)}</stringValue></value></choices>')


F.var('recordId', 'String', 'The person account. Named recordId because the quick action passes the record under that name.', inp=True)
F.var('varT_MatchRows', 'String', 'One line per person already on file with the same name or email, built in the loops.')
F.var('varB_HasRecords', 'Boolean', 'True when something is attached to the person account, so it is kept rather than deleted.', default=BOOL(False))

F.lookup('GetPerson', 'Get Person', 'Account', [('Id', 'EqualTo', REF('recordId'))],
         ['Id', 'Name', 'FirstName', 'LastName', 'IsPersonAccount', 'PersonContactId', 'PersonEmail', 'PersonMobilePhone',
          'PersonMailingStreet', 'PersonMailingCity', 'PersonMailingStateCode', 'PersonMailingPostalCode', 'DateOfBirth__pc',
          'PortalSignUpStatus__pc', 'PortalSignUpDate__pc', 'PortalSignUpReason__pc', 'PortalSignUpReasonDetails__pc',
          'PortalLanguageRequested__pc'], 'IsTheSignUpPending', first=True, sort=None)
F.decision('IsTheSignUpPending', 'Is the Sign-Up Pending Approval?', [
    ('Pending', 'Yes', [cond('GetPerson.PortalSignUpStatus__pc', 'EqualTo', STR('Pending Approval'))], 'GetSameName', 'and')], 'NotPending')
end('NotPending', 'Not Pending', '<p>This person has no portal sign-up waiting for approval. Review Portal Sign-Up is for people who signed up on '
    'the portal as new to the Board; their Portal Sign-Up Status is Pending Approval until it is reviewed.</p>')

# People already on file who may be the same person: same first and last name, or same email.
F.lookup('GetSameName', 'Get People With the Same Name', 'Account',
         [('IsPersonAccount', 'EqualTo', BOOL(True)), ('FirstName', 'EqualTo', REF('GetPerson.FirstName')),
          ('LastName', 'EqualTo', REF('GetPerson.LastName')), ('Id', 'NotEqualTo', REF('recordId'))],
         ['Id', 'Name', 'CertificationNumber__pc', 'PersonEmail', 'PersonMailingCity'], 'LoopThroughSameName', sort='CreatedDate')
F.loop('LoopThroughSameName', 'Loop Through People With the Same Name', 'GetSameName', 'AddSameNameRow', 'GetSameEmail')
template('textT_SameNameRow', 'One line for a person with the same name.',
         '<li><a href="/lightning/r/Account/{!LoopThroughSameName.Id}/view" target="_blank">{!LoopThroughSameName.Name}</a>, '
         'same name. Certification number {!LoopThroughSameName.CertificationNumber__pc}, {!LoopThroughSameName.PersonMailingCity}, '
         '{!LoopThroughSameName.PersonEmail}</li>')
F.assignment('AddSameNameRow', 'Add Same Name Row', [('varT_MatchRows', 'Add', REF('textT_SameNameRow'))], 'LoopThroughSameName')
F.lookup('GetSameEmail', 'Get People With the Same Email', 'Account',
         [('IsPersonAccount', 'EqualTo', BOOL(True)), ('PersonEmail', 'EqualTo', REF('GetPerson.PersonEmail')), ('Id', 'NotEqualTo', REF('recordId'))],
         ['Id', 'Name', 'CertificationNumber__pc', 'PersonMailingCity'], 'LoopThroughSameEmail', sort='CreatedDate')
F.loop('LoopThroughSameEmail', 'Loop Through People With the Same Email', 'GetSameEmail', 'AddSameEmailRow', 'Review')
template('textT_SameEmailRow', 'One line for a person with the same email.',
         '<li><a href="/lightning/r/Account/{!LoopThroughSameEmail.Id}/view" target="_blank">{!LoopThroughSameEmail.Name}</a>, '
         'same email. Certification number {!LoopThroughSameEmail.CertificationNumber__pc}, {!LoopThroughSameEmail.PersonMailingCity}</li>')
F.assignment('AddSameEmailRow', 'Add Same Email Row', [('varT_MatchRows', 'Add', REF('textT_SameEmailRow'))], 'LoopThroughSameEmail')
F.formula('forT_Matches', 'String',
          'IF(ISBLANK({!varT_MatchRows}), "<p>No one else on file has this name or email.</p>", '
          '"<p><b>Possibly the same person</b> (opens in a new tab):</p><ul>" & {!varT_MatchRows} & "</ul>")',
          'The list of people with the same name or email, or a note that there are none.')

choice('choice_Approve', 'Approve: create the portal login')
choice('choice_DeclineSpam', 'Decline: not a real person or spam')
choice('choice_DeclineOnFile', 'Decline: already on file')
choice('choice_DeclineOther', 'Decline: other reason')
F.formula('forT_Decision', 'String',
          'IF({!R_Decision} = {!choice_Approve}, "Approve", IF({!R_Decision} = {!choice_DeclineSpam}, "Spam", '
          'IF({!R_Decision} = {!choice_DeclineOnFile}, "Already on file", IF({!R_Decision} = {!choice_DeclineOther}, "Other", ""))))',
          'The decision chosen, as a short value for the decisions below.')
review = ('<p><b>{!GetPerson.Name}</b> signed up on {!GetPerson.PortalSignUpDate__pc} as new to the Board.</p>'
          '<p><b>Signing up to:</b> {!GetPerson.PortalSignUpReason__pc}{!forT_DetailsLine}</p>'
          '<p><b>Date of birth:</b> {!GetPerson.DateOfBirth__pc}<br><b>Email:</b> {!GetPerson.PersonEmail}<br>'
          '<b>Mobile:</b> {!GetPerson.PersonMobilePhone}<br><b>Mailing address:</b> {!GetPerson.PersonMailingStreet}, '
          '{!GetPerson.PersonMailingCity}, {!GetPerson.PersonMailingStateCode} {!GetPerson.PersonMailingPostalCode}<br>'
          '<b>Portal language:</b> {!forT_LanguageName}</p>{!forT_Matches}')
radio = ('<fields><name>R_Decision</name><choiceReferences>choice_Approve</choiceReferences><choiceReferences>choice_DeclineSpam</choiceReferences>'
         '<choiceReferences>choice_DeclineOnFile</choiceReferences><choiceReferences>choice_DeclineOther</choiceReferences>'
         '<dataType>String</dataType><fieldText>Decision</fieldText><fieldType>RadioButtons</fieldType><isRequired>true</isRequired></fields>')
# Two boxes, each shown for its decision: a screen field's validation runs only when the box has a value, so the message
# for "other reason" is made required by showing a required box rather than by a validation rule.
def message_box(name, choice_ref, required):
    return (f'<fields><name>{name}</name><fieldText>Message to the applicant</fieldText><fieldType>LargeTextArea</fieldType>'
            '<helpText>Included in the email that tells them the sign-up was declined. Say what to do next, for example sign up with their '
            f'license number or call the Board.</helpText><isRequired>{"true" if required else "false"}</isRequired>'
            '<visibilityRule><conditionLogic>and</conditionLogic>'
            f'<conditions><leftValueReference>R_Decision</leftValueReference><operator>EqualTo</operator><rightValue><elementReference>{choice_ref}</elementReference></rightValue></conditions>'
            '</visibilityRule></fields>')
message = message_box('R_MessageOnFile', 'choice_DeclineOnFile', False) + message_box('R_MessageOther', 'choice_DeclineOther', True)
F.formula('forT_Message', 'String', 'IF({!forT_Decision} = "Other", {!R_MessageOther}, IF({!forT_Decision} = "Already on file", {!R_MessageOnFile}, ""))',
          'The message to the applicant from the box shown for the decision chosen.')
F.formula('forT_DetailsLine', 'String', 'IF(ISBLANK({!GetPerson.PortalSignUpReasonDetails__pc}), "", "<br><b>Details:</b> " & {!GetPerson.PortalSignUpReasonDetails__pc})',
          'The reason details line, left out when there are none.')
F.screen('Review', 'Review Portal Sign-Up', [F.display('R_Details', review), radio, message], 'WhatIsTheDecision', next_label='Save Decision')

F.decision('WhatIsTheDecision', 'What Is the Decision?', [
    ('Approve', 'Approve', [cond('forT_Decision', 'EqualTo', STR('Approve'))], 'CreatePortalUser', 'and'),
    ('Spam', 'Spam', [cond('forT_Decision', 'EqualTo', STR('Spam'))], 'GetApplications', 'and')], 'DeclineSignUp', 'Declined for another reason')

# Approve
action('CreatePortalUser', 'Create Portal User', 'apex', 'PortalUserRegistration',
       [('accountId', REF('recordId')), ('email', REF('GetPerson.PersonEmail')), ('languageCode', REF('forT_LanguageCode'))],
       'WasTheLoginCreated', 'CouldNotCreateLogin', model='NewTransaction')
F.formula('forT_LanguageName', 'String', 'CASE(TEXT({!GetPerson.PortalLanguageRequested__pc}), "es", "Spanish", "vi", "Vietnamese", "English")',
          'The portal language chosen at sign-up, as a name.')
F.formula('forT_LanguageCode', 'String', 'BLANKVALUE(TEXT({!GetPerson.PortalLanguageRequested__pc}), "en_US")',
          'The language the login is created in: the one chosen at sign-up, or English.')
F.decision('WasTheLoginCreated', 'Was the Login Created?', [
    ('Created', 'Yes', [cond('CreatePortalUser.userId', 'IsNull', BOOL(False))], 'ApproveSignUp', 'and')], 'LoginNotCreated')
end('LoginNotCreated', 'Login Not Created', '<p>The login was not created: {!CreatePortalUser.errorMessage}</p>'
    '<p>The sign-up is still Pending Approval. If the email is already used by another login, call the applicant for another address, '
    'change Email on the person account, and run Review Portal Sign-Up again.</p>')
end('CouldNotCreateLogin', 'Could Not Create Login', '<p>The login could not be created: {!$Flow.FaultMessage}</p><p>The sign-up is still Pending Approval.</p>')
update('ApproveSignUp', 'Set Portal Sign-Up Status to Approved', 'recordId', 'Account', [
    ('PortalSignUpStatus__pc', STR('Approved')), ('PortalSignUpReviewedBy__pc', REF('$User.Id')),
    ('PortalSignUpReviewedDate__pc', REF('$Flow.CurrentDateTime'))], 'CreateApprovedTask', 'CouldNotSave')
F.create_one('CreateApprovedTask', 'Create Approved Task', 'Task', [
    ('WhatId', REF('recordId')), ('Subject', STR('Portal sign-up approved')), ('Status', STR('Completed')),
    ('ActivityDate', REF('$Flow.CurrentDate')), ('Description', STR('Portal login created; the applicant was emailed a link to set a password.'))],
    'Approved', 'Approved')
end('Approved', 'Approved', '<p>Approved. The portal login for <b>{!GetPerson.Name}</b> is created and a link to set a password has been sent '
    'to {!GetPerson.PersonEmail}. The portal licenses and permissions are added within a minute or two.</p>')

# Decline as spam: delete when nothing is attached
F.lookup('GetApplications', 'Get Applications', 'IndividualApplication', [('AccountId', 'EqualTo', REF('recordId'))], ['Id'],
         'GetLicenses', first=True, sort=None)
F.lookup('GetLicenses', 'Get Licenses', 'BusinessLicense', [('AccountId', 'EqualTo', REF('recordId'))], ['Id'], 'GetCases', first=True, sort=None)
F.lookup('GetCases', 'Get Cases', 'Case', [('AccountId', 'EqualTo', REF('recordId'))], ['Id'], 'GetPayments', first=True, sort=None)
F.lookup('GetPayments', 'Get Payments', 'Payment__c', [('Account__c', 'EqualTo', REF('recordId'))], ['Id'], 'GetRelations', first=True, sort=None)
F.lookup('GetRelations', 'Get Relations to Businesses', 'AccountContactRelation',
         [('ContactId', 'EqualTo', REF('GetPerson.PersonContactId')), ('IsDirect', 'EqualTo', BOOL(False))], ['Id'], 'IsAnythingAttached', first=True, sort=None)
F.decision('IsAnythingAttached', 'Is Anything Attached to the Person?', [
    ('Attached', 'Yes', [cond('GetApplications.Id', 'IsNull', BOOL(False)), cond('GetLicenses.Id', 'IsNull', BOOL(False)),
                         cond('GetCases.Id', 'IsNull', BOOL(False)), cond('GetPayments.Id', 'IsNull', BOOL(False)),
                         cond('GetRelations.Id', 'IsNull', BOOL(False))], 'SetHasRecords', 'or')], 'DeletePerson')
F.assignment('SetHasRecords', 'Set Has Records to True', [('varB_HasRecords', 'Assign', BOOL(True))], 'DeclineSignUp')
F.els['recordDeletes'].append(
    f'<recordDeletes><name>DeletePerson</name><description>A spam sign-up with nothing attached is removed with its person account.</description>'
    f'<label>Delete Person Account</label>{loc()}{conn("Deleted")}{conn("CouldNotSave", "faultConnector")}<inputReference>GetPerson</inputReference></recordDeletes>')
end('Deleted', 'Deleted', '<p>Declined. The sign-up and its person account have been deleted. No email was sent.</p>')

# Decline: keep the person, record the reason, email unless spam
F.formula('forT_DeclineReason', 'String', 'IF({!forT_Decision} = "Approve", "", IF({!forT_Decision} = "Spam", "Not a real person or spam", {!forT_Decision}))',
          'The Portal Sign-Up Decline Reason value for the decision chosen.')
update('DeclineSignUp', 'Set Portal Sign-Up Status to Declined', 'recordId', 'Account', [
    ('PortalSignUpStatus__pc', STR('Declined')), ('PortalSignUpDeclineReason__pc', REF('forT_DeclineReason')),
    ('PortalSignUpReviewedBy__pc', REF('$User.Id')), ('PortalSignUpReviewedDate__pc', REF('$Flow.CurrentDateTime'))],
    'CreateDeclinedTask', 'CouldNotSave')
F.create_one('CreateDeclinedTask', 'Create Declined Task', 'Task', [
    ('WhatId', REF('recordId')), ('Subject', STR('Portal sign-up declined')), ('Status', STR('Completed')),
    ('ActivityDate', REF('$Flow.CurrentDate')), ('Description', REF('textT_TaskDescription'))], 'IsItSpam', 'IsItSpam')
template('textT_TaskDescription', 'The declined task\'s description: the reason and any message sent.',
         'Reason: {!forT_DeclineReason}\nMessage to the applicant: {!forT_Message}', plain=True)
F.decision('IsItSpam', 'Is It Declined as Spam?', [
    ('DeclinedAsSpam', 'Yes', [cond('forT_Decision', 'EqualTo', STR('Spam'))], 'DeclinedKept', 'and')], 'SendDeclinedEmail')
end('DeclinedKept', 'Declined and Kept', '<p>Declined as not a real person or spam. The person account was <b>not</b> deleted because records are '
    'attached to it (an application, license, case, payment or relation to a business). No email was sent.</p>')
template('textT_DeclinedEmail', 'The email to an applicant whose sign-up was declined. English: emails stay in English.',
         'Hello {!GetPerson.FirstName},\n\nThe Louisiana State Board of Cosmetology could not approve your sign-up for the licensing portal.\n\n'
         '{!forT_Message}\n\nIf you have questions, please call the Board at 225-756-3404.\n\nLouisiana State Board of Cosmetology', plain=True)
action('SendDeclinedEmail', 'Send Declined Email', 'emailSimple', 'emailSimple', [
    ('emailAddresses', REF('GetPerson.PersonEmail')), ('emailSubject', STR('Your LSBC portal sign-up')),
    ('emailBody', REF('textT_DeclinedEmail')), ('senderType', STR('OrgWideEmailAddress')), ('senderAddress', REF('$Label.NoReplyEmailAddress'))],
    'Declined', 'DeclinedNoEmail')
end('Declined', 'Declined', '<p>Declined. {!GetPerson.FirstName} has been emailed at {!GetPerson.PersonEmail}.</p>')
end('DeclinedNoEmail', 'Declined, Email Not Sent', '<p>Declined, but the email could not be sent: {!$Flow.FaultMessage}</p><p>Call or email the applicant yourself.</p>')
end('CouldNotSave', 'Could Not Save', '<p>The decision could not be saved: {!$Flow.FaultMessage}</p>')

label = 'Screen Flow: Account Review Portal Sign-Up'
desc = ('Staff action Review Portal Sign-Up on a person account whose portal sign-up (as new to the Board) is Pending Approval. Shows what '
        'the person gave and anyone on file with the same name or email. Approve creates the portal login (Apex PortalUserRegistration, '
        'in its own transaction) and the portal emails a set-password link. Decline as spam deletes the person account when nothing is '
        'attached; other declines keep it, record the reason and email the applicant. Records the reviewer, time and a completed task.')
els = F.els
body = ''.join(els['actionCalls']) + ''.join(els['assignments']) + ''.join(els['choices']) + ''.join(els['decisions'])
body += f'<description>{e(desc)}</description><environments>Default</environments>' + ''.join(els['formulas'])
body += f'<interviewLabel>{e(label)} {{!$Flow.CurrentDateTime}}</interviewLabel><label>{e(label)}</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordDeletes'])
body += ''.join(els['recordLookups']) + ''.join(els['recordUpdates'])
body += '<runInMode>SystemModeWithoutSharing</runInMode>' + ''.join(els['screens'])  # without sharing: a spam account belongs to the guest owner, and only its owner (or above) could delete it
body += f'<start>{loc()}{conn("GetPerson")}</start><status>Active</status>' + ''.join(els['textTemplates']) + ''.join(els['variables']) + '</Flow>\n'
head = '<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata"><apiVersion>66.0</apiVersion>'
open(os.path.join(OUT, 'ScreenFlowAccountReviewPortalSignUp.flow-meta.xml'), 'w').write(head + body)
print('written ScreenFlowAccountReviewPortalSignUp.flow-meta.xml')
