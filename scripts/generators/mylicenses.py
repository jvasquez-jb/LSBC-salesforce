"""Generates ScreenFlowBusinessLicenseMyLicenses.flow-meta.xml (portal label: My Licenses).
Usage: python3 -I mylicenses.py <flows dir>, then picklistchoices.py (translated licence types), choicevalues.py,
translations.py extract.

The My Licenses tab of My Applications and Licenses: the signed-in person's own licences and permits, each as a card with
its type (in the page's language), number, status (worded by Subflow: Business License Public Status, as on Look Up a
License) and verification QR code. The code opens the public Verify License page for the licence, the same address the
printed licence's code holds; inspectors are told in training to ask licensees to show it (Jonathan, 15 Dec 2026).

The licence list runs in system context, filtered by the user's own person account; Draft licences (out-of-state licences
recorded on applications, never issued) are left out. The cards are drawn by the licenseQrCode component, which asks
LicenseQrController for each number's QR grid.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc

var('varT_Cards', 'String', 'The license cards so far, as JSON objects separated by commas.')

lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'AccountId'],
       'IsThereAPersonAccount', first=True, sort=None)
decision('IsThereAPersonAccount', 'Is There a Person Account?',
         [('PersonAccount', 'Yes', [cond('GetRunningUser.AccountId', 'IsNull', BOOL(False))], 'GetActiveHold', 'and')], 'ShowNoLicenses')
# A stop code that withholds printing: the same check Licenses Ready to Print and Mark Printed make.
lookup('GetActiveHold', 'Get Active Hold', 'RecordAlert',
       [('WhatId', 'EqualTo', REF('GetRunningUser.AccountId')), ('IsActive', 'EqualTo', BOOL(True)),
        ('ValidUntilDate', 'GreaterThan', REF('$Flow.CurrentDateTime')), ('RecordAlertCategoryId', 'IsNull', BOOL(False))],
       ['Id'], 'GetLicenses', first=True, sort=None)
lookup('GetLicenses', 'Get My Licenses', 'BusinessLicense',
       [('AccountId', 'EqualTo', REF('GetRunningUser.AccountId')), ('Status', 'NotEqualTo', STR('Draft'))],
       [], 'AreThereLicenses', sort='PeriodEnd')
decision('AreThereLicenses', 'Are There Licenses?',
         [('Licenses', 'Yes', [cond('GetLicenses', 'IsEmpty', BOOL(False))], 'LoopThroughLicenses', 'and')], 'ShowNoLicenses')
loop('LoopThroughLicenses', 'Loop Through Licenses', 'GetLicenses', 'GetPublicStatus', 'ShowLicenses')

ESC = lambda x: f'SUBSTITUTE(SUBSTITUTE(BLANKVALUE({x}, ""), "\\\\", "\\\\\\\\"), "\\"", "\\\\\\"")'
formula('forT_Card', 'String',
        '"{\\"title\\":\\"" & ' + ESC('{!LoopThroughLicenses.RegulatoryAuthorizationType.Name}') +
        ' & "\\",\\"statusKey\\":\\"" & {!GetPublicStatus.varT_StatusKey} & "\\",\\"status\\":\\"" & ' +
        ESC('{!GetPublicStatus.varT_StatusLabel}') + ' & "\\",\\"fields\\":[{\\"k\\":\\"number\\",\\"v\\":\\"" & ' +
        ESC('{!LoopThroughLicenses.Identifier}') +
        ' & "\\"},{\\"k\\":\\"expires\\",\\"v\\":\\"" & IF({!GetPublicStatus.varT_StatusKey} = "Active", {!GetPublicStatus.varT_ExpirationDate}, "") & "\\"}],\\"printUrl\\":\\"" & IF({!forT_PrintNote} = "", "/LPI/apex/LicensePdfPortal?id=" & {!LoopThroughLicenses.Id}, "") & "\\",\\"printNote\\":\\"" & {!forT_PrintNote} & "\\"}"',
        'One license card as JSON for the License QR Code component: type, status, number (put in the QR code), on a '
        'current license the expiry, and either the Print my license address or why it can\'t print. Values are escaped for JSON.')
formula('forT_PrintNote', 'String',
        'IF(TEXT({!LoopThroughLicenses.Status}) = "Active" && {!LoopThroughLicenses.PeriodEnd} >= {!$Flow.CurrentDateTime}, '
        'IF(ISBLANK({!GetActiveHold.Id}), "", "hold"), '
        'IF(TEXT({!LoopThroughLicenses.Status}) = "Active" || TEXT({!LoopThroughLicenses.Status}) = "Expired", "notcurrent", "none"))',
        'Blank when the license may be printed at home (Active, not past its end date, no hold on the holder); otherwise hold, '
        'notcurrent (expired) or none (revoked, retired and the like: no button and no note).')
formula('forT_CardsWithThisOne', 'String', 'IF(ISBLANK({!varT_Cards}), "", {!varT_Cards} & ",") & {!forT_Card}',
        'The cards so far with this one added, comma separated.')
formula('forT_CardsJson', 'String', '"[" & {!varT_Cards} & "]"', 'All the license cards as a JSON list.')
assignment('AddCard', 'Add License Card', [('varT_Cards', 'Assign', REF('forT_CardsWithThisOne'))], 'LoopThroughLicenses')

subflow = ('<subflows><name>GetPublicStatus</name><label>Get Public Status</label>' + loc() + conn('AddCard') +
           '<flowName>SubflowBusinessLicensePublicStatus</flowName>'
           '<inputAssignments><name>varDT_PeriodEnd</name><value><elementReference>LoopThroughLicenses.PeriodEnd</elementReference></value></inputAssignments>'
           '<inputAssignments><name>varT_Status</name><value><elementReference>forT_Status</elementReference></value></inputAssignments>'
           '<storeOutputAutomatically>true</storeOutputAutomatically></subflows>')
formula('forT_Status', 'String', 'TEXT({!LoopThroughLicenses.Status})', 'The license\'s Status as text, for the status subflow.')

INTRO = ('<p>Your licenses and permits from the Board. When a Board inspector visits, open this page on your phone and show '
         'them the QR code for your license. The code opens your license on the Board\'s Verify License page.</p>'
         '<p>You can print a current license on plain paper with Print my license.</p>'
         '<p>Your printed license carries the photo the Board has accepted for you. To add or change it, use '
         '<a target="_self" href="/LPI/s/update-my-photo">Update My Photo</a>. Board staff check a new photo before it prints.</p>')
screen('ShowLicenses', 'My Licenses', [
    display('ML_Intro', INTRO),
    '<fields><name>ML_Cards</name><extensionName>c:licenseQrCode</extensionName><fieldType>ComponentInstance</fieldType>'
    '<inputParameters><name>cards</name><value><elementReference>forT_CardsJson</elementReference></value></inputParameters>'
    '<inputsOnNextNavToAssocScrn>UseStoredValues</inputsOnNextNavToAssocScrn><isRequired>true</isRequired>'
    '<storeOutputAutomatically>true</storeOutputAutomatically></fields>',
], None)
screen('ShowNoLicenses', 'My Licenses', [
    display('ML_None', '<p>You don\'t hold a license or permit from the Board yet. Once one is issued, it shows here with its QR code.</p>'),
], None)

desc = ('Screen Flow: Business License My Licenses. Portal page component (My Licenses tab of My Applications and Licenses): the '
        'signed-in person\'s own licenses and permits, each with its type in the page\'s language, number, status as the public '
        'reads it and the verification QR code (component licenseQrCode), which opens the license on the Verify License page. '
        'Inspectors ask licensees to show it. Runs in system context, filtered by the user\'s own person account; Draft '
        'licenses are left out.')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description>'
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>My Licenses {!$Flow.CurrentDateTime}</interviewLabel><label>My Licenses</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordLookups'])
body += '<runInMode>SystemModeWithoutSharing</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetRunningUser")}</start><status>Active</status>' + subflow + ''.join(els['variables']) + '</Flow>\n'
# Newest end date first.
i = body.find('<name>GetLicenses</name>')
j = body.find('</recordLookups>', i)
body = body[:i] + body[i:j].replace('<sortOrder>Asc</sortOrder>', '<sortOrder>Desc</sortOrder>') + body[j:]
# The screens are blocks on a page tab: no header, no Next/Finish footer.
body = body.replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>')
open(sys.argv[1] + '/ScreenFlowBusinessLicenseMyLicenses.flow-meta.xml', 'w').write(head + body)
print('written')
