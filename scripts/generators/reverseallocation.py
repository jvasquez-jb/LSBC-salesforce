"""Generates ScreenFlowPaymentAllocationReverse.flow-meta.xml. Usage: python3 -I reverseallocation.py <flows dir>

Reverse Allocation, from a payment allocation: Finance takes money that was applied to a fee back off it, with a reason.
The flow writes a second, negative allocation against the same fee item and payment, pointing at the one it reverses.
The fee's Amount Paid and Status re-total through the allocation trigger, and the money returns to the payment's
Unapplied Amount, where the Refund action can return it. Only Finance runs it (security.py, block AllocationReversal).

When the fee is owed again afterwards (Due or Partially Paid), the application's accepted Payment Receipt checklist item
(on the fee's record and the applications certified with it on the same form) is returned (Rejected, with a note), so the
portal asks the applicant to pay again and upload the new receipt, and the payments linked to that item are unlinked, so
accepting the new receipt records a new Card payment (Payment's Checklist Item is unique).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc
els.setdefault('recordUpdates', [])


def update_filtered(name, label, obj, filters, assigns, nxt, fault, desc=None):
    d = f'<description>{e(desc)}</description>' if desc else ''
    x = f'<recordUpdates><name>{name}</name>{d}<label>{e(label)}</label>{loc()}{conn(nxt)}{conn(fault, "faultConnector")}<filterLogic>and</filterLogic>'
    for f, op, v in filters:
        x += f'<filters><field>{f}</field><operator>{op}</operator><value>{val(v)}</value></filters>'
    for f, v in assigns:
        x += f'<inputAssignments><field>{f}</field><value>{val(v)}</value></inputAssignments>'
    els['recordUpdates'].append(x + f'<object>{obj}</object></recordUpdates>')


def update_many(name, label, ref, nxt, fault):
    els['recordUpdates'].append(f'<recordUpdates><name>{name}</name><label>{e(label)}</label>{loc()}{conn(nxt)}'
                                f'{conn(fault, "faultConnector")}<inputReference>{ref}</inputReference></recordUpdates>')

var('recordId', 'String', 'The payment allocation being reversed. Named recordId because the quick action passes the record under that name.', inp=True)

lookup('GetAllocation', 'Get Payment Allocation', 'PaymentAllocation__c', [('Id', 'EqualTo', REF('recordId'))],
       ['Id', 'Name', 'Amount__c', 'FeeItem__c', 'ForYear__c', 'Payment__c', 'ReversedAllocation__c'],
       'GetPayment', first=True, sort=None)
lookup('GetPayment', 'Get Payment', 'Payment__c', [('Id', 'EqualTo', REF('GetAllocation.Payment__c'))],
       ['Id', 'Name', 'Status__c'], 'GetFeeItem', first=True, sort=None)
lookup('GetFeeItem', 'Get Fee Item', 'RegulatoryTrxnFeeItem', [('Id', 'EqualTo', REF('GetAllocation.FeeItem__c'))],
       ['Id', 'Name', 'RegulatoryTrxnFeeId'], 'GetExistingReversals', first=True, sort=None)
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
], 'GetReversedFee', 'CouldNotReverse')

# ---- Payment receipt: the fee is owed again, so the receipt that settled it no longer does.
var('varT_ReceiptParentIds', 'String', 'The records whose Payment Receipt item covers the fee: the fee\'s own record and, for an individual application, the others certified with it on the same form.', coll=True)
var('varT_ReceiptItemIds', 'String', 'The Payment Receipt items returned.', coll=True)
var('varR_ReceiptItem', 'SObject', 'One Payment Receipt item being returned.', obj='DocumentChecklistItem')
var('varR_ReceiptItems', 'SObject', 'The Payment Receipt items being returned.', coll=True, obj='DocumentChecklistItem')
var('varR_LinkedPayment', 'SObject', 'One payment being unlinked from a returned receipt.', obj='Payment__c')
var('varR_LinkedPayments', 'SObject', 'The payments being unlinked from the returned receipts.', coll=True, obj='Payment__c')
var('varB_ReceiptReturned', 'Boolean', 'True once a Payment Receipt item has been returned.', default=BOOL(False))
formula('forT_ReceiptNote', 'String', 'IF(NOT({!varB_ReceiptReturned}), "", "The application\'s Payment Receipt checklist item was Accepted; it is now returned, so the portal asks the applicant to pay again and upload the new receipt.")',
        'A line for the last screen when a Payment Receipt item was returned.')
lookup('GetReversedFee', 'Get Reversed Fee', 'RegulatoryTrxnFee', [('Id', 'EqualTo', REF('GetFeeItem.RegulatoryTrxnFeeId'))],
       ['Id', 'Status', 'ParentRecordId'], 'IsTheFeeOwedAgain', first=True, sort=None)
decision('IsTheFeeOwedAgain', 'Is the Fee Owed Again?', [
    ('OwedAgain', 'Yes', [cond('GetReversedFee.Status', 'EqualTo', STR('DUE')), cond('GetReversedFee.Status', 'EqualTo', STR('PARTIALLY_PAID'))], 'SetReceiptParentIds', 'or'),
], 'Reversed')
assignment('SetReceiptParentIds', 'Set Receipt Records to the Fee\'s Record',
           [('varT_ReceiptParentIds', 'Add', REF('GetReversedFee.ParentRecordId'))], 'GetFeeApplication')
lookup('GetFeeApplication', 'Get Fee Application', 'IndividualApplication', [('Id', 'EqualTo', REF('GetReversedFee.ParentRecordId'))],
       ['Id', 'AccountId', 'CertifiedDateTime__c'], 'GetSameSubmission', first=True, sort=None)
lookup('GetSameSubmission', 'Get Applications from the Same Submission', 'IndividualApplication',
       [('AccountId', 'EqualTo', REF('GetFeeApplication.AccountId')),
        ('CertifiedDateTime__c', 'EqualTo', REF('GetFeeApplication.CertifiedDateTime__c')),
        ('CertifiedDateTime__c', 'IsNull', BOOL(False))], ['Id'], 'LoopThroughSameSubmission', sort=None)
loop('LoopThroughSameSubmission', 'Loop Through Same Submission', 'GetSameSubmission', 'AddSubmissionApplication', 'GetReceiptDocumentType')
assignment('AddSubmissionApplication', 'Add Application to Receipt Records',
           [('varT_ReceiptParentIds', 'Add', REF('LoopThroughSameSubmission.Id'))], 'LoopThroughSameSubmission')
lookup('GetReceiptDocumentType', 'Get Receipt Document Type', 'DocumentType',
       [('DeveloperName', 'EqualTo', STR('PaymentReceipt'))], ['Id'], 'GetAcceptedReceiptItems', first=True, sort=None)
lookup('GetAcceptedReceiptItems', 'Get Accepted Payment Receipt Items', 'DocumentChecklistItem',
       [('ParentRecordId', 'In', REF('varT_ReceiptParentIds')), ('DocumentTypeId', 'EqualTo', REF('GetReceiptDocumentType.Id')),
        ('Status', 'EqualTo', STR('Accepted')), ('PrimaryChecklistItem__c', 'IsNull', BOOL(True))], ['Id'], 'AreThereAcceptedReceipts', sort=None)
decision('AreThereAcceptedReceipts', 'Are There Accepted Payment Receipt Items?',
         [('Accepted', 'Yes', [cond('GetAcceptedReceiptItems', 'IsEmpty', BOOL(False))], 'LoopThroughReceiptItems', 'and')], 'Reversed')
loop('LoopThroughReceiptItems', 'Loop Through Payment Receipt Items', 'GetAcceptedReceiptItems', 'SetReceiptItemReturned', 'ReturnReceiptItems')
assignment('SetReceiptItemReturned', 'Set Receipt Item Status to Rejected', [
    ('varR_ReceiptItem.Id', 'Assign', REF('LoopThroughReceiptItems.Id')),
    ('varR_ReceiptItem.Status', 'Assign', STR('Rejected')),
    ('varR_ReceiptItem.Comments', 'Assign', STR('The payment for this fee was reversed by the Board. Please pay the fee again and upload the new receipt.')),
    ('varR_ReceiptItems', 'Add', REF('varR_ReceiptItem')),
    ('varT_ReceiptItemIds', 'Add', REF('LoopThroughReceiptItems.Id')),
], 'LoopThroughReceiptItems')
update_many('ReturnReceiptItems', 'Update Payment Receipt Items', 'varR_ReceiptItems', 'SetReceiptReturned', 'CouldNotReturnReceipt')
assignment('SetReceiptReturned', 'Set Receipt Returned to True', [('varB_ReceiptReturned', 'Assign', BOOL(True))], 'GetLinkedPayments')
lookup('GetLinkedPayments', 'Get Payments Linked to the Receipts', 'Payment__c',
       [('ChecklistItem__c', 'In', REF('varT_ReceiptItemIds'))], ['Id'], 'AreTherePaymentsLinked', sort=None)
decision('AreTherePaymentsLinked', 'Are There Payments Linked to the Receipts?',
         [('Linked', 'Yes', [cond('GetLinkedPayments', 'IsEmpty', BOOL(False))], 'LoopThroughLinkedPayments', 'and')], 'Reversed')
loop('LoopThroughLinkedPayments', 'Loop Through Linked Payments', 'GetLinkedPayments', 'SetPaymentUnlinked', 'UnlinkPayments')
assignment('SetPaymentUnlinked', 'Set Checklist Item on Payment to Blank', [
    ('varR_LinkedPayment.Id', 'Assign', REF('LoopThroughLinkedPayments.Id')),
    ('varR_LinkedPayment.ChecklistItem__c', 'Assign', STR('')),
    ('varR_LinkedPayments', 'Add', REF('varR_LinkedPayment')),
], 'LoopThroughLinkedPayments')
update_many('UnlinkPayments', 'Update Linked Payments', 'varR_LinkedPayments', 'Reversed', 'CouldNotReturnReceipt')

screen('Reversed', 'Allocation Reversed', [
    display('R_Message', '<p><b>{!forC_Amount}</b> is back on payment {!GetPayment.Name} as unapplied money, and fee item {!GetFeeItem.Name} shows that much less paid.</p>'
            '<p>To return the money to the payer, open the payment and run Refund. If the fee was charged in error, also cancel the fee so it no longer shows as owed.</p><p>{!forT_ReceiptNote}</p>'),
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
screen('CouldNotReturnReceipt', 'Could Not Return Payment Receipt', [
    display('CNRR_Message', '<p><b>The allocation is reversed</b>, but the application\'s Payment Receipt checklist item could not be returned.</p><p>{!$Flow.FaultMessage}</p>'
            '<p>Open the application\'s checklist and set the Payment Receipt item to Rejected, so the applicant is asked to pay again.</p>'),
], None)
screen('CouldNotReverse', 'Could Not Reverse Allocation', [
    display('CNR_Message', '<p>The allocation could not be reversed, and nothing changed.</p><p>{!$Flow.FaultMessage}</p>'),
], None)

desc = ('Screen Flow: Payment Allocation Reverse. Runs from the Reverse Allocation action on a payment allocation, for Finance. '
        'Takes money already applied to a fee back off it, with a required reason: it creates a negative allocation for the same amount, '
        'on the same payment, fee item and license year, linked to the allocation it reverses. The fee re-totals (Amount Paid and Status) and the '
        'money returns to the payment\'s unapplied amount, where Refund can return it to the payer. An allocation can be reversed once; '
        'a reversal, a refund or an allocation on a returned payment cannot be reversed. When the fee is owed again, the application\'s accepted Payment Receipt item is returned (Rejected, with a note) so the portal asks the applicant to pay again, and the payments linked to that item are unlinked so the new receipt records a new payment.')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description>'
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>Screen Flow: Payment Allocation Reverse {!$Flow.CurrentDateTime}</interviewLabel><label>Screen Flow: Payment Allocation Reverse</label>' + ''.join(els['loops'])
body_loops = ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordLookups']) + ''.join(els['recordUpdates'])
body += '<runInMode>DefaultMode</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("GetAllocation")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
open(sys.argv[1] + '/ScreenFlowPaymentAllocationReverse.flow-meta.xml', 'w').write(head + body)
print('written')
