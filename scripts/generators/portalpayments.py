"""Generates ScreenFlowPaymentPortalList.flow-meta.xml (portal label: My Payments). Usage: python3 -I portalpayments.py <flows dir>

The portal Fees page lists what is still owed; this list under it shows the payments the Board has recorded for the
signed-in person and for the businesses they are Owner or Manager of: date received, amount, method, how much is
applied to fees, any unapplied credit, and refund status. Read only.

Portal users have no access to Payment__c, so the flow runs in system context and reads only payments whose payer is
the user's own person account or one of those businesses. Says so when there are none, and asks the user to try again or call the Board if the payments can't be read.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc

var('varT_PayerIds', 'String', 'The user\'s person account and the businesses they are Owner or Manager of.', coll=True)
var('varT_PaymentIds', 'String', 'The payments listed.', coll=True)
var('varT_FeeItemIds', 'String', 'The fee items the listed payments were applied to.', coll=True)
var('varT_Rows', 'String', 'One table row per payment, built in the loop.')
var('varT_PayerName', 'String', 'The name of the account that made the payment being listed.')
var('varT_AppliedTo', 'String', 'What the payment being listed was applied to, one line per allocation.')
var('varT_FeeItemName', 'String', 'The name of the fee item an allocation applies to.')

F = 'LoadError'
lookup('GetRunningUser', 'Get Running User', 'User', [('Id', 'EqualTo', REF('$User.Id'))], ['Id', 'ContactId', 'AccountId'],
       'AddOwnAccount', first=True, sort=None, fault=F)
assignment('AddOwnAccount', 'Add Own Account to Payer Ids', [('varT_PayerIds', 'Add', REF('GetRunningUser.AccountId'))], 'GetRelations')
lookup('GetRelations', 'Get Account Contact Relations', 'AccountContactRelation',
       [('ContactId', 'EqualTo', REF('GetRunningUser.ContactId')), ('IsActive', 'EqualTo', BOOL(True)), ('IsDirect', 'EqualTo', BOOL(False))],
       ['Id', 'AccountId', 'Roles'], 'LoopThroughRelations', sort=None, fault=F)
loop('LoopThroughRelations', 'Loop Through Relations', 'GetRelations', 'IsAnOwnerOrManager', 'GetPayments')
formula('forB_IsOwnerOrManager', 'Boolean',
        'OR(INCLUDES({!LoopThroughRelations.Roles}, "Owner"), INCLUDES({!LoopThroughRelations.Roles}, "Manager"))',
        'True when the relation makes the user an Owner or Manager of the business.')
decision('IsAnOwnerOrManager', 'Is It an Owner or Manager?',
         [('OwnerOrManager', 'Yes', [cond('forB_IsOwnerOrManager', 'EqualTo', BOOL(True))], 'AddBusinessAccount', 'and')], 'LoopThroughRelations')
assignment('AddBusinessAccount', 'Add Business to Payer Ids', [('varT_PayerIds', 'Add', REF('LoopThroughRelations.AccountId'))], 'LoopThroughRelations')

lookup('GetPayments', 'Get Payments', 'Payment__c', [('Account__c', 'In', REF('varT_PayerIds'))],
       ['Id', 'Name', 'Account__c', 'ReceivedDate__c', 'Amount__c', 'Method__c', 'ExternalReference__c', 'UnappliedAmount__c', 'Status__c', 'RefundStatus__c'],
       'AreTherePayments', sort='ReceivedDate__c', fault=F)
decision('AreTherePayments', 'Are There Payments?', [('Payments', 'Yes', [cond('GetPayments', 'IsEmpty', BOOL(False))], 'LoopToCollectPaymentIds', 'and')],
         'NoPayments')
loop('LoopToCollectPaymentIds', 'Loop Through Payments to Collect Ids', 'GetPayments', 'AddPaymentId', 'GetAllocations')
assignment('AddPaymentId', 'Add Payment Id', [('varT_PaymentIds', 'Add', REF('LoopToCollectPaymentIds.Id'))], 'LoopToCollectPaymentIds')
lookup('GetAllocations', 'Get Payment Allocations', 'PaymentAllocation__c', [('Payment__c', 'In', REF('varT_PaymentIds'))],
       ['Id', 'Payment__c', 'FeeItem__c', 'Amount__c', 'ForYear__c'], 'LoopToCollectFeeItemIds', sort='CreatedDate', fault=F)
loop('LoopToCollectFeeItemIds', 'Loop Through Allocations to Collect Fee Items', 'GetAllocations', 'AddFeeItemId', 'GetFeeItems')
assignment('AddFeeItemId', 'Add Fee Item Id', [('varT_FeeItemIds', 'Add', REF('LoopToCollectFeeItemIds.FeeItem__c'))], 'LoopToCollectFeeItemIds')
lookup('GetFeeItems', 'Get Fee Items', 'RegulatoryTrxnFeeItem', [('Id', 'In', REF('varT_FeeItemIds'))], ['Id', 'Name'], 'GetPayers', sort=None, fault=F)
lookup('GetPayers', 'Get Payers', 'Account', [('Id', 'In', REF('varT_PayerIds'))], ['Id', 'Name'], 'LoopThroughPayments', sort=None, fault=F)
loop('LoopThroughPayments', 'Loop Through Payments', 'GetPayments', 'LoopThroughPayers', 'ShowPayments')
loop('LoopThroughPayers', 'Loop Through Payers', 'GetPayers', 'IsThisThePayer', 'LoopThroughAllocations')
decision('IsThisThePayer', 'Is This the Payer?',
         [('PayerMatch', 'Yes', [cond('LoopThroughPayers.Id', 'EqualTo', REF('LoopThroughPayments.Account__c'))], 'SetPayerName', 'and')], 'LoopThroughPayers')
assignment('SetPayerName', 'Set Payer Name', [('varT_PayerName', 'Assign', REF('LoopThroughPayers.Name'))], 'LoopThroughPayers')
# what the payment was applied to: each of its allocations, by fee item name, amount and year (a reversal shows as a negative amount)
loop('LoopThroughAllocations', 'Loop Through Allocations', 'GetAllocations', 'IsThisPaymentsAllocation', 'AddPaymentRow')
decision('IsThisPaymentsAllocation', 'Is It This Payment\'s Allocation?',
         [('AllocationMatch', 'Yes', [cond('LoopThroughAllocations.Payment__c', 'EqualTo', REF('LoopThroughPayments.Id'))], 'LoopThroughFeeItems', 'and')],
         'LoopThroughAllocations')
loop('LoopThroughFeeItems', 'Loop Through Fee Items', 'GetFeeItems', 'IsThisTheFeeItem', 'AddAppliedTo')
decision('IsThisTheFeeItem', 'Is This the Fee Item?',
         [('FeeItemMatch', 'Yes', [cond('LoopThroughFeeItems.Id', 'EqualTo', REF('LoopThroughAllocations.FeeItem__c'))], 'SetFeeItemName', 'and')],
         'LoopThroughFeeItems')
assignment('SetFeeItemName', 'Set Fee Item Name', [('varT_FeeItemName', 'Assign', REF('LoopThroughFeeItems.Name'))], 'LoopThroughFeeItems')
formula('forT_AppliedLine', 'String',
        '{!varT_FeeItemName} & IF(ISBLANK({!LoopThroughAllocations.ForYear__c}), "", " (" & {!LoopThroughAllocations.ForYear__c} & ")") & ": $" & TEXT({!LoopThroughAllocations.Amount__c}) & "<br/>"',
        'One line of what the payment was applied to: fee item, year and amount.')
assignment('AddAppliedTo', 'Add Applied To Line', [('varT_AppliedTo', 'Add', REF('forT_AppliedLine')), ('varT_FeeItemName', 'Assign', STR(''))],
           'LoopThroughAllocations')
formula('forT_Row', 'String',
        '"<tr><td>" & TEXT(MONTH({!LoopThroughPayments.ReceivedDate__c})) & "/" & TEXT(DAY({!LoopThroughPayments.ReceivedDate__c})) & "/" & TEXT(YEAR({!LoopThroughPayments.ReceivedDate__c}))'
        ' & "</td><td>" & {!varT_PayerName} & "</td><td>$" & TEXT({!LoopThroughPayments.Amount__c}) & "</td><td>" & TEXT({!LoopThroughPayments.Method__c})'
        ' & "</td><td>" & BLANKVALUE({!LoopThroughPayments.ExternalReference__c}, {!LoopThroughPayments.Name})'
        ' & "</td><td>" & {!varT_AppliedTo} & "</td><td>$" & TEXT(BLANKVALUE({!LoopThroughPayments.UnappliedAmount__c}, 0))'
        ' & "</td><td>" & TEXT({!LoopThroughPayments.Status__c}) & IF(ISBLANK(TEXT({!LoopThroughPayments.RefundStatus__c})), "", " / " & TEXT({!LoopThroughPayments.RefundStatus__c})) & "</td></tr>"',
        'One table row: date received, payer, amount, method, receipt or transaction number, what it was applied to, credit, status (and refund status).')
assignment('AddPaymentRow', 'Add Payment Row', [('varT_Rows', 'Add', REF('forT_Row')), ('varT_PayerName', 'Assign', STR('')),
                                               ('varT_AppliedTo', 'Assign', STR(''))], 'LoopThroughPayments')

screen('ShowPayments', 'My Payments', [
    display('MP_Payments', '<h2>My Payments</h2><p>Payments the Board has recorded for you and your businesses, newest last. Money not applied to a fee stays as a credit until the Board applies or refunds it.</p>'
            '<table class="lsbc-table"><tr><th>Received</th><th>Paid by</th><th>Amount</th><th>Method</th><th>Receipt or transaction number</th><th>Applied to</th><th>Credit</th><th>Status</th></tr>{!varT_Rows}</table>'),
], None)
screen('NoPayments', 'No Payments', [display('NP_Message', '<h2>My Payments</h2><p>You have no recorded payments yet.</p>')], None)
screen('LoadError', 'Payments Not Loaded', [display('LE_Message', '<h2>My Payments</h2><p>We couldn\'t load your payments. Please try again later or call the Board at 225-756-3404.</p>')], None)

desc = ('Screen Flow: Payment Portal List. Portal page component (Fees page): the payments recorded for the signed-in person and the businesses '
        'they are Owner or Manager of, with date received, amount, method, amount applied to fees, unapplied credit and status. Read only. Runs in '
        'system context because portal users have no access to payments; it reads only payments whose payer is one of those accounts. Each payment '
        'shows its receipt or transaction number and what it was applied to. Always ends on a screen: the list, a no-payments message, or an '
        'error message if the payments can\'t be read.')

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
body = body.replace('<showFooter>true</showFooter>', '<showFooter>false</showFooter>')
open(sys.argv[1] + '/ScreenFlowPaymentPortalList.flow-meta.xml', 'w').write(head + body)
print('written')
