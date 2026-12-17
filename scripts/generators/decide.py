"""Generates the two Decide screen flows. Usage: python3 -I decide.py <flows dir>"""
import importlib
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flowlib


def build(obj, label_obj, refuse_status, refuse_word, outdir):
    importlib.reload(flowlib)
    F = flowlib
    els = F.els
    els['recordUpdates'] = []
    els['actionCalls'] = []
    e, val, conn, loc = F.e, F.val, F.conn, F.loc
    REF, STR, NUM, BOOL, cond = F.REF, F.STR, F.NUM, F.BOOL, F.cond

    def update(name, label, idref, objname, assigns, nxt, fault):
        x = f'<recordUpdates><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}{conn(fault, "faultConnector")}'
        x += f'<filterLogic>and</filterLogic><filters><field>Id</field><operator>EqualTo</operator><value><elementReference>{idref}</elementReference></value></filters>'
        for f, v in assigns:
            x += f'<inputAssignments><field>{f}</field>' + (f'<value>{val(v)}</value>' if v is not None else '') + '</inputAssignments>'
        els['recordUpdates'].append(x + f'<object>{objname}</object></recordUpdates>')

    def choice(name, text, value):
        els['choices'].append(f'<choices><name>{name}</name><choiceText>{e(text)}</choiceText><dataType>String</dataType><value><stringValue>{e(value)}</stringValue></value></choices>')

    def action(name, label, aname, atype, params, nxt, fault):
        x = f'<actionCalls><name>{name}</name><label>{e(label)}</label>{loc()}<actionName>{aname}</actionName><actionType>{atype}</actionType>{conn(nxt)}{conn(fault, "faultConnector")}<flowTransactionModel>CurrentTransaction</flowTransactionModel>'
        for n, v in params:
            x += f'<inputParameters><name>{n}</name><value>{val(v)}</value></inputParameters>'
        if name == 'CalculateExpiration':
            x += '<outputParameters><assignToReference>varDT_NewPeriodEnd</assignToReference><name>NewPeriodEnd</name></outputParameters>'
            els['actionCalls'].append(x + '</actionCalls>')
        else:
            els['actionCalls'].append(x + '<storeOutputAutomatically>true</storeOutputAutomatically></actionCalls>')

    def vis(*conds):
        return ''.join(conds)

    is_person = obj == 'IndividualApplication'
    F.var('recordId', 'String', 'The application being decided. Named recordId because the quick action passes the record under that name.', inp=True)
    F.var('varN_OpenItems', 'Number', 'How many required checklist items are not yet accepted.', default=NUM(0), scale=0)
    F.var('varN_UnpaidFees', 'Number', 'How many of the application\'s fees are not fully paid.', default=NUM(0), scale=0)
    F.var('varN_UnpaidLicenseFees', 'Number', 'For a renewal, how many fees on the license being renewed are not fully paid. The renewal fee is raised on the license, not the application.', default=NUM(0), scale=0)
    F.var('varN_StopCodes', 'Number', 'How many stop codes are active on the holder.', default=NUM(0), scale=0)
    F.var('varDT_NewPeriodEnd', 'DateTime', 'The expiration date from License Expiration Date. The rule returns midnight GMT, so it is kept as a date and time and moved to noon Louisiana time.')
    F.var('varT_OpenItemsText', 'String', 'The open checklist items, one line each, for the summary.')
    F.var('varT_StopCodesText', 'String', 'The active stop codes, one line each, for the summary.')

    choice('choice_Approve', 'Approve', 'Approve')
    choice('choice_Return', 'Return to the applicant', 'Return')
    choice('choice_Refuse', refuse_word, 'Refuse')
    choice('choice_LetterYes', 'Yes, create the return letter', 'Yes')
    choice('choice_LetterNo', 'No', 'No')
    els['dynamicChoiceSets'].append(f'<dynamicChoiceSets><name>choice_ReturnReason</name><dataType>Picklist</dataType><displayField xsi:nil="true"/><object xsi:nil="true"/><picklistField>ReturnReason__c</picklistField><picklistObject>{obj}</picklistObject></dynamicChoiceSets>')

    F.formula('forB_Ready', 'Boolean', '{!GetApplication.IsCertified__c} && {!varN_OpenItems} = 0 && {!varN_UnpaidFees} + {!varN_UnpaidLicenseFees} = 0', 'True when the application is certified, every required document is accepted and every fee is paid, so the application can be approved. The forms certify it, on the portal and in staff intake; an application made without a form is not certified.')
    F.formula('forB_IsRenewal', 'Boolean', 'NOT(ISBLANK({!GetApplication.LicensePermitNameId})) && TEXT({!GetApplication.ApplicationType}) = "Renewal"', 'True for a renewal of an existing license.')
    F.formula('forB_IsDuplicate', 'Boolean', 'NOT(ISBLANK({!GetApplication.LicensePermitNameId})) && TEXT({!GetApplication.ApplicationType}) = "Duplicate"', 'True for a duplicate of an existing license: approving it records the date, which allows one duplicate per renewal period.')
    if is_person:
        # A student registration always issues the student license (code L), whatever the student type: a returning or
        # transferring student who already holds it gets it reissued (Get Existing License With This Number).
        F.formula('forB_IsNewLicense', 'Boolean', 'ISBLANK({!GetApplication.LicensePermitNameId}) && (TEXT({!GetApplication.ApplicationType}) = "New" || ISBLANK(TEXT({!GetApplication.ApplicationType})) || {!GetApplication.LicenseType.RegulatoryAuthCode} = "L")',
                  'True when approving creates a new license: a new application, or any student registration, which issues the student license.')
    else:
        F.formula('forB_IsNewLicense', 'Boolean', 'ISBLANK({!GetApplication.LicensePermitNameId}) && (TEXT({!GetApplication.ApplicationType}) = "New" || ISBLANK(TEXT({!GetApplication.ApplicationType})))', 'True when approving creates a new license.')
    F.formula('forT_LicenseTypeId', 'String', 'IF({!forB_IsRenewal}, {!GetLicense.RegulatoryAuthorizationTypeId}, {!GetApplication.LicenseTypeId})', 'The license type whose expiration basis sets the new expiration date.')
    F.formula('forD_StartDate', 'Date', 'IF({!forB_IsRenewal} && DATEVALUE({!GetLicense.PeriodEnd}) > TODAY(), DATEVALUE({!GetLicense.PeriodEnd}), TODAY())', 'Where the new period starts: a renewal runs on from the current expiration date unless it has passed; a new license starts today.')
    F.formula('forT_DurationType', 'String', 'IF(TEXT({!GetLicenseType.ExpirationBasis__c}) = "From Issue Date", "Day", "Month")', 'The unit of the license type\'s term: days for licenses that run a set time from issue (the temporary permit), otherwise months.')
    if is_person:
        F.formula('forB_NeedsNumber', 'Boolean', '{!forB_IsNewLicense} && ISBLANK({!GetHolder.CertificationNumber__pc})',
                  'True when approving creates the person\'s first license, so they need a certification number.')
        F.formula('forT_NewCertificationNumber', 'String',
                  '{!GetCounter.Name} & LPAD(TEXT(MONTH({!GetHolder.DateOfBirth__pc})), 2, "0") & LPAD(TEXT(DAY({!GetHolder.DateOfBirth__pc})), 2, "0")',
                  'A new certification number: the next counter value followed by the holder\'s birth month and day (MMDD), as in the previous system.')
        F.formula('forT_CertificationNumber', 'String',
                  'IF(ISBLANK({!GetHolder.CertificationNumber__pc}), {!forT_NewCertificationNumber}, {!GetHolder.CertificationNumber__pc})',
                  'The holder\'s certification number, issued now if they have none. It is what prints on the license.')
        F.formula('forT_NewLicenseNumber', 'String',
                  '{!forT_CertificationNumber} & IF(ISBLANK({!GetLicenseType.RegulatoryAuthCode}), "", "-" & {!GetLicenseType.RegulatoryAuthCode})',
                  'The new license\'s License Number: the certification number, a dash and the license type\'s code (1536380804-C). '
                  'License Number must be unique, and a person holds several licenses with the same certification number.')
        F.formula('forB_BirthdayMissing', 'Boolean',
                  '(TEXT({!GetLicenseType.ExpirationBasis__c}) = "Holders Birthday" || {!forB_NeedsNumber}) && ISBLANK({!GetHolder.DateOfBirth__pc})',
                  'True when the holder has no date of birth but it is needed: the license expires on the birthday, or the holder needs a certification number, which ends in the birth month and day.')
    else:
        F.formula('forB_BirthdayMissing', 'Boolean', 'TEXT({!GetLicenseType.ExpirationBasis__c}) = "Holders Birthday" && ISBLANK({!GetHolder.DateOfBirth__pc})', 'True when the license expires on the holder\'s birthday but the holder has no date of birth.')
        F.formula('forB_IssuesNumber', 'Boolean',
                  'CONTAINS(";SH;TF;AF;", ";" & {!GetApplication.LicenseType.RegulatoryAuthCode} & ";")',
                  'True for the license types that give the establishment a certification number from the Establishment Number Counter: Salon, Threading Facility and Alternative Hair Design Facility. Schools are numbered by staff.')
        F.formula('forB_NumberIsAutomatic', 'Boolean',
                  '{!forB_IsNewLicense} && ({!forB_IssuesNumber} || NOT(ISBLANK({!GetApplication.Account.CertificationNumber__c})))',
                  'True when the new license\'s number is set automatically: the establishment already has a certification number (its manager license, for example), or this license type issues one. Otherwise staff type the number.')
        F.formula('forB_NeedsNumber', 'Boolean', '{!forB_IsNewLicense} && {!forB_IssuesNumber} && ISBLANK({!GetHolder.CertificationNumber__c})',
                  'True when approving creates the establishment\'s first numbered license, so it needs a certification number.')
        F.formula('forT_CertificationNumber', 'String',
                  'IF(ISBLANK({!GetHolder.CertificationNumber__c}), IF({!forB_NeedsNumber}, {!GetCounter.Name}, ""), {!GetHolder.CertificationNumber__c})',
                  'The establishment\'s certification number, issued now if it needs one; blank for a school.')
        F.formula('forT_NewLicenseNumber', 'String',
                  'IF(ISBLANK({!forT_CertificationNumber}), {!DA_LicenseNumber}, {!forT_CertificationNumber} & IF(ISBLANK({!GetLicenseType.RegulatoryAuthCode}), "", "-" & {!GetLicenseType.RegulatoryAuthCode}))',
                  'The new license\'s License Number: the establishment\'s certification number, a dash and the license type\'s code (779947961-SH), or the number staff typed when the establishment has none (a school).')
    if is_person:
        F.formula('forB_WaitsForStateExam', 'Boolean',
                  '{!varB_WaitsForStateExam}',
                  'True for a military reciprocity application whose permit needs the state exam and has no passing result yet: the permit is created in Draft and issued when the exam is passed.')
        F.var('varB_WaitsForStateExam', 'Boolean', 'True when the permit waits for its state exam: set by the decision Does the Permit Wait for Its State Exam?', default=BOOL(False))
    else:
        F.formula('forB_WaitsForStateExam', 'Boolean', 'false', 'Business licenses never wait for an exam.')
    F.var('varD_NotRequested', 'Date', 'Never set: the print request date of a license that is not issued yet.')
    F.formula('forT_NewLicenseStatus', 'String', 'IF({!forB_WaitsForStateExam}, "Draft", "Active")', 'Active, or Draft for a permit waiting for its state exam.')
    F.formula('forT_IssuedLicenseNumber', 'String', 'IF({!forB_WaitsForStateExam}, "", {!forT_NewLicenseNumber})',
              'The License Number to save: none until a permit waiting for its state exam is issued.')
    F.formula('forD_PrintRequested', 'Date', 'IF({!forB_WaitsForStateExam}, {!varD_NotRequested}, {!$Flow.CurrentDate})',
              'Today, so the license goes to print, unless it is a permit waiting for its state exam.')
    F.formula('forN_BirthMonth', 'Number', 'IF(ISBLANK({!GetHolder.DateOfBirth__pc}), 1, MONTH({!GetHolder.DateOfBirth__pc}))', 'The holder\'s birth month, for licenses that expire on the birthday.', scale=0)
    F.formula('forN_BirthDay', 'Number', 'IF(ISBLANK({!GetHolder.DateOfBirth__pc}), 1, DAY({!GetHolder.DateOfBirth__pc}))', 'The holder\'s birth day, for licenses that expire on the birthday.', scale=0)
    F.var('varDT_NoExpiration', 'DateTime', 'Never set: the expiration date of a license whose type has no term.')
    F.formula('forDT_PeriodEnd', 'DateTime', 'IF(ISBLANK({!GetLicenseType.TermLength__c}), {!varDT_NoExpiration}, {!varDT_NewPeriodEnd} + (17 / 24))',
              'The new expiration date at noon Louisiana time (the rule returns midnight GMT), so it shows as the same date in every US time zone. '
              'Blank when the license type has no term (the student license, until the Board sets how long a registration lasts).')
    F.formula('forDT_PeriodStart', 'DateTime', 'DATETIMEVALUE(TEXT({!forD_StartDate}) & " 17:00:00")', 'The period start at noon Louisiana time.')
    F.formula('forN_RenewalCount', 'Number', 'BLANKVALUE({!GetLicense.RenewalCount__c}, 0) + 1', 'The license\'s renewal count after this renewal.', scale=0)
    F.formula('forT_LicenseName', 'String', 'LEFT({!GetHolder.Name} & " " & {!GetLicenseType.Name}, 80)', 'The new license\'s name: the holder and the license type.')
    F.formula('forT_LicenseId', 'String', 'IF(NOT(ISBLANK({!CreateLicense})), {!CreateLicense}, IF(NOT(ISBLANK({!GetExistingLicense.Id})), {!GetExistingLicense.Id}, {!GetApplication.LicensePermitNameId}))',
              'The license the application is for: the one just created, the holder\'s existing license of the same number that was reissued, or the license the application names.')
    F.formula('forT_ApprovedMessage', 'String',
              'IF(ISBLANK({!forT_LicenseId}), "<p>No license is issued for this application.</p>", '
              'IF({!forB_WaitsForStateExam}, "<p>The permit is not issued yet. It is issued, numbered and sent to print when a passing state exam result is recorded; stop code 17 stays open until the exam has a result.</p>", '
              '"<p>The license is marked ready to print. It prints once the holder has no active stop codes.</p>"))',
              'The approval message: whether a license was issued or renewed and goes to print, or the application issues none (a shampoo assistant\'s start of training, for example).')
    F.formula('forT_ItemLine', 'String', '"<li>" & {!LoopThroughOpenItems.Name} & " (" & TEXT({!LoopThroughOpenItems.Status}) & ")</li>"', 'One open checklist item for the summary.')
    F.formula('forT_StopCodeLine', 'String', '"<li>" & {!LoopThroughStopCodes.Subject} & "</li>"', 'One active stop code for the summary.')
    F.formula('forT_Summary', 'String',
              'IF({!forB_Ready}, "<p><b>Ready to approve:</b> the application is certified, every required document is accepted and the fees are paid.</p>", "<p><b>Not ready to approve.</b></p>")'
              ' & IF({!GetApplication.IsCertified__c}, "", "<p>The application is not certified. It was not entered through an application form: enter it with New Application on the applicant\'s person account (for a business, the owner\'s or director\'s) so it is certified.</p>")'
              ' & IF({!varN_OpenItems} > 0, "<p>Required documents not yet accepted:</p><ul>" & {!varT_OpenItemsText} & "</ul>", "")'
              ' & IF({!varN_UnpaidFees} + {!varN_UnpaidLicenseFees} > 0, "<p>Fees not fully paid: " & TEXT({!varN_UnpaidFees} + {!varN_UnpaidLicenseFees}) & IF({!varN_UnpaidLicenseFees} > 0, " (the renewal fee is on the license: see Fees and Payments on the person)", "") & "</p>", "")'
              ' & IF({!varN_StopCodes} > 0, "<p>Active stop codes on the holder (the license will not print until they end):</p><ul>" & {!varT_StopCodesText} & "</ul>", "")',
              'The review summary shown above the decision.')

    F.lookup('GetApplication', 'Get Application', obj, [('Id', 'EqualTo', REF('recordId'))],
             ['Id', 'Name', 'Status', 'AccountId', 'LicenseTypeId', 'LicensePermitNameId', 'ApplicationType', 'IsCertified__c']
             + (['ApplicationPath__c'] if is_person else ['ApplicantId', 'PrimaryOwnerId']), 'IsItAlreadyDecided', first=True, sort=None)
    already = [cond('GetApplication.Status', 'EqualTo', STR('Approved')), cond('GetApplication.Status', 'EqualTo', STR(refuse_status))]
    if not is_person:
        already.append(cond('GetApplication.Status', 'EqualTo', STR('Approved with Conditions')))
    F.decision('IsItAlreadyDecided', 'Is the Application Already Decided?', [('Decided', 'Yes', already, 'AlreadyDecided', 'or')], 'GetOpenItems')
    F.lookup('GetOpenItems', 'Get Required Items Not Accepted', 'DocumentChecklistItem',
             [('ParentRecordId', 'EqualTo', REF('recordId')), ('IsRequired', 'EqualTo', BOOL(True)), ('Status', 'NotEqualTo', STR('Accepted'))],
             ['Id', 'Name', 'Status'], 'CountOpenItems', sort='Name')
    F.assignment('CountOpenItems', 'Count Open Items', [('varN_OpenItems', 'AssignCount', REF('GetOpenItems'))], 'LoopThroughOpenItems')
    F.loop('LoopThroughOpenItems', 'Loop Through Open Items', 'GetOpenItems', 'AddItemLine', 'GetUnpaidFees')
    F.assignment('AddItemLine', 'Add Item to Summary', [('varT_OpenItemsText', 'Add', REF('forT_ItemLine'))], 'LoopThroughOpenItems')
    F.lookup('GetUnpaidFees', 'Get Unpaid Fees', 'RegulatoryTrxnFee',
             [('ParentRecordId', 'EqualTo', REF('recordId')), ('Status', 'EqualTo', STR('DUE')), ('Status', 'EqualTo', STR('PARTIALLY_PAID'))],
             ['Id'], 'CountUnpaidFees', logic='1 AND (2 OR 3)', sort=None)
    F.assignment('CountUnpaidFees', 'Count Unpaid Fees', [('varN_UnpaidFees', 'AssignCount', REF('GetUnpaidFees'))], 'IsItALicenseRenewal' if is_person else 'GetStopCodes')
    if is_person:
        F.decision('IsItALicenseRenewal', 'Is It a License Renewal?', [
            ('LicenseRenewal', 'License Renewal', [cond('forB_IsRenewal', 'EqualTo', BOOL(True))], 'GetUnpaidLicenseFees', 'and'),
        ], 'GetStopCodes', default_label='Not a Renewal')
        F.lookup('GetUnpaidLicenseFees', 'Get Unpaid License Fees', 'RegulatoryTrxnFee',
                 [('ParentRecordId', 'EqualTo', REF('GetApplication.LicensePermitNameId')), ('Status', 'EqualTo', STR('DUE')), ('Status', 'EqualTo', STR('PARTIALLY_PAID'))],
                 ['Id'], 'CountUnpaidLicenseFees', logic='1 AND (2 OR 3)', sort=None)
        F.assignment('CountUnpaidLicenseFees', 'Count Unpaid License Fees', [('varN_UnpaidLicenseFees', 'AssignCount', REF('GetUnpaidLicenseFees'))], 'GetStopCodes')
    F.lookup('GetStopCodes', 'Get Active Stop Codes', 'RecordAlert',
             [('WhatId', 'EqualTo', REF('GetApplication.AccountId')), ('IsActive', 'EqualTo', BOOL(True))],
             ['Id', 'Subject'], 'CountStopCodes', sort='CreatedDate')
    F.assignment('CountStopCodes', 'Count Stop Codes', [('varN_StopCodes', 'AssignCount', REF('GetStopCodes'))], 'LoopThroughStopCodes')
    F.loop('LoopThroughStopCodes', 'Loop Through Stop Codes', 'GetStopCodes', 'AddStopCodeLine', 'Decide')
    F.assignment('AddStopCodeLine', 'Add Stop Code to Summary', [('varT_StopCodesText', 'Add', REF('forT_StopCodeLine'))], 'LoopThroughStopCodes')

    outcome_is = lambda v: cond('DA_Outcome', 'EqualTo', STR(v))
    radio = ('<fields><name>DA_Outcome</name><choiceReferences>choice_Approve</choiceReferences><choiceReferences>choice_Return</choiceReferences>'
             '<choiceReferences>choice_Refuse</choiceReferences><dataType>String</dataType><fieldText>Decision</fieldText><fieldType>RadioButtons</fieldType>'
             '<isRequired>true</isRequired></fields>')
    reason_pick = ('<fields><name>DA_ReturnReason</name><choiceReferences>choice_ReturnReason</choiceReferences><dataType>String</dataType>'
                   '<fieldText>Return reason</fieldText><fieldType>DropdownBox</fieldType><isRequired>true</isRequired>'
                   f'<visibilityRule><conditionLogic>and</conditionLogic>{outcome_is("Return")}</visibilityRule></fields>')
    reason_text = ('<fields><name>DA_Reason</name><dataType>String</dataType><fieldText>What the applicant needs to know</fieldText><fieldType>LargeTextArea</fieldType>'
                   '<helpText>Saved as the Decision Reason. For a return, it is printed in the return letter.</helpText><isRequired>true</isRequired>'
                   f'<visibilityRule><conditionLogic>or</conditionLogic>{outcome_is("Return")}{outcome_is("Refuse")}</visibilityRule></fields>')
    number = ('<fields><name>DA_LicenseNumber</name><dataType>String</dataType><fieldText>License number</fieldText><fieldType>InputField</fieldType>'
              '<helpText>The number to print on the new license.</helpText><isRequired>true</isRequired>'
              f'<visibilityRule><conditionLogic>and</conditionLogic>{outcome_is("Approve")}{cond("forB_IsNewLicense", "EqualTo", BOOL(True))}{cond("forB_Ready", "EqualTo", BOOL(True))}{cond("forB_NumberIsAutomatic", "EqualTo", BOOL(False))}</visibilityRule></fields>')
    F.screen('Decide', 'Decide', [
        F.display('DA_Application', '<p><b>{!GetApplication.Name}</b>: {!GetApplication.ApplicationType}, status {!GetApplication.Status}.</p>'),
        F.display('DA_Summary', '{!forT_Summary}'),
        radio, *([] if is_person else [number]), reason_pick, reason_text,
    ], 'WhatWasDecided', next_label='Save Decision')

    F.decision('WhatWasDecided', 'What Was Decided?', [
        ('ApproveNotReady', 'Approve, Not Ready', [outcome_is('Approve'), cond('forB_Ready', 'EqualTo', BOOL(False))], 'NotReady', 'and'),
        ('Approve', 'Approve', [outcome_is('Approve')], 'WhatKindOfApproval', 'and'),
        ('Return', 'Return', [outcome_is('Return')], 'SaveReturn', 'and'),
    ], 'SaveRefusal', default_label=refuse_word)

    F.decision('WhatKindOfApproval', 'What Kind of Approval?', [
        ('Renewal', 'Renewal', [cond('forB_IsRenewal', 'EqualTo', BOOL(True))], 'GetLicense', 'and'),
        ('NewLicense', 'New License', [cond('forB_IsNewLicense', 'EqualTo', BOOL(True))], 'GetLicenseType', 'and'),
        ('Duplicate', 'Duplicate', [cond('forB_IsDuplicate', 'EqualTo', BOOL(True))], 'RecordDuplicate', 'and'),
    ], 'IsThereALicense', default_label='Other')
    update('RecordDuplicate', 'Set Last Duplicate Date', 'GetApplication.LicensePermitNameId', 'BusinessLicense', [
        ('LastDuplicateDate__c', REF('$Flow.CurrentDate')),
        ('PrintRequestedDate__c', REF('$Flow.CurrentDate')),
        ('PrintedDate__c', None)], 'ApproveApplication', 'CouldNotSaveDecision')
    F.lookup('GetLicense', 'Get License', 'BusinessLicense', [('Id', 'EqualTo', REF('GetApplication.LicensePermitNameId'))],
             ['Id', 'Identifier', 'PeriodEnd', 'RenewalCount__c', 'RegulatoryAuthorizationTypeId'], 'GetLicenseType', first=True, sort=None)
    F.lookup('GetLicenseType', 'Get License Type', 'RegulatoryAuthorizationType', [('Id', 'EqualTo', REF('forT_LicenseTypeId'))],
             ['Id', 'Name', 'ExpirationBasis__c', 'TermLength__c', 'RegulatoryAuthCode', 'RequiresStateExam__c'], 'GetHolder', first=True, sort=None)
    F.lookup('GetHolder', 'Get Holder', 'Account', [('Id', 'EqualTo', REF('GetApplication.AccountId'))],
             ['Id', 'Name', 'DateOfBirth__pc'] + (['PersonContactId', 'CertificationNumber__pc'] if is_person else ['CertificationNumber__c', 'OwnerId']),
             'IsTheBirthdayNeeded', first=True, sort=None)
    F.decision('IsTheBirthdayNeeded', 'Is a Missing Birthday Needed?', [
        ('BirthdayMissing', 'Yes', [cond('forB_BirthdayMissing', 'EqualTo', BOOL(True))], 'NoBirthday', 'and')], 'CalculateExpiration')
    F.screen('NoBirthday', 'No Date of Birth', [
        F.display('NB_Message', '<p><b>Nothing was saved.</b> {!GetHolder.Name} has no date of birth on file'
                  + (', and it is needed for the license\'s expiration date or for the certification number, which ends in the birth month and day.' if is_person
                     else ', and {!GetLicenseType.Name} licenses expire on the holder\'s birthday.')
                  + ' Add it to their account, then run Decide again.</p>'),
    ], None, next_label='Done')
    action('CalculateExpiration', 'Calculate Expiration Date', 'LicenseExpirationDate', 'runExpressionSet', [
        ('ExpirationBasis', REF('GetLicenseType.ExpirationBasis__c')),
        ('TermLength', REF('GetLicenseType.TermLength__c')),
        ('DurationType', REF('forT_DurationType')),
        ('StartDate', REF('forD_StartDate')),
        ('BirthMonth', REF('forN_BirthMonth')),
        ('BirthDay', REF('forN_BirthDay')),
    ], 'IsItARenewal', 'CouldNotSaveDecision')
    F.decision('IsItARenewal', 'Is It a Renewal?', [('IsRenewal', 'Yes', [cond('forB_IsRenewal', 'EqualTo', BOOL(True))], 'RenewLicense', 'and')],
               'GetStateExam' if is_person else 'DoesTheHolderNeedANumber')
    if is_person:
        # The Military Permit is issued only after the state exam is passed (Record-Trigger: Person Examination After Save
        # issues it then): a military reciprocity approval with no passing state exam on file leaves the permit in Draft,
        # with no number and nothing sent to print.
        F.lookup('GetStateExam', 'Get State Exam', 'Examination', [('LicenseType__c', 'EqualTo', REF('GetApplication.LicenseTypeId')),
                 ('ExamType__c', 'EqualTo', STR('State'))], ['Id'], 'GetPassedStateExam', first=True, sort=None)
        F.lookup('GetPassedStateExam', 'Get Passed State Exam', 'PersonExamination', [('ContactId', 'EqualTo', REF('GetHolder.PersonContactId')),
                 ('ExaminationId', 'EqualTo', REF('GetStateExam.Id')), ('Result', 'EqualTo', STR('Pass'))], ['Id'], 'DoesThePermitWaitForItsStateExam',
                 first=True, sort=None)
        # Decided here, not in a formula: a formula that reads a blank field, or a field of a lookup that found nothing,
        # evaluates blank rather than false, and every IF on it (status, number, print date, the approval message) then
        # goes blank for every application. A decision treats those as not matching.
        F.decision('DoesThePermitWaitForItsStateExam', 'Does the Permit Wait for Its State Exam?', [
            ('Waits', 'Yes', [cond('GetApplication.ApplicationPath__c', 'EqualTo', STR('Military')),
                              cond('GetLicenseType.RequiresStateExam__c', 'EqualTo', BOOL(True)),
                              cond('GetPassedStateExam', 'IsNull', BOOL(True))], 'SetWaitsForStateExam', 'and')],
            'DoesTheHolderNeedANumber')
        F.assignment('SetWaitsForStateExam', 'Set Waits For State Exam to True', [('varB_WaitsForStateExam', 'Assign', BOOL(True))],
                     'DoesTheHolderNeedANumber')
    F.decision('DoesTheHolderNeedANumber', 'Does the Holder Need a Certification Number?', [
        ('NeedsNumber', 'Yes', [cond('forB_NeedsNumber', 'EqualTo', BOOL(True))], 'CreateCounter', 'and')], 'GetExistingLicense', default_label='Has a Number or Not Numbered')
    if is_person:
        F.create_one('CreateCounter', 'Create Certification Number Counter', 'CertificationNumberCounter__c', [
            ('Contact__c', REF('GetHolder.PersonContactId'))], 'GetCounter', 'CouldNotSaveDecision')
        F.lookup('GetCounter', 'Get Certification Number Counter', 'CertificationNumberCounter__c', [('Id', 'EqualTo', REF('CreateCounter'))],
                 ['Id', 'Name'], 'SetCertificationNumber', first=True, sort=None)
        update('SetCertificationNumber', 'Set Certification Number', 'GetHolder.Id', 'Account', [
            ('CertificationNumber__pc', REF('forT_NewCertificationNumber'))], 'GetExistingLicense', 'CouldNotSaveDecision')
    else:
        F.create_one('CreateCounter', 'Create Establishment Number Counter', 'EstablishmentNumberCounter__c', [
            ('Account__c', REF('GetHolder.Id'))], 'GetCounter', 'CouldNotSaveDecision')
        F.lookup('GetCounter', 'Get Establishment Number Counter', 'EstablishmentNumberCounter__c', [('Id', 'EqualTo', REF('CreateCounter'))],
                 ['Id', 'Name'], 'SetCertificationNumber', first=True, sort=None)
        update('SetCertificationNumber', 'Set Certification Number', 'GetHolder.Id', 'Account', [
            ('CertificationNumber__c', REF('GetCounter.Name'))], 'GetExistingLicense', 'CouldNotSaveDecision')
    update('RenewLicense', 'Renew License', 'GetLicense.Id', 'BusinessLicense', [
        ('PeriodEnd', REF('forDT_PeriodEnd')),
        ('PrintRequestedDate__c', REF('$Flow.CurrentDate')),
        ('PrintedDate__c', None),
        ('RenewalCount__c', REF('forN_RenewalCount')),
        ('Status', STR('Active')),
    ], 'ApproveApplication', 'CouldNotSaveDecision')
    # License Number is unique: a holder who already has a license with this number (a lapsed one, or a permit issued
    # earlier) gets that license reissued for a new period instead of a second one, which the platform would refuse.
    after_license = 'ApproveApplication' if is_person else 'IsItANewSchoolLicense'
    F.lookup('GetExistingLicense', 'Get Existing License With This Number', 'BusinessLicense',
             [('Identifier', 'EqualTo', REF('forT_NewLicenseNumber')), ('AccountId', 'EqualTo', REF('GetApplication.AccountId'))],
             ['Id'], 'DoesTheHolderAlreadyHoldThisLicense', first=True, sort=None)
    F.decision('DoesTheHolderAlreadyHoldThisLicense', 'Does the Holder Already Hold This License?', [
        ('AlreadyHeld', 'Yes', [cond('GetExistingLicense.Id', 'IsNull', BOOL(False))], 'ReissueLicense', 'and')], 'CreateLicense', default_label='No')
    update('ReissueLicense', 'Reissue Existing License', 'GetExistingLicense.Id', 'BusinessLicense', [
        ('PeriodEnd', REF('forDT_PeriodEnd')),
        ('PeriodStart', REF('forDT_PeriodStart')),
        ('PrintRequestedDate__c', REF('forD_PrintRequested')),
        ('PrintedDate__c', None),
        ('Status', REF('forT_NewLicenseStatus')),
    ], after_license, 'CouldNotSaveDecision')
    F.create_one('CreateLicense', 'Create License', 'BusinessLicense', [
        ('AccountId', REF('GetApplication.AccountId')),
        ('Identifier', REF('forT_IssuedLicenseNumber')),
        ('Name', REF('forT_LicenseName')),
        ('PeriodEnd', REF('forDT_PeriodEnd')),
        ('PeriodStart', REF('forDT_PeriodStart')),
        ('PrintRequestedDate__c', REF('forD_PrintRequested')),
        ('RegulatoryAuthorizationTypeId', REF('GetApplication.LicenseTypeId')),
        ('Status', REF('forT_NewLicenseStatus')),
    ], 'ApproveApplication' if is_person else 'IsItANewSchoolLicense', 'CouldNotSaveDecision')
    if not is_person:
        # A newly licensed school appears on the portal's Find a School; staff untick the box when a school closes.
        F.decision('IsItANewSchoolLicense', 'Is It a New School License?', [
            ('NewSchool', 'Yes', [cond('GetLicenseType.RegulatoryAuthCode', 'EqualTo', STR('SC'))], 'SetListedInFindASchool', 'and')],
            'ApproveApplication')
        update('SetListedInFindASchool', 'Set Listed in Find a School to True', 'GetHolder.Id', 'Account', [
            ('IsListedInFindASchool__c', BOOL(True))], 'ApproveApplication', 'CouldNotSaveDecision')
    F.decision('IsThereALicense', 'Is There a License to Print?', [
        ('HasLicense', 'Yes', [cond('GetApplication.LicensePermitNameId', 'IsNull', BOOL(False))], 'RequestPrint', 'and')], 'ApproveApplication')
    update('RequestPrint', 'Set Print Requested Date', 'GetApplication.LicensePermitNameId', 'BusinessLicense', [
        ('PrintRequestedDate__c', REF('$Flow.CurrentDate')),
        ('PrintedDate__c', None)], 'ApproveApplication', 'CouldNotSaveDecision')
    update('ApproveApplication', 'Set Application to Approved', 'recordId', obj, [
        ('ApprovedDate', REF('$Flow.CurrentDateTime')), ('LicensePermitNameId', REF('forT_LicenseId')), ('Status', STR('Approved'))],
        'Approved' if is_person else 'GetBusinessOwner', 'CouldNotSaveDecision')
    if not is_person:
        # A business created on the portal belongs to its applicant's login, which is how they see it before approval.
        # On approval it passes to the staff member approving it; the applicant keeps access through their relationship
        # (Owner, Manager or School Administrator), shared by Subflow: Portal Business Access Sync.
        # Read the owner as a User: a reference through GetHolder.Owner isn't loaded by Get Records and faults.
        F.lookup('GetBusinessOwner', 'Get Business Owner', 'User', [('Id', 'EqualTo', REF('GetHolder.OwnerId'))],
                 ['Id', 'IsPortalEnabled'], 'IsTheBusinessOwnedByAPortalUser', first=True, sort=None)
        F.decision('IsTheBusinessOwnedByAPortalUser', 'Is the Business Owned by a Portal User?', [
            ('PortalOwned', 'Yes', [cond('GetBusinessOwner.IsPortalEnabled', 'EqualTo', BOOL(True))], 'TransferBusinessToStaff', 'and')],
            'Approved')
        update('TransferBusinessToStaff', 'Set Business Owner to the Approving Staff Member', 'GetHolder.Id', 'Account', [
            ('OwnerId', REF('$User.Id')), ('PortalAccessSyncPending__c', BOOL(True))], 'Approved', 'CouldNotSaveDecision')
    F.screen('Approved', 'Approved', [
        F.display('AP_Message', '<p><b>{!GetApplication.Name} is approved.</b></p>{!forT_ApprovedMessage}'),
    ], None, next_label='Done')

    update('SaveReturn', 'Set Application to Returned', 'recordId', obj, [
        ('DecisionReason__c', REF('DA_Reason')), ('ReturnReason__c', REF('DA_ReturnReason')), ('WasReturned', BOOL(True))], 'OfferReturnLetter', 'CouldNotSaveDecision')
    F.screen('OfferReturnLetter', 'Offer Return Letter', [
        F.display('ORL_Message', '<p><b>{!GetApplication.Name} is returned.</b> The reason is saved on the application.</p>'),
        '<fields><name>ORL_CreateLetter</name><choiceReferences>choice_LetterYes</choiceReferences><choiceReferences>choice_LetterNo</choiceReferences>'
        '<dataType>String</dataType><fieldText>Create the return letter now?</fieldText><fieldType>RadioButtons</fieldType><isRequired>true</isRequired></fields>',
    ], 'CreateTheLetter')
    F.decision('CreateTheLetter', 'Create the Letter?', [('CreateLetter', 'Yes', [cond('ORL_CreateLetter', 'EqualTo', STR('Yes'))], 'SaveReturnLetter', 'and')], None)
    action('SaveReturnLetter', 'Save Return Letter', 'LetterPdfSaveAction', 'apex', [
        ('recordId', REF('recordId')), ('templateName', STR('ReturnLetter')), ('details', REF('DA_Reason'))], 'ReturnLetterSaved', 'CouldNotSaveDecision')
    F.screen('ReturnLetterSaved', 'Return Letter Saved', [
        F.display('RLS_Message', '<p>{!SaveReturnLetter.title} is in this application\'s Files. '
                  '<a href="/lightning/r/ContentDocument/{!SaveReturnLetter.contentDocumentId}/view" target="_blank">Open the letter</a> to print it.</p>'),
    ], None, next_label='Done')

    update('SaveRefusal', f'Set Application to {refuse_status}', 'recordId', obj, [
        ('DecisionReason__c', REF('DA_Reason')), ('Status', STR(refuse_status))], 'AreThereFeesToCancel', 'CouldNotSaveDecision')
    F.decision('AreThereFeesToCancel', 'Are There Fees to Cancel?', [
        ('FeesToCancel', 'Yes', [cond('varN_UnpaidFees', 'GreaterThan', NUM(0))], 'CancelUnpaidFees', 'and')], 'GetRefusalTemplate')
    els['recordUpdates'].append(
        f'<recordUpdates><name>CancelUnpaidFees</name><description>The application is {refuse_status.lower()}, so its fees still Due or Partially Paid are canceled: they are no longer owed.</description>'
        f'<label>Set Unpaid Fees to Canceled</label>{loc()}{conn("GetRefusalTemplate")}{conn("CouldNotSaveDecision", "faultConnector")}<filterLogic>1 AND (2 OR 3)</filterLogic>'
        '<filters><field>ParentRecordId</field><operator>EqualTo</operator><value><elementReference>recordId</elementReference></value></filters>'
        '<filters><field>Status</field><operator>EqualTo</operator><value><stringValue>DUE</stringValue></value></filters>'
        '<filters><field>Status</field><operator>EqualTo</operator><value><stringValue>PARTIALLY_PAID</stringValue></value></filters>'
        '<inputAssignments><field>Status</field><value><stringValue>CANCELED</stringValue></value></inputAssignments><object>RegulatoryTrxnFee</object></recordUpdates>')
    # The refusal email: the applicant gets the reason from the no-reply address, through an email template the
    # admin can edit (Application Refusal Individual / Business). A business application goes to its applicant
    # contact, else its primary owner. With no recipient or email, staff are told to let the applicant know.
    kind = 'Individual' if is_person else 'Business'
    F.lookup('GetRefusalTemplate', 'Get Refusal Email Template', 'EmailTemplate',
             [('DeveloperName', 'EqualTo', STR(f'ApplicationRefusal{kind}'))], ['Id'], 'GetRefusalRecipient', first=True, sort=None)
    if is_person:
        F.lookup('GetRefusalRecipient', 'Get Refusal Recipient', 'Contact',
                 [('AccountId', 'EqualTo', REF('GetApplication.AccountId')), ('IsPersonAccount', 'EqualTo', BOOL(True))],
                 ['Id', 'Email'], 'CanTheRefusalBeEmailed', first=True, sort=None)
    else:
        F.formula('forT_RefusalRecipientId', 'String', 'BLANKVALUE({!GetApplication.ApplicantId}, {!GetApplication.PrimaryOwnerId})',
                  'Who the refusal email goes to: the applicant contact, else the primary owner.')
        F.lookup('GetRefusalRecipient', 'Get Refusal Recipient', 'Contact',
                 [('Id', 'EqualTo', REF('forT_RefusalRecipientId'))], ['Id', 'Email'], 'CanTheRefusalBeEmailed', first=True, sort=None)
    F.decision('CanTheRefusalBeEmailed', 'Can the Refusal Be Emailed?', [
        ('CanEmail', 'Yes', [cond('GetRefusalTemplate', 'IsNull', BOOL(False)), cond('GetRefusalRecipient', 'IsNull', BOOL(False)),
                             cond('GetRefusalRecipient.Email', 'IsBlank', BOOL(False))], 'SendRefusalEmail', 'and')], 'RefusedNotEmailed')
    action('SendRefusalEmail', 'Send Refusal Email', 'emailSimple', 'emailSimple', [
        ('emailTemplateId', REF('GetRefusalTemplate.Id')), ('recipientId', REF('GetRefusalRecipient.Id')),
        ('relatedRecordId', REF('recordId')), ('senderType', STR('OrgWideEmailAddress')),
        ('senderAddress', REF('$Label.NoReplyEmailAddress')), ('logEmailOnSend', BOOL(True))], 'Refused', 'RefusedNotEmailed')
    F.screen('Refused', refuse_status, [
        F.display('RF_Message', f'<p><b>{{!GetApplication.Name}} is {refuse_status.lower()}.</b> The reason is saved on the application, its unpaid fees are canceled, and the applicant has been emailed the reason.</p>'),
    ], None, next_label='Done')
    F.screen('RefusedNotEmailed', f'{refuse_status}, Not Emailed', [
        F.display('RFNE_Message', f'<p><b>{{!GetApplication.Name}} is {refuse_status.lower()}.</b> The reason is saved on the application and its unpaid fees are canceled.</p>'
                  '<p>The applicant could not be emailed (no email address on file, or the email failed). Let them know another way, for example with a letter.</p>'),
    ], None, next_label='Done')
    F.screen('NotReady', 'Not Ready to Approve', [
        F.display('NR_Message', '<p><b>This application can\'t be approved yet.</b> Approve is available only when the application is certified, every required document is accepted and the fees are paid.</p>{!forT_Summary}'),
    ], 'Decide', next_label='Back to Decision')
    F.screen('AlreadyDecided', 'Already Decided', [
        F.display('AD_Message', '<p>{!GetApplication.Name} is already {!GetApplication.Status}, so there is nothing to decide.</p>'),
    ], None, next_label='Done')
    F.screen('CouldNotSaveDecision', 'Could Not Save Decision', [
        F.display('CNSD_Message', '<p>The decision could not be saved.</p><p>{!$Flow.FaultMessage}</p>'),
    ], None)

    refusal_text = ('refused (Denied)' if is_person else 'refused (Canceled, until a Denied status is added)')
    desc = (f'Records staff\'s decision on a {label_obj.lower()}, from the Decide action. It first shows what stands in the way: required '
            f'documents not yet accepted, fees not fully paid, and active stop codes on the holder. Approve is allowed only when the application is certified (entered through a form, on the portal or by staff), the documents are accepted and the fees paid. '
            + ('Approving a new application creates the license with License Number set to the holder\'s certification number, a dash and the license type\'s code '
               '(a person\'s first license gets a new certification number: the next Certification Number Counter value followed by their birth month and day, saved on the person), its expiration date'
               if is_person else 'Approving a new application creates the license with License Number set to the establishment\'s certification number, a dash and the license type\'s code '
               '(a salon\'s or facility\'s first license gets a new number from the Establishment Number Counter, saved on the establishment; a school\'s license takes the number staff enter), its expiration date') +
            f' from License Expiration Date (a holder who already has a license with that number, a lapsed one for example, has it reissued for the new period instead); approving a renewal moves the '
            f'existing license\'s expiration on and adds one to its renewal count; approving a duplicate records the date on the license as its Last Duplicate Date. Either way the license is marked ready to print (its Printed Date is cleared, so a license printed earlier goes back in the print queue) and the application is Approved with today as its Approved Date. '
            + ('' if is_person else 'A business created on the portal still belongs to its applicant\'s login until approval; approving passes it to the staff member approving, and the applicant keeps access through their relationship to it (Subflow: Portal Business Access Sync). ')
            + f'A return records the reason and can create the return letter; an application can also be {refusal_text}, with the reason saved, its unpaid fees set to Canceled, '
            + ('and the applicant emailed the reason from the no-reply address with the Application Refusal Individual template.' if is_person else
               'and the applicant (else the primary owner) emailed the reason from the no-reply address with the Application Refusal Business template.'))
    label = f'Screen Flow: {label_obj} Decide'
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<apiVersion>66.0</apiVersion>')
    body = ''.join(els['actionCalls']) + ''.join(els['assignments']) + ''.join(els['choices']) + ''.join(els['decisions'])
    body += f'<description>{e(desc)}</description>' + ''.join(els['dynamicChoiceSets'])
    body += '<environments>Default</environments>' + ''.join(els['formulas'])
    body += f'<interviewLabel>{e(label)} {{!$Flow.CurrentDateTime}}</interviewLabel><label>{e(label)}</label>' + ''.join(els['loops'])
    for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
        body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
    body += '<processType>Flow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordLookups']) + ''.join(els['recordUpdates'])
    body += '<runInMode>DefaultMode</runInMode>' + ''.join(els['screens'])
    body += f'<start>{loc()}{conn("GetApplication")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
    api = 'ScreenFlow' + label_obj.replace(' ', '') + 'Decide'
    open(f'{outdir}/{api}.flow-meta.xml', 'w').write(head + body)
    print('written', api)


build('IndividualApplication', 'Individual Application', 'Denied', 'Deny', sys.argv[1])
build('BusinessLicenseApplication', 'Business License Application', 'Denied', 'Deny', sys.argv[1])
