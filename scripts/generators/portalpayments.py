"""Generates ScreenFlowPaymentPortalList.flow-meta.xml (portal label: My Payments). Usage: python3 -I portalpayments.py <flows dir>

The portal Fees page lists what is still owed; this list under it shows the payments the Board has recorded for the
signed-in person and for the businesses they are Owner or Manager of: date received, amount, method, how much is
applied to fees, any unapplied credit, and refund status. Read only.

Portal users have no access to Payment__c, so the flow runs in system context and reads only payments whose payer is
the user's own person account or one of those businesses. Shows nothing when there are none.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc

var('varT_PayerIds', 'String', 'The user\'s person account and the businesses they are Owner or Manager of.', coll=True)
var('varT_Rows', 'String', 'One table row per payment, built in the loop.')
var('varT_PayerName', 'String', 'The name of the account that made the payment being listed.')

lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'ContactId', 'AccountId'],
       'AddOwnAccount', first=True, sort=None)
assignment('AddOwnAccount', 'Add Own Account to Payer Ids', [('varT_PayerIds', 'Add', REF('GetRunningUser.AccountId'))], 'GetRelations')
lookup('GetRelations', 'Get Account Contact Relations', 'AccountContactRelation',
       [('ContactId', 'EqualTo', REF('GetRunningUser.ContactId')), ('IsActive', 'EqualTo', BOOL(True)), ('IsDirect', 'EqualTo', BOOL(False))],
       ['Id', 'AccountId', 'Roles'], 'LoopThroughRelations', sort=None)
loop('LoopThroughRelations', 'Loop Through Relations', 'GetRelations', 'IsAnOwnerOrManager', 'GetPayments')
formula('forB_IsOwnerOrManager', 'Boolean',
        'OR(INCLUDES({!LoopThroughRelations.Roles}, "Owner"), INCLUDES({!LoopThroughRelations.Roles}, "Manager"))',
        'True when the relation makes the user an Owner or Manager of the business.')
decision('IsAnOwnerOrManager', 'Is It an Owner or Manager?',
         [('OwnerOrManager', 'Yes', [cond('forB_IsOwnerOrManager', 'EqualTo', BOOL(True))], 'AddBusinessAccount', 'and')], 'LoopThroughRelations')
assignment('AddBusinessAccount', 'Add Business to Payer Ids', [('varT_PayerIds', 'Add', REF('LoopThroughRelations.AccountId'))], 'LoopThroughRelations')

lookup('GetPayments', 'Get Payments', 'Payment__c', [('Account__c', 'In', REF('varT_PayerIds'))],
       ['Id', 'Name', 'Account__c', 'ReceivedDate__c', 'Amount__c', 'Method__c', 'AppliedAmount__c', 'UnappliedAmount__c', 'Status__c', 'RefundStatus__c'],
       'AreTherePayments', sort='ReceivedDate__c')
decision('AreTherePayments', 'Are There Payments?', [('Payments', 'Yes', [cond('GetPayments', 'IsEmpty', BOOL(False))], 'GetPayers', 'and')], None)
lookup('GetPayers', 'Get Payers', 'Account', [('Id', 'In', REF('varT_PayerIds'))], ['Id', 'Name'], 'LoopThroughPayments', sort=None)
loop('LoopThroughPayments', 'Loop Through Payments', 'GetPayments', 'LoopThroughPayers', 'ShowPayments')
loop('LoopThroughPayers', 'Loop Through Payers', 'GetPayers', 'IsThisThePayer', 'AddPaymentRow')
decision('IsThisThePayer', 'Is This the Payer?',
         [('PayerMatch', 'Yes', [cond('LoopThroughPayers.Id', 'EqualTo', REF('LoopThroughPayments.Account__c'))], 'SetPayerName', 'and')], 'LoopThroughPayers')
assignment('SetPayerName', 'Set Payer Name', [('varT_PayerName', 'Assign', REF('LoopThroughPayers.Name'))], 'LoopThroughPayers')
formula('forT_Row', 'String',
        '"<tr><td>" & TEXT(MONTH({!LoopThroughPayments.ReceivedDate__c})) & "/" & TEXT(DAY({!LoopThroughPayments.ReceivedDate__c})) & "/" & TEXT(YEAR({!LoopThroughPayments.ReceivedDate__c}))'
        ' & "</td><td>" & {!varT_PayerName} & "</td><td>$" & TEXT({!LoopThroughPayments.Amount__c}) & "</td><td>" & TEXT({!LoopThroughPayments.Method__c})'
        ' & "</td><td>$" & TEXT(BLANKVALUE({!LoopThroughPayments.AppliedAmount__c}, 0)) & "</td><td>$" & TEXT(BLANKVALUE({!LoopThroughPayments.UnappliedAmount__c}, 0))'
        ' & "</td><td>" & TEXT({!LoopThroughPayments.Status__c}) & IF(ISBLANK(TEXT({!LoopThroughPayments.RefundStatus__c})), "", " / " & TEXT({!LoopThroughPayments.RefundStatus__c})) & "</td></tr>"',
        'One table row: date received, payer, amount, method, applied, unapplied, status (and refund status).')
assignment('AddPaymentRow', 'Add Payment Row', [('varT_Rows', 'Add', REF('forT_Row')), ('varT_PayerName', 'Assign', STR(''))], 'LoopThroughPayments')

screen('ShowPayments', 'My Payments', [
    display('MP_Payments', '<h2>Payments received</h2><p>Payments the Board has recorded for you and your businesses, newest last. Money not applied to a fee stays as a credit until the Board applies or refunds it.</p>'
            '<table class="lsbc-table"><tr><th>Received</th><th>Paid by</th><th>Amount</th><th>Method</th><th>Applied to fees</th><th>Credit</th><th>Status</th></tr>{!varT_Rows}</table>'),
], None)

desc = ('Screen Flow: Payment Portal List. Portal page component (Fees page): the payments recorded for the signed-in person and the businesses '
        'they are Owner or Manager of, with date received, amount, method, amount applied to fees, unapplied credit and status. Read only. Runs in '
        'system context because portal users have no access to payments; it reads only payments whose payer is one of those accounts. Shows nothing '
        'when there are none.')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description>'
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>My Payments {!$Flow.CurrentDateTime}</interviewLabel><label>My Payments</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordLookups'])
body += '<runInMode>SystemModeWithoutSharing</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetRunningUser")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
i = body.find('<screens><name>ShowPayments</name>')
j = body.find('</screens>', i)
body = body[:i] + body[i:j].replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>') + body[j:]
open(sys.argv[1] + '/ScreenFlowPaymentPortalList.flow-meta.xml', 'w').write(head + body)
print('written')
