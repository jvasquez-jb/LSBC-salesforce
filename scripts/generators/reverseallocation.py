"""Generates ScreenFlowPaymentAllocationReverse.flow-meta.xml. Usage: python3 -I reverseallocation.py <flows dir>

Reverse Allocation, from a payment allocation: Finance takes money that was applied to a fee back off it, with a reason.
The flow writes a second, negative allocation against the same fee item and payment, pointing at the one it reverses.
The fee's Amount Paid and Status re-total through the allocation trigger, and the money returns to the payment's
Unapplied Amount, where the Refund action can return it. Only Finance runs it (security.py, block AllocationReversal).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc

var('recordId', 'String', 'The payment allocation being reversed. Named recordId because the quick action passes the record under that name.', inp=True)

lookup('GetAllocation', 'Get Payment Allocation', 'PaymentAllocation__c', [('Id', 'EqualTo', REF('recordId'))],
       ['Id', 'Name', 'Amount__c', 'FeeItem__c', 'ForYear__c', 'Payment__c', 'ReversedAllocation__c'],
       'GetPayment', first=True, sort=None)
lookup('GetPayment', 'Get Payment', 'Payment__c', [('Id', 'EqualTo', REF('GetAllocation.Payment__c'))],
       ['Id', 'Name', 'Status__c'], 'GetFeeItem', first=True, sort=None)
lookup('GetFeeItem', 'Get Fee Item', 'RegulatoryTrxnFeeItem', [('Id', 'EqualTo', REF('GetAllocation.FeeItem__c'))],
       ['Id', 'Name'], 'GetExistingReversals', first=True, sort=None)
lookup('GetExistingReversals', 'Get Existing Reversals', 'PaymentAllocation__c',
       [('ReversedAllocation__c', 'EqualTo', REF('recordId'))], ['Id', 'Name'], 'CanTheAllocationBeReversed')

formula('forC_Amount', 'Currency', '{!GetAllocation.Amount__c}', 'The allocation amount, shown as money.', scale=2)
formula('forC_Reversal', 'Currency', '0 - {!GetAllocation.Amount__c}', 'The reversing allocation: the same amount, negative.', scale=2)

decision('CanTheAllocationBeReversed', 'Can the Allocation Be Reversed?', [
    ('IsAReversal', 'Is a Reversal or Refund', [cond('GetAllocation.Amount__c', 'LessThanOrEqualTo', NUM(0))], 'CannotReverse', 'and'),
    ('IsAlreadyReversed', 'Already Reversed', [cond('GetExistingReversals', 'IsEmpty', BOOL(False))], 'AlreadyReversed', 'and'),
    ('Returned', 'Payment Returned', [cond('GetPayment.Status__c', 'EqualTo', STR('Returned'))], 'CannotReverseReturned', 'and'),
], 'ReverseAllocation', default_label='Yes')

screen('ReverseAllocation', 'Reverse Allocation', [
    display('RA_Intro', '<p>Allocation {!GetAllocation.Name}: <b>{!forC_Amount}</b> from payment {!GetPayment.Name}, applied to fee item <b>{!GetFeeItem.Name}</b>.</p>'
            '<p>Reversing it takes the whole amount back off the fee item: the fee shows that much less paid, and the money returns to the payment\'s unapplied amount. '
            'To give the money back to the payer, run Refund on the payment afterwards.</p>'),
    inp('RA_Reason', 'String', 'Reason for the reversal', required=True,
        help='Why the money comes off the fee, for example: fee charged in error, or application withdrawn.',
        rule=('Enter a reason of no more than 255 characters.', 'LEN({!RA_Reason}) <= 255')),
], 'CreateReversal', next_label='Reverse Allocation')

create_one('CreateReversal', 'Create Reversing Allocation', 'PaymentAllocation__c', [
    ('Payment__c', REF('GetAllocation.Payment__c')),
    ('FeeItem__c', REF('GetAllocation.FeeItem__c')),
    ('ForYear__c', REF('GetAllocation.ForYear__c')),
    ('Amount__c', REF('forC_Reversal')),
    ('ReversalReason__c', REF('RA_Reason')),
    ('ReversedAllocation__c', REF('recordId')),
], 'Reversed', 'CouldNotReverse')

screen('Reversed', 'Allocation Reversed', [
    display('R_Message', '<p><b>{!forC_Amount}</b> is back on payment {!GetPayment.Name} as unapplied money, and fee item {!GetFeeItem.Name} shows that much less paid.</p>'
            '<p>To return the money to the payer, open the payment and run Refund. If the fee was charged in error, also cancel the fee so it no longer shows as owed.</p>'),
], None, next_label='Done')
screen('CannotReverse', 'Cannot Reverse This Allocation', [
    display('CR_Message', '<p>This allocation is already a reversal or a refund (its amount is not more than zero), so it can\'t be reversed. Nothing changed.</p>'),
], None, next_label='Done')
screen('AlreadyReversed', 'Already Reversed', [
    display('AR_Message', '<p>This allocation has already been reversed: see its Reversals list. Nothing changed.</p>'),
], None, next_label='Done')
screen('CannotReverseReturned', 'Cannot Reverse a Returned Payment', [
    display('CRR_Message', '<p>Payment {!GetPayment.Name} was returned (for example, a bounced check), so its allocations no longer count toward the fee. Nothing changed.</p>'),
], None, next_label='Done')
screen('CouldNotReverse', 'Could Not Reverse Allocation', [
    display('CNR_Message', '<p>The allocation could not be reversed, and nothing changed.</p><p>{!$Flow.FaultMessage}</p>'),
], None)

desc = ('Screen Flow: Payment Allocation Reverse. Runs from the Reverse Allocation action on a payment allocation, for Finance. '
        'Takes money already applied to a fee back off it, with a required reason: it creates a negative allocation for the same amount, '
        'on the same payment, fee item and license year, linked to the allocation it reverses. The fee re-totals (Amount Paid and Status) and the '
        'money returns to the payment\'s unapplied amount, where Refund can return it to the payer. An allocation can be reversed once; '
        'a reversal, a refund or an allocation on a returned payment cannot be reversed.')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['decisions']) + f'<description>{e(desc)}</description>'
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>Screen Flow: Payment Allocation Reverse {!$Flow.CurrentDateTime}</interviewLabel><label>Screen Flow: Payment Allocation Reverse</label>'
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordLookups'])
body += '<runInMode>DefaultMode</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetAllocation")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
open(sys.argv[1] + '/ScreenFlowPaymentAllocationReverse.flow-meta.xml', 'w').write(head + body)
print('written')
