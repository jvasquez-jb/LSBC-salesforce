"""Generates ScreenFlowAccountPortalHolds.flow-meta.xml (portal label: My Holds). Usage: python3 -I portalholds.py <flows dir>

Shows portal users the holds (stop codes) open on them and on the businesses they are Owner, Manager or School
Administrator of, with what to do to clear each one. It sits at the top of My Applications and Licenses and shows
nothing when there are no holds.

Portal users have no access to Record Alerts, so the flow runs in system context and returns only each hold's name, the
person or business it is on, and the public "how to clear" text, a custom label per category (HOW_TO_CLEAR below,
PortalHoldHowToClear<Category>), translated with the portal. Staff notes (the alert's Description) are never read.
A few categories' names are withheld (WITHHELD): the portal shows "Hold set by the Board" and asks the person to call.
A new category shows its name with the default text until a label is added here.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc

# Categories whose names the portal doesn't show (legal or investigative holds).
WITHHELD = ['StopCode14', 'StopCode24', 'StopCode29', 'StopCode30']
# Categories with their own text; the rest (and WITHHELD) use PortalHoldHowToClearDefault.
HOW_TO_CLEAR = ['InPersonVerificationRequired', 'NameChangeProofPending'] + [f'StopCode{n:02d}' for n in
               (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 27, 28, 31, 32)]

var('varT_HolderIds', 'String', 'The person account of the user and the businesses they are Owner, Manager or School Administrator of.', coll=True)
var('varT_Rows', 'String', 'One list item per open hold, built in the loop.')
var('varT_CategoryName', 'String', 'The current hold\'s category name.')
var('varT_CategoryDeveloperName', 'String', 'The current hold\'s category developer name.')
var('varT_HolderName', 'String', 'The name of the person or business the current hold is on.')

lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'ContactId', 'AccountId'],
       'AddOwnAccount', first=True, sort=None, fault='LoadError')
assignment('AddOwnAccount', 'Add Own Account to Holder Ids', [('varT_HolderIds', 'Add', REF('GetRunningUser.AccountId'))], 'GetRelations')
lookup('GetRelations', 'Get Account Contact Relations', 'AccountContactRelation',
       [('ContactId', 'EqualTo', REF('GetRunningUser.ContactId')), ('IsActive', 'EqualTo', BOOL(True)), ('IsDirect', 'EqualTo', BOOL(False))],
       ['Id', 'AccountId', 'Roles'], 'LoopThroughRelations', sort=None, fault='LoadError')
loop('LoopThroughRelations', 'Loop Through Relations', 'GetRelations', 'IsABusinessRole', 'GetHolds')
formula('forB_IsBusinessRole', 'Boolean',
        'OR(INCLUDES({!LoopThroughRelations.Roles}, "Owner"), INCLUDES({!LoopThroughRelations.Roles}, "Manager"), INCLUDES({!LoopThroughRelations.Roles}, "School Administrator"))',
        'True when the relation makes the user an Owner, Manager or School Administrator of the business.')
decision('IsABusinessRole', 'Is It an Owner, Manager or School Administrator?',
         [('BusinessRole', 'Yes', [cond('forB_IsBusinessRole', 'EqualTo', BOOL(True))], 'AddBusinessAccount', 'and')], 'LoopThroughRelations')
assignment('AddBusinessAccount', 'Add Business to Holder Ids', [('varT_HolderIds', 'Add', REF('LoopThroughRelations.AccountId'))], 'LoopThroughRelations')

lookup('GetHolds', 'Get Open Holds', 'RecordAlert', [('WhatId', 'In', REF('varT_HolderIds')), ('IsActive', 'EqualTo', BOOL(True))],
       ['Id', 'WhatId', 'RecordAlertCategoryId', 'EffectiveDate'], 'AreThereHolds', sort='EffectiveDate', fault='LoadError')
decision('AreThereHolds', 'Are There Open Holds?', [('Holds', 'Yes', [cond('GetHolds', 'IsEmpty', BOOL(False))], 'GetCategories', 'and')], 'NoHolds')
lookup('GetCategories', 'Get Hold Categories', 'RecordAlertCategory', [('DeveloperName', 'IsNull', BOOL(False))],
       ['Id', 'DeveloperName', 'MasterLabel'], 'GetHolders', sort=None, fault='LoadError')
lookup('GetHolders', 'Get Holders', 'Account', [('Id', 'In', REF('varT_HolderIds'))], ['Id', 'Name'], 'LoopThroughHolds', sort=None, fault='LoadError')

loop('LoopThroughHolds', 'Loop Through Holds', 'GetHolds', 'LoopThroughCategories', 'ShowHolds')
loop('LoopThroughCategories', 'Loop Through Categories', 'GetCategories', 'IsThisTheHoldsCategory', 'LoopThroughHolders')
decision('IsThisTheHoldsCategory', 'Is This the Hold\'s Category?',
         [('CategoryMatch', 'Yes', [cond('LoopThroughCategories.Id', 'EqualTo', REF('LoopThroughHolds.RecordAlertCategoryId'))], 'SetCategory', 'and')],
         'LoopThroughCategories')
assignment('SetCategory', 'Set Category', [('varT_CategoryName', 'Assign', REF('LoopThroughCategories.MasterLabel')),
                                           ('varT_CategoryDeveloperName', 'Assign', REF('LoopThroughCategories.DeveloperName'))], 'LoopThroughCategories')
loop('LoopThroughHolders', 'Loop Through Holders', 'GetHolders', 'IsThisTheHolder', 'AddHoldRow')
decision('IsThisTheHolder', 'Is This the Holder?',
         [('HolderMatch', 'Yes', [cond('LoopThroughHolders.Id', 'EqualTo', REF('LoopThroughHolds.WhatId'))], 'SetHolderName', 'and')], 'LoopThroughHolders')
assignment('SetHolderName', 'Set Holder Name', [('varT_HolderName', 'Assign', REF('LoopThroughHolders.Name'))], 'LoopThroughHolders')

withheld = ', '.join(f'{{!varT_CategoryDeveloperName}} = "{c}"' for c in WITHHELD)
formula('forT_HoldName', 'String', f'IF(OR({withheld}), {{!$Label.PortalHoldNameWithheld}}, {{!varT_CategoryName}})',
        'The hold\'s name as the portal shows it: the category name, or "Hold set by the Board" for withheld categories.')
cases = ', '.join(f'"{c}", {{!$Label.PortalHoldHowToClear{c}}}' for c in HOW_TO_CLEAR)
formula('forT_HowToClear', 'String', f'CASE({{!varT_CategoryDeveloperName}}, {cases}, {{!$Label.PortalHoldHowToClearDefault}})',
        'What to do to clear the hold: the category\'s label, else the default (call the Board).')
formula('forT_Row', 'String', '"<li><b>" & {!forT_HoldName} & "</b> (" & {!varT_HolderName} & ")<br/>" & {!forT_HowToClear} & "</li>"',
        'One list item: the hold, who it is on, and how to clear it.')
assignment('AddHoldRow', 'Add Hold Row', [('varT_Rows', 'Add', REF('forT_Row')), ('varT_CategoryName', 'Assign', STR('')),
                                         ('varT_CategoryDeveloperName', 'Assign', STR('')), ('varT_HolderName', 'Assign', STR(''))], 'LoopThroughHolds')

screen('ShowHolds', 'My Holds', [
    display('MH_Holds', '<h2>Holds on your license</h2><p>A hold stops a license from being printed and mailed. The license stays valid '
            'while the hold is open. Do what each hold says below; the Board ends the hold once it is cleared.</p><ul>{!varT_Rows}</ul>'),
], None)
screen('NoHolds', 'No Holds', [display('NH_Message', '<h2>Holds on your license</h2><p>You have no holds on your license.</p>')], None)
screen('LoadError', 'Holds Not Loaded', [display('LE_Message', '<h2>Holds on your license</h2><p>We couldn\'t load your holds. Please try again later or call the Board at 225-756-3404.</p>')], None)

desc = ('Screen Flow: Account Portal Holds. Portal page component (My Applications and Licenses): lists the holds (stop codes) open on the '
        'signed-in person and on the businesses they are Owner, Manager or School Administrator of, each with its name, who it is on and '
        'what to do to clear it (a custom label per category, PortalHoldHowToClear...). Always ends on a screen: the holds, a no-holds message, or an error message if they can\'t be read. Runs in system '
        'context because portal users have no access to Record Alerts; it reads only the category, holder and effective date, never staff notes. '
        'Legal and investigative holds (codes 14, 24, 29, 30) show as "Hold set by the Board".')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description>'
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>My Holds {!$Flow.CurrentDateTime}</interviewLabel><label>My Holds</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordLookups'])
body += '<runInMode>SystemModeWithoutSharing</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetRunningUser")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
# The screens are a block on a page: no header, no Next/Finish footer.
body = body.replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>')
open(sys.argv[1] + '/ScreenFlowAccountPortalHolds.flow-meta.xml', 'w').write(head + body)
print('written')
