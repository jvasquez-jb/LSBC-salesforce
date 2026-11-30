"""Writes the On Hold flows for Individual and Business License Applications, and adds the background step to their
after-save triggers.

When staff doubt a document, they put the application On Hold: the applicant must come to the Board office to be
verified in person before it goes on (Jonathan, 30 Nov 2026). Staff tell the applicant themselves (no email).
- Place On Hold (header action PlaceOnHold): records the reason, the status it had and the date, sets On Hold, adds the
  In-Person Verification Required stop code on the holder (unless one is open) and gives the staff member a task to
  notify the applicant.
- Release Hold (header action ReleaseHold): staff confirm they verified the applicant in person; the application goes
  back to the status it had, the verifier and time are stamped, and the stop code ends unless another application of
  the same holder is still On Hold.
- <Object> Schedule: Expired On Hold Applications, nightly at 01:30 (org time): an application On Hold for 30 days or
  more is closed (an Individual Application Denied, since the applicant did not come in; a Business License Application
  Canceled, as it has no Denied status), with the reason in Decision Reason; its fees still Due or Partially Paid are
  canceled, as Decide does when it refuses an application; and the applicant's portal login is deactivated through the
  Apex action PortalLoginDeactivation (a user can't be changed in the same transaction as the application, so it runs
  a moment later). For a person's application the login is the person's; for a business application, the portal login
  that submitted it. Staff reactivate by hand (Admin Guide).
Validation rules StatusOnHoldOnlyThroughPlaceOnHold and StatusLeaveOnHoldOnlyThroughVerification keep the status in
step with these actions.

The after-save triggers can't take the deactivation as a Run Asynchronously path: their start conditions are formulas,
and an asynchronous path needs an Is Changed condition.

Run: python3 -I scripts/generators/onhold.py force-app/main/default/flows
Then rerun security.py (it sets the staff actions' run mode and restriction).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schoolforms as S
from schoolforms import e, conn, LOC, display, inp, textarea

ON_HOLD = 'On Hold'
EXPIRED_REASON = 'In-person verification not completed within 30 days of being put On Hold.'
CATEGORY = 'InPersonVerificationRequired'
CLOSED = ['Approved', 'Approved with Conditions', 'Denied', 'Canceled']
# The status an application gets when nobody verified in person within 30 days (Jonathan, 30 Nov 2026: denied, since the
# applicant failed to come in). Business License Application has no Denied value, so it is Canceled, as in Decide.
EXPIRED_STATUS = {'IndividualApplication': 'Denied', 'BusinessLicenseApplication': 'Canceled'}

OBJECTS = {
    'IndividualApplication': ('Individual Application', 'ScreenFlowIndividualApplication'),
    'BusinessLicenseApplication': ('Business License Application', 'ScreenFlowBusinessLicenseApplication'),
}


class StaffFlow(S.Flow):
    """A staff action or schedule: Lightning screens with Finish, no portal links, no disclaimer."""

    def __init__(self, api, label, desc, process='Flow'):
        super().__init__(api, label, desc, process, disclaimer=False)
        self.el.setdefault('recordUpdates', [])

    def screen(self, name, label, fields, nxt, next_label=None, back=False):
        x = (f'<screens><name>{name}</name><label>{e(label)}</label>{LOC}<allowBack>{"true" if back else "false"}</allowBack>'
             f'<allowFinish>true</allowFinish><allowPause>false</allowPause>{conn(nxt)}' + ''.join(fields))
        if next_label:
            x += f'<nextOrFinishButtonLabel>{e(next_label)}</nextOrFinishButtonLabel>'
        self.el['screens'].append(x + '<showFooter>true</showFooter><showHeader>true</showHeader></screens>')

    def update_where(self, name, label, obj, filters, assigns, nxt, fault=None):
        x = f'<recordUpdates><name>{name}</name><label>{e(label)}</label>{LOC}{conn(nxt)}{conn(fault, "faultConnector")}<filterLogic>and</filterLogic>'
        for f, op, v in filters:
            x += f'<filters><field>{f}</field><operator>{op}</operator><value>{S.val(v)}</value></filters>'
        for f, v in assigns:
            x += f'<inputAssignments><field>{f}</field><value>{S.val(v)}</value></inputAssignments>'
        self.el['recordUpdates'].append(x + f'<object>{obj}</object></recordUpdates>')

    def write_with(self, outdir, start, run_mode):
        S.Flow.write(self, outdir, None)
        path = os.path.join(outdir, self.api + '.flow-meta.xml')
        x = open(path).read()
        x = x.replace(f'<start>{LOC}</start>', start).replace('<runInMode>SystemModeWithoutSharing</runInMode>', f'<runInMode>{run_mode}</runInMode>')
        open(path, 'w').write(x)


def stop_code_lookups(f, account_ref, nxt):
    f.lookup('GetVerificationCategory', 'Get In-Person Verification Category', 'RecordAlertCategory',
             [('DeveloperName', 'EqualTo', CATEGORY)], ['Id'], 'GetOpenStopCode', first=True)
    f.lookup('GetOpenStopCode', 'Get Open In-Person Verification Stop Code', 'RecordAlert',
             [('WhatId', 'EqualTo', '=' + account_ref), ('RecordAlertCategoryId', 'EqualTo', '=GetVerificationCategory.Id'),
              ('IsActive', 'EqualTo', True)], ['Id'], nxt, first=True)


def place_on_hold(outdir, obj, label, prefix):
    f = StaffFlow(f'{prefix}PlaceOnHold', f'Screen Flow: {label} Place On Hold',
                  f'Screen Flow: {label} Place On Hold. From the Place On Hold action: staff who doubt a document put the application On Hold '
                  'until the applicant is verified in person at the Board office. Records the reason, the status it had and the date, sets On Hold, '
                  'adds the In-Person Verification Required stop code on the holder unless one is open, and gives the staff member a task to '
                  'notify the applicant (no email is sent). An application still On Hold after 30 days is closed by the nightly schedule.')
    f.var('recordId', 'String', 'The application, passed by the Place On Hold action.', inp=True)
    f.lookup('GetApplication', 'Get Application', obj, [('Id', 'EqualTo', '=recordId')], ['Id', 'Name', 'Status', 'AccountId'],
             'IsItOpen', first=True)
    f.decide('IsItOpen', 'Is the Application Open?', [
        ('AlreadyOnHold', 'Already On Hold', [('GetApplication.Status', 'EqualTo', ON_HOLD)], 'AlreadyOnHoldMessage', 'and'),
        ('Closed', 'Closed', [('GetApplication.Status', 'EqualTo', s) for s in CLOSED], 'ClosedMessage', 'or'),
    ], 'EnterReason', 'Open')
    f.screen('EnterReason', 'Enter Reason', [
        display('ER_Intro', '<p><b>Put {!GetApplication.Name} On Hold</b></p><p>Use this when a document on the application may not be genuine. '
                'The applicant must come to the Board office with their original identification to be verified in person before the '
                'application can go on. The holder gets the In-Person Verification Required stop code, so their licenses are not printed '
                'until then.</p><p>You notify the applicant yourself: a task is added to remind you. If they are not verified within 30 days, '
                'the application is closed and their portal login is deactivated.</p>'),
        textarea('ER_Reason', 'Why is the application being put On Hold?', required=True),
    ], 'SetOnHold', next_label='Put On Hold')
    f.formula('forT_StatusBefore', 'String', 'TEXT({!GetApplication.Status})', 'The status the application had before the hold.')
    f.formula('forT_StopCodeDescription', 'String', '"Application " & {!GetApplication.Name} & " put On Hold: " & {!ER_Reason}',
              'The stop code description: which application and why.')
    f.formula('forDT_OpenStopCodeEnd', 'DateTime', 'DATETIMEVALUE("4000-12-31 00:00:00")',
              'An open stop code carries 31 December 4000, because the end date is required.')
    f.update('SetOnHold', 'Set Status to On Hold', obj, 'recordId', [
        ('Status', ON_HOLD), ('StatusBeforeHold__c', '=forT_StatusBefore'), ('OnHoldDate__c', '=$Flow.CurrentDate'),
        ('OnHoldReason__c', '=ER_Reason')], 'GetVerificationCategory', 'CouldNotPutOnHold')
    stop_code_lookups(f, 'GetApplication.AccountId', 'IsThereAnOpenStopCode')
    f.decide('IsThereAnOpenStopCode', 'Is There an Open Stop Code?', [
        ('Open', 'Yes', [('GetOpenStopCode.Id', 'IsNull', False)], 'CreateReminderTask', 'and')], 'CreateStopCode')
    f.create('CreateStopCode', 'Create Stop Code', 'RecordAlert', [
        ('WhatId', '=GetApplication.AccountId'), ('RecordAlertCategoryId', '=GetVerificationCategory.Id'),
        ('Subject', 'In-Person Verification Required'), ('Description', '=forT_StopCodeDescription'), ('Severity', 'Error'),
        ('EffectiveDate', '=$Flow.CurrentDateTime'), ('ValidUntilDate', '=forDT_OpenStopCodeEnd'), ('IsActive', True)],
        'CreateReminderTask', 'CouldNotPutOnHold')
    f.create('CreateReminderTask', 'Create Reminder Task', 'Task', [
        ('WhatId', '=recordId'), ('OwnerId', '=$User.Id'), ('Subject', 'Notify applicant: in-person verification required'),
        ('ActivityDate', '=$Flow.CurrentDate'), ('Status', 'Not Started'), ('Priority', 'High'), ('Description', '=ER_Reason')],
        'PutOnHold', 'CouldNotPutOnHold')
    f.screen('PutOnHold', 'Put On Hold', [display('POH_Message',
             '<p><b>{!GetApplication.Name} is On Hold.</b></p><p>Now tell the applicant they must come to the Board office with their '
             'original identification within 30 days. The task on the application reminds you. When they have been verified, use '
             'Release Hold.</p>')], None, next_label='Done')
    f.screen('AlreadyOnHoldMessage', 'Already On Hold', [display('AOH_Message',
             '<p>This application is already On Hold. Use Release Hold once the applicant has been verified in person.</p>')], None, next_label='Done')
    f.screen('ClosedMessage', 'Closed', [display('CL_Message',
             '<p>This application is {!GetApplication.Status}, so it can\'t be put On Hold.</p>')], None, next_label='Done')
    f.screen('CouldNotPutOnHold', 'Could Not Put On Hold', [display('CNPOH_Message',
             '<p>The hold could not be completed. Check the application\'s status and its stop codes, and try again.</p><p>{!$Flow.FaultMessage}</p>')],
             None, next_label='Done')
    f.write_with(outdir, f'<start>{LOC}{conn("GetApplication")}</start>', 'DefaultMode')


def release_hold(outdir, obj, label, prefix):
    f = StaffFlow(f'{prefix}ReleaseHold', f'Screen Flow: {label} Release Hold',
                  f'Screen Flow: {label} Release Hold. From the Release Hold action, once staff have verified the applicant in person at the '
                  'Board office: the application goes back to the status it had before the hold (In Review if none was recorded), the '
                  'verifier and the time are recorded, a completed task is logged, and the In-Person Verification Required stop code ends '
                  'unless another application of the same holder is still On Hold.')
    f.var('recordId', 'String', 'The application, passed by the Release Hold action.', inp=True)
    f.lookup('GetApplication', 'Get Application', obj, [('Id', 'EqualTo', '=recordId')],
             ['Id', 'Name', 'Status', 'AccountId', 'StatusBeforeHold__c', 'OnHoldReason__c'], 'IsItOnHold', first=True)
    f.decide('IsItOnHold', 'Is the Application On Hold?', [
        ('OnHold', 'Yes', [('GetApplication.Status', 'EqualTo', ON_HOLD)], 'ConfirmVerification', 'and')], 'NotOnHoldMessage')
    f.screen('ConfirmVerification', 'Confirm Verification', [
        display('CV_Intro', '<p><b>Release the hold on {!GetApplication.Name}</b></p><p>Reason it was put On Hold: {!GetApplication.OnHoldReason__c}</p>'
                '<p>Release the hold only after you have seen the applicant and their original identification at the Board office.</p>'),
        inp('CV_Verified', 'Boolean', 'I verified the applicant in person with their original identification.', required=True),
        textarea('CV_Notes', 'Notes (optional)'),
    ], 'ReleaseHold', next_label='Release Hold')
    f.formula('forT_StatusAfter', 'String',
              'IF(ISBLANK({!GetApplication.StatusBeforeHold__c}) || {!GetApplication.StatusBeforeHold__c} = "On Hold", "In Review", {!GetApplication.StatusBeforeHold__c})',
              'The status the application goes back to: the one it had before the hold, or In Review.')
    f.update('ReleaseHold', 'Release Hold', obj, 'recordId', [
        ('Status', '=forT_StatusAfter'), ('InPersonVerifiedDate__c', '=$Flow.CurrentDateTime'), ('InPersonVerifiedBy__c', '=$User.Id'),
        ('OnHoldDate__c', None), ('StatusBeforeHold__c', None)], 'GetOtherApplicationOnHold', 'CouldNotReleaseHold')
    f.lookup('GetOtherApplicationOnHold', 'Get Other Application On Hold', obj,
             [('AccountId', 'EqualTo', '=GetApplication.AccountId'), ('Status', 'EqualTo', ON_HOLD), ('Id', 'NotEqualTo', '=recordId')],
             ['Id'], 'IsAnotherApplicationOnHold', first=True)
    f.decide('IsAnotherApplicationOnHold', 'Is Another Application On Hold?', [
        ('Another', 'Yes', [('GetOtherApplicationOnHold.Id', 'IsNull', False)], 'CreateVerifiedTask', 'and')], 'GetVerificationCategory')
    stop_code_lookups(f, 'GetApplication.AccountId', 'IsThereAnOpenStopCode')
    f.decide('IsThereAnOpenStopCode', 'Is There an Open Stop Code?', [
        ('Open', 'Yes', [('GetOpenStopCode.Id', 'IsNull', False)], 'EndStopCodes', 'and')], 'CreateVerifiedTask')
    f.update_where('EndStopCodes', 'End In-Person Verification Stop Codes', 'RecordAlert', [
        ('WhatId', 'EqualTo', '=GetApplication.AccountId'), ('RecordAlertCategoryId', 'EqualTo', '=GetVerificationCategory.Id'),
        ('IsActive', 'EqualTo', True)], [('IsActive', False), ('ValidUntilDate', '=$Flow.CurrentDateTime')], 'CreateVerifiedTask', 'CouldNotReleaseHold')
    f.create('CreateVerifiedTask', 'Create Verified Task', 'Task', [
        ('WhatId', '=recordId'), ('OwnerId', '=$User.Id'), ('Subject', 'Verified in person; hold released'),
        ('ActivityDate', '=$Flow.CurrentDate'), ('Status', 'Completed'), ('Description', '=CV_Notes')], 'Released', 'CouldNotReleaseHold')
    f.screen('Released', 'Released', [display('RE_Message',
             '<p><b>The hold is released.</b> {!GetApplication.Name} is back to {!forT_StatusAfter}.</p>')], None, next_label='Done')
    f.screen('NotOnHoldMessage', 'Not On Hold', [display('NOH_Message',
             '<p>This application is not On Hold.</p>')], None, next_label='Done')
    f.screen('CouldNotReleaseHold', 'Could Not Release Hold', [display('CNRH_Message',
             '<p>The hold could not be released. Try again, or ask an administrator.</p><p>{!$Flow.FaultMessage}</p>')], None, next_label='Done')
    f.write_with(outdir, f'<start>{LOC}{conn("GetApplication")}</start>', 'DefaultMode')


def expiry_schedule(outdir, obj, label):
    api = f'{obj}ScheduleExpiredOnHoldApplications'
    f = StaffFlow(api, f'{label} Schedule: Expired On Hold Applications',
                  f'{label} Schedule: Expired On Hold Applications. Nightly at 01:30 (org time): sets to ' + EXPIRED_STATUS[obj] + ' each application that has been On Hold '
                  'for 30 days or more without the applicant being verified in person, with the reason in Decision Reason, cancels its '
                  'fees still Due or Partially Paid (as Decide does) and deactivates the applicant\'s portal login. Staff reactivate the '
                  'login and the application by hand if needed; canceled fees are raised again by staff.',
                  process='AutoLaunchedFlow')
    f.formula('forB_IsExpired', 'Boolean',
              'NOT(ISBLANK({!$Record.OnHoldDate__c})) && {!$Record.OnHoldDate__c} <= TODAY() - 30',
              'True when the application has been On Hold for 30 days or more.')
    f.decide('IsItThirtyDaysOnHold', 'Has It Been On Hold for 30 Days?', [
        ('Expired', 'Yes', [('forB_IsExpired', 'EqualTo', True)], 'CloseApplication', 'and')], None)
    f.update('CloseApplication', f'Set Status to {EXPIRED_STATUS[obj]}', obj, '$Record.Id', [
        ('Status', EXPIRED_STATUS[obj]), ('DecisionReason__c', EXPIRED_REASON)], 'CancelUnpaidFees')
    # As Decide does when it refuses an application: fees no longer owed. An update that matches nothing doesn't fault.
    f.el['recordUpdates'].append(
        f'<recordUpdates><name>CancelUnpaidFees</name><description>The application is {EXPIRED_STATUS[obj].lower()}, so its fees '
        'still Due or Partially Paid are canceled: they are no longer owed.</description><label>Set Unpaid Fees to Canceled</label>'
        f'{LOC}{conn("GetApplicantPortalUser")}<filterLogic>1 AND (2 OR 3)</filterLogic>'
        '<filters><field>ParentRecordId</field><operator>EqualTo</operator><value><elementReference>$Record.Id</elementReference></value></filters>'
        '<filters><field>Status</field><operator>EqualTo</operator><value><stringValue>DUE</stringValue></value></filters>'
        '<filters><field>Status</field><operator>EqualTo</operator><value><stringValue>PARTIALLY_PAID</stringValue></value></filters>'
        '<inputAssignments><field>Status</field><value><stringValue>CANCELED</stringValue></value></inputAssignments>'
        '<object>RegulatoryTrxnFee</object></recordUpdates>')
    # A person's application: the person's portal login. A business application: the portal login that submitted it.
    user_filters = ([('AccountId', 'EqualTo', '=$Record.AccountId')] if obj == 'IndividualApplication' else
                    [('Id', 'EqualTo', '=$Record.CreatedById'), ('ContactId', 'IsNull', False)])
    f.lookup('GetApplicantPortalUser', 'Get Applicant Portal User', 'User', user_filters + [('IsActive', 'EqualTo', True)], ['Id'],
             'IsThereAnActivePortalUser', first=True)
    f.decide('IsThereAnActivePortalUser', 'Is There an Active Portal User?', [
        ('Found', 'Yes', [('GetApplicantPortalUser.Id', 'IsNull', False)], 'DeactivatePortalLogin', 'and')], None)
    f.action('DeactivatePortalLogin', 'Deactivate Portal Login', 'PortalLoginDeactivation', 'apex',
             [('userIds', '=GetApplicantPortalUser.Id')], None)
    start = (f'<start>{LOC}{conn("IsItThirtyDaysOnHold")}<filterLogic>and</filterLogic><filters><field>Status</field><operator>EqualTo</operator>'
             f'<value><stringValue>{ON_HOLD}</stringValue></value></filters><object>{obj}</object><schedule><frequency>Daily</frequency>'
             '<startDate>2026-12-01</startDate><startTime>01:30:00.000Z</startTime></schedule><triggerType>Scheduled</triggerType></start>')
    f.write_with(outdir, start, 'SystemModeWithoutSharing')


def main(outdir):
    for obj, (label, prefix) in OBJECTS.items():
        place_on_hold(outdir, obj, label, prefix)
        release_hold(outdir, obj, label, prefix)
        expiry_schedule(outdir, obj, label)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'force-app/main/default/flows')
