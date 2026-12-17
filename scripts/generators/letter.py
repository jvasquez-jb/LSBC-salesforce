"""Generates ScreenFlowLetterGenerate.flow-meta.xml. Usage: python3 -I letter.py <flows dir>"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flowlib import *  # noqa
from flowlib import els, e, conn, loc

FORM_LINK = '<a href="/resource/LicenseRenewalForm" target="_blank">Print the License Renewal Form</a>'

var('recordId', 'String', 'The account or application the letter is for. Named recordId because the quick action passes the record under that name.', inp=True)
var('varT_ObjectName', 'String', 'The record\'s object, used to offer only the letters that apply to it.')

formula('forT_ObjectName', 'String',
        'CASE(LEFT({!recordId}, 3), "001", "Account", "0iT", "IndividualApplication", "0f0", "BusinessLicenseApplication", "")',
        'The object the record belongs to, from the first three characters of its Id (fixed for these standard objects).')

assignment('SetObjectName', 'Set Object Name', [('varT_ObjectName', 'Assign', REF('forT_ObjectName'))], 'ChooseLetter')

els['dynamicChoiceSets'].append(
    '<dynamicChoiceSets><name>choice_Template</name><dataType>String</dataType><displayField>MasterLabel</displayField>'
    '<filterLogic>and</filterLogic><filters><field>AppliesTo__c</field><operator>Contains</operator><value><elementReference>varT_ObjectName</elementReference></value></filters>'
    '<object>LetterTemplate__mdt</object><sortField>MasterLabel</sortField><sortOrder>Asc</sortOrder><valueField>DeveloperName</valueField></dynamicChoiceSets>')

for group, label in [('Financial', 'Financial'), ('NameAddressChanges', 'Name Address Changes')]:
    els['dynamicChoiceSets'].append(
        f'<dynamicChoiceSets><name>choice_{group}Reason</name><dataType>String</dataType><displayField>ReasonText__c</displayField>'
        '<filterLogic>and</filterLogic><filters><field>LetterTemplate__c</field><operator>EqualTo</operator><value><elementReference>GetLetterTemplate.Id</elementReference></value></filters>'
        f'<filters><field>ReasonGroup__c</field><operator>EqualTo</operator><value><stringValue>{group}</stringValue></value></filters>'
        '<object>LetterReason__mdt</object><sortField>SortOrder__c</sortField><sortOrder>Asc</sortOrder><valueField>DeveloperName</valueField></dynamicChoiceSets>')

screen('ChooseLetter', 'Choose Letter', [
    display('CL_Intro', '<p>Choose a letter. It is saved as a PDF in this record\'s Files, ready to print or email.</p>'),
    '<fields><name>CL_Template</name><choiceReferences>choice_Template</choiceReferences><dataType>String</dataType>'
    '<fieldText>Letter</fieldText><fieldType>RadioButtons</fieldType><isRequired>true</isRequired></fields>',
    '<fields><name>CL_Details</name><dataType>String</dataType><fieldText>Details for the letter</fieldText><fieldType>LargeTextArea</fieldType>'
    '<helpText>Printed where the letter says {{Details}}: for example, the check number and amount of a returned payment, or the whole text of a problem letter. On the returned mail letter it prints after the Other reason. Leave blank if there is nothing to add.</helpText>'
    '<isRequired>false</isRequired></fields>',
    display('CL_RenewalForm', f'<p>Need a blank License Renewal Form to enclose? {FORM_LINK}.</p>'),
], 'GetLetterTemplate', next_label='Next')

lookup('GetLetterTemplate', 'Get Letter Template', 'LetterTemplate__mdt', [('DeveloperName', 'EqualTo', REF('CL_Template'))], ['Id', 'MasterLabel'],
       'GetFinancialReasons', first=True, sort=None)
lookup('GetFinancialReasons', 'Get Financial Reasons', 'LetterReason__mdt',
       [('LetterTemplate__c', 'EqualTo', REF('GetLetterTemplate.Id')), ('ReasonGroup__c', 'EqualTo', STR('Financial'))], ['Id'],
       'GetNameAddressChangesReasons', first=True, sort=None)
lookup('GetNameAddressChangesReasons', 'Get Name Address Changes Reasons', 'LetterReason__mdt',
       [('LetterTemplate__c', 'EqualTo', REF('GetLetterTemplate.Id')), ('ReasonGroup__c', 'EqualTo', STR('NameAddressChanges'))], ['Id'],
       'DoesTheLetterHaveReasons', first=True, sort=None)
decision('DoesTheLetterHaveReasons', 'Does the Letter Have Reasons?', [
    ('LetterHasReasons', 'Yes', [cond('GetFinancialReasons.Id', 'IsNull', BOOL(False)), cond('GetNameAddressChangesReasons.Id', 'IsNull', BOOL(False))],
     'ChooseReasons', 'or'),
], 'SaveLetter')

def reason_group(name, label, choice, lookup_name):
    return (f'<fields><name>{name}</name><choiceReferences>{choice}</choiceReferences><dataType>String</dataType>'
            f'<fieldText>{e(label)}</fieldText><fieldType>MultiSelectCheckboxes</fieldType><isRequired>false</isRequired>'
            f'<visibilityRule><conditionLogic>and</conditionLogic>{cond(lookup_name + ".Id", "IsNull", BOOL(False))}</visibilityRule></fields>')

screen('ChooseReasons', 'Choose Reasons', [
    display('CR_Intro', '<p><b>{!GetLetterTemplate.MasterLabel}</b>: tick the reasons that apply. The letter prints only the reasons ticked.</p>'),
    reason_group('CR_Financial', 'Financial', 'choice_FinancialReason', 'GetFinancialReasons'),
    reason_group('CR_NameAddressChanges', 'Last name/address changes', 'choice_NameAddressChangesReason', 'GetNameAddressChangesReasons'),
], 'SaveLetter', next_label='Save Letter')

formula('forT_Reasons', 'String', '{!CR_Financial} & ";" & {!CR_NameAddressChanges}',
        'The reasons ticked on both lists, developer names separated by semicolons, for the letter.')

els['actionCalls'] = [
    '<actionCalls><name>SaveLetter</name><label>Save Letter PDF</label>' + loc() +
    '<actionName>LetterPdfSaveAction</actionName><actionType>apex</actionType>' + conn('LetterSaved') + conn('CouldNotSaveLetter', 'faultConnector') +
    '<flowTransactionModel>CurrentTransaction</flowTransactionModel>'
    '<inputParameters><name>details</name><value><elementReference>CL_Details</elementReference></value></inputParameters>'
    '<inputParameters><name>reasons</name><value><elementReference>forT_Reasons</elementReference></value></inputParameters>'
    '<inputParameters><name>recordId</name><value><elementReference>recordId</elementReference></value></inputParameters>'
    '<inputParameters><name>templateName</name><value><elementReference>CL_Template</elementReference></value></inputParameters>'
    '<storeOutputAutomatically>true</storeOutputAutomatically></actionCalls>'
]

screen('LetterSaved', 'Letter Saved', [
    display('LS_Message', '<p><b>The letter is saved.</b></p><p>{!SaveLetter.title} is in this record\'s Files. '
            '<a href="/lightning/r/ContentDocument/{!SaveLetter.contentDocumentId}/view" target="_blank">Open the letter</a> to print or download it.</p>'),
    '<fields><name>LS_EncloseRenewalForm</name><fieldText>' + e(f'<p><b>Enclose a blank License Renewal Form with this letter.</b> {FORM_LINK}.</p>') + '</fieldText>'
    '<fieldType>DisplayText</fieldType><visibilityRule><conditionLogic>and</conditionLogic>'
    + cond('SaveLetter.enclosesRenewalForm', 'EqualTo', BOOL(True)) + '</visibilityRule></fields>',
], None, next_label='Done')
screen('CouldNotSaveLetter', 'Could Not Save Letter', [
    display('CNSL_Message', '<p>The letter could not be created.</p><p>{!$Flow.FaultMessage}</p>'),
], None)

desc = ('Creates a letter from a Letter Template and saves it as a PDF in the record\'s Files, from the Generate Letter action on an account or an '
        'application. Staff choose one of the letters that apply to the record, tick its reasons if it has Letter Reasons, and can type details for it. The wording is in the Letter Template '
        'custom metadata; the PDF is laid out by the LetterPdf page and saved by the Save Letter PDF action.')

head = ('<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">'
        '<apiVersion>66.0</apiVersion>')
body = ''.join(els['actionCalls']) + ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description>' + ''.join(els['dynamicChoiceSets'])
body += '<environments>Default</environments>' + ''.join(els['formulas'])
body += '<interviewLabel>Screen Flow: Letter Generate {!$Flow.CurrentDateTime}</interviewLabel><label>Screen Flow: Letter Generate</label>'
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>Flow</processType>' + ''.join(els['recordLookups']) + '<runInMode>DefaultMode</runInMode>' + ''.join(els['screens'])
body += f'<start>{loc()}{conn("SetObjectName")}</start><status>Active</status>' + ''.join(els['variables']) + '</Flow>\n'
open(sys.argv[1] + '/ScreenFlowLetterGenerate.flow-meta.xml', 'w').write(head + body)
print('written')
