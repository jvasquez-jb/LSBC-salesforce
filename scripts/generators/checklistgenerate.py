"""Writes Subflow: Document Checklist Generate (SubflowDocumentChecklistGenerate).

Builds an application's document checklist from a document checklist template (an Action Plan template, loaded by
scripts/actionplans/load_templates.py and edited by admins in Setup). Inputs are unchanged from the earlier version
that read the Application Document Requirement settings, so the forms calling it don't change.

The template is picked by its key, built from the inputs with spaces and punctuation removed; the most specific key
that a published template has wins:
  1. record type + licence type        NewEstablishmentSalon, ReciprocityTemporaryPermit
  2. record type + path + type         ReciprocityMilitaryNew (only when there is a path)
  3. record type + application type    RenewalDuplicate, ExaminationNoShow, AddressChange (Case has no record type)
  4. record type                       NewSchool, StudentRegistration
where record type is the part of varT_RecordType after the dot.

A template has the key when its Unique Name or its Name (spaces and punctuation removed) equals it, ignoring case. Only
published templates (Status Final) count. When several published templates have the same key, the newest wins. This
is how an admin changes a checklist: a published template can't be edited and the template page offers no New
Version, so the admin clones the template (the clone keeps the Name but gets a generated Unique Name), edits the
clone's items, publishes it (from then on it is used), then deactivates the old template.

Run: python3 -I scripts/generators/checklistgenerate.py force-app/main/default/flows
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xml.sax.saxutils import escape as e
import flowlib as F
from flowlib import els, REF, STR, NUM, BOOL, cond, loc, conn

F.els['recordCreates'] = []

def clean(x):
    return f'SUBSTITUTE(SUBSTITUTE(SUBSTITUTE(SUBSTITUTE({x}, " ", ""), "-", ""), "\'", ""), "/", "")'

RT = '{!varT_RecordType}'
F.formula('forT_RecordTypePart', 'String', f'IF(CONTAINS({RT}, "."), MID({RT}, FIND(".", {RT}) + 1, 80), "")',
          'The record type part of the record type input (after the dot); blank for Case.')
P = '{!forT_RecordTypePart}'
LT, PATH, TYPE = 'BLANKVALUE({!varT_LicenseTypeName}, "")', 'BLANKVALUE({!varT_ApplicationPath}, "")', 'BLANKVALUE({!varT_ApplicationType}, "")'
F.formula('forT_NameLicenseType', 'String', f'IF(LEN({LT}) = 0, "", {P} & {clean(LT)})', 'Template name: record type and licence type.')
F.formula('forT_NamePathType', 'String', f'IF(LEN({PATH}) = 0, "", {P} & {clean(PATH)} & {clean(TYPE)})',
          'Template name: record type, path and application type, when there is a path.')
F.formula('forT_NameType', 'String', f'IF(LEN({TYPE}) = 0, "", {P} & {clean(TYPE)})', 'Template name: record type and application type.')
F.formula('forT_TemplateName', 'String', 'LOWER(' + clean('{!LoopThroughTemplates.Name}') + ')',
          "The template's Name with spaces and punctuation removed, in lower case. A clone keeps the Name of the template it was cloned from.")
UN, TN = 'LOWER({!LoopThroughTemplates.UniqueName})', '{!forT_TemplateName}'
def is_key(k):
    return f'OR({UN} = LOWER({k}), {TN} = LOWER({k}))'
F.formula('forN_Rank', 'Number',
          f'IF({is_key("{!forT_NameLicenseType}")}, 1, '
          f'IF({is_key("{!forT_NamePathType}")}, 2, '
          f'IF({is_key("{!forT_NameType}")}, 3, '
          f'IF({is_key("{!forT_RecordTypePart}")}, 4, 99))))',
          'How specific this template is: 1 most specific (licence type), 4 least (record type only), 99 not a match. '
          'The Unique Name or the Name (spaces and punctuation removed) is compared, ignoring case.', scale=0)
F.formula('forB_ValueIsTrue', 'Boolean', 'LOWER(BLANKVALUE({!LoopThroughItemValues.ValueLiteral}, "")) = "true"',
          'True when the template value is true.')
F.formula('forT_ExistingToken', 'String', '";" & {!LoopThroughExistingItems.DocumentTypeId}', 'An existing item\'s document type, for the list.')
F.formula('forT_DocToken', 'String', '";" & {!varT_DocTypeId}', 'This item\'s document type, for the list.')
F.formula('forB_AlreadyOnApplication', 'Boolean', 'CONTAINS(";" & {!varT_ExistingTypeIds}, {!varT_DocTypeId})',
          'True when the application already has this document type.')
F.formula('forB_LeaveOut', 'Boolean', 'OR(AND({!varB_LeaveOutReceipt}, {!varT_DocTypeId} = {!GetPaymentReceiptType.Id}), '
          'AND(OR({!varB_PhotoOnFile}, AND({!varB_LeaveOutPhoto}, OR({!forT_RecordTypePart} = "Renewal", {!forT_RecordTypePart} = "NewLicensure"))), '
          '{!varT_DocTypeId} = {!GetPhotoType.Id}))',
          'True for the payment receipt when it is to be left out, and for the Photo of Applicant on a renewal, duplicate or new licensure '
          'checklist when the person has a photo or staff enter a paper form.')
F.formula('forB_IsSentToBoard', 'Boolean',
          'AND(NOT(ISBLANK({!varT_TemplateCategoryId})), {!varT_TemplateCategoryId} = {!GetSentToTheBoardCategory.Id})',
          'True when the template puts the item in the Sent to the Board category: the document reaches the Board by mail or from another state or company.')
F.formula('forT_CategoryId', 'String',
          'IF(OR({!forB_IsSentToBoard}, ISBLANK({!varT_TemplateCategoryId})), {!varT_LinkCategoryId}, {!varT_TemplateCategoryId})',
          'The item\'s category: the template\'s, or the document type\'s usual category when the template says Sent to the Board or gives none.')

# Pick the template
F.lookup('GetTemplates', 'Get Published Document Checklist Templates', 'ActionPlanTemplate',
         [('ActionPlanType', 'EqualTo', STR('Industries')), ('Status', 'EqualTo', STR('Final'))],
         ['Id', 'Name', 'UniqueName', 'CreatedDate'], 'LoopThroughTemplates', sort='CreatedDate')
F.loop('LoopThroughTemplates', 'Loop Through Templates', 'GetTemplates', 'IsThisTemplateMoreSpecific', 'WasATemplateFound')
F.decision('IsThisTemplateMoreSpecific', 'Is This Template as Specific or More?', [
    ('MoreSpecific', 'Yes', [cond('forN_Rank', 'LessThanOrEqualTo', REF('varN_BestRank'))], 'SetBestTemplate', 'and')], 'LoopThroughTemplates')
F.assignment('SetBestTemplate', 'Set Template to This One', [
    ('varT_TemplateId', 'Assign', REF('LoopThroughTemplates.Id')), ('varN_BestRank', 'Assign', REF('forN_Rank'))], 'LoopThroughTemplates')
F.decision('WasATemplateFound', 'Was a Template Found?', [
    ('Found', 'Yes', [cond('varT_TemplateId', 'IsNull', BOOL(False))], 'GetTemplateVersion', 'and')], None)
F.lookup('GetTemplateVersion', 'Get Published Template Version', 'ActionPlanTemplateVersion',
         [('ActionPlanTemplateId', 'EqualTo', REF('varT_TemplateId')), ('Status', 'EqualTo', STR('Final'))],
         ['Id', 'Version'], 'WasAVersionFound', first=True, sort='Version')
F.decision('WasAVersionFound', 'Was a Published Version Found?', [
    ('VersionFound', 'Yes', [cond('GetTemplateVersion', 'IsNull', BOOL(False))], 'GetTemplateItems', 'and')], None)
F.lookup('GetTemplateItems', 'Get Template Items', 'ActionPlanTemplateItem',
         [('ActionPlanTemplateVersionId', 'EqualTo', REF('GetTemplateVersion.Id')), ('ItemEntityType', 'EqualTo', STR('DocumentChecklistItem'))],
         ['Id', 'Name', 'IsRequired', 'DisplayOrder'], 'LoopThroughItemIds', sort='DisplayOrder')
F.loop('LoopThroughItemIds', 'Loop Through Template Item Ids', 'GetTemplateItems', 'AddItemId', 'GetItemValues')
F.assignment('AddItemId', 'Add Template Item Id', [('varT_ItemIds', 'Add', REF('LoopThroughItemIds.Id'))], 'LoopThroughItemIds')
F.lookup('GetItemValues', 'Get Template Item Values', 'ActionPlanTemplateItemValue',
         [('ActionPlanTemplateItemId', 'In', REF('varT_ItemIds'))],
         ['Id', 'ActionPlanTemplateItemId', 'ItemEntityFieldName', 'ValueLiteral'], 'GetExistingItems', sort=None)

# What the application already has, and reference records
F.lookup('GetExistingItems', 'Get Existing Checklist Items', 'DocumentChecklistItem',
         [('ParentRecordId', 'EqualTo', REF('varT_ApplicationId'))], ['Id', 'DocumentTypeId'], 'LoopThroughExistingItems', sort=None)
F.loop('LoopThroughExistingItems', 'Loop Through Existing Items', 'GetExistingItems', 'AddExistingTypeId', 'GetSentToTheBoardCategory')
F.assignment('AddExistingTypeId', 'Add Existing Type Id', [('varT_ExistingTypeIds', 'Add', REF('forT_ExistingToken'))], 'LoopThroughExistingItems')
F.lookup('GetSentToTheBoardCategory', 'Get Sent to the Board Category', 'DocumentCategory',
         [('DeveloperName', 'EqualTo', STR('SentToTheBoard'))], ['Id'], 'GetPaymentReceiptType', first=True, sort=None)
F.lookup('GetPaymentReceiptType', 'Get Payment Receipt Document Type', 'DocumentType',
         [('DeveloperName', 'EqualTo', STR('PaymentReceipt'))], ['Id'], 'GetCategoryLinks', first=True, sort=None)
F.lookup('GetCategoryLinks', 'Get Document Category Links', 'DocumentCategoryDocumentType',
         [('DocumentTypeId', 'IsNull', BOOL(False))], ['Id', 'DocumentTypeId', 'DocumentCategoryId'], 'GetPhotoType', sort=None)

# The photo printed on the license: renewal, duplicate and new licensure forms ask for a Photo of Applicant only when the
# person has none accepted, and only once for several applications made together (the first one's item, made in the last
# day and not returned, counts). Reciprocity, exam and student forms always ask. Staff entering a paper form can leave it out.
F.lookup('GetPhotoType', 'Get Photo of Applicant Document Type', 'DocumentType',
         [('DeveloperName', 'EqualTo', STR('PhotoOfApplicant'))], ['Id'], 'DoesThePhotoRuleApply', first=True, sort=None)
F.formula('forB_PhotoRuleApplies', 'Boolean',
          f'AND(OR({P} = "Renewal", {P} = "NewLicensure"), NOT({{!varB_LeaveOutPhoto}}), NOT(ISBLANK({{!varT_AccountId}})))',
          'True on renewal, duplicate and new licensure checklists, where the photo is asked for only when the person has none.')
F.decision('DoesThePhotoRuleApply', 'Does the Photo Rule Apply?', [
    ('PhotoRule', 'Yes', [cond('forB_PhotoRuleApplies', 'EqualTo', BOOL(True))], 'GetHolderApplications', 'and')], 'LoopThroughTemplateItems')
F.lookup('GetHolderApplications', "Get Person's Applications", 'IndividualApplication',
         [('AccountId', 'EqualTo', REF('varT_AccountId'))], ['Id', 'Status'], 'LoopThroughHolderApplications', sort=None)
F.loop('LoopThroughHolderApplications', "Loop Through Person's Applications", 'GetHolderApplications', 'AddHolderApplicationId', 'GetHolderCases')
F.assignment('AddHolderApplicationId', 'Add Application Id', [('varT_HolderRecordIds', 'Add', REF('LoopThroughHolderApplications.Id')),
             ('varN_HolderRecords', 'Add', NUM(1))], 'IsTheApplicationClosedUnapproved')
# A photo not yet reviewed counts only on an application still going: one on a Denied or Canceled application never gets
# accepted, so it must not stop the next form asking.
F.decision('IsTheApplicationClosedUnapproved', 'Is the Application Denied or Canceled?', [
    ('ClosedUnapproved', 'Yes', [cond('LoopThroughHolderApplications.Status', 'EqualTo', STR('Denied')),
                                 cond('LoopThroughHolderApplications.Status', 'EqualTo', STR('Canceled'))], 'LoopThroughHolderApplications', 'or')],
    'AddOpenApplicationId')
F.assignment('AddOpenApplicationId', 'Add Open Application Id', [('varT_OpenRecordIds', 'Add', REF('forT_OpenApplicationToken'))],
             'LoopThroughHolderApplications')
F.formula('forT_OpenApplicationToken', 'String', '";" & {!LoopThroughHolderApplications.Id}', "An application still going, for the list.")
F.lookup('GetHolderCases', "Get Person's Cases", 'Case', [('AccountId', 'EqualTo', REF('varT_AccountId'))], ['Id'], 'LoopThroughHolderCases', sort=None)
F.loop('LoopThroughHolderCases', "Loop Through Person's Cases", 'GetHolderCases', 'AddHolderCaseId', 'DoesThePersonHaveRecords')
F.assignment('AddHolderCaseId', 'Add Case Id', [('varT_HolderRecordIds', 'Add', REF('LoopThroughHolderCases.Id')),
             ('varN_HolderRecords', 'Add', NUM(1))], 'LoopThroughHolderCases')
F.decision('DoesThePersonHaveRecords', 'Does the Person Have Applications or Cases?', [
    ('HasRecords', 'Yes', [cond('varN_HolderRecords', 'GreaterThan', NUM(0))], 'GetPhotoItems', 'and')], 'LoopThroughTemplateItems')
F.lookup('GetPhotoItems', "Get Person's Photo Items", 'DocumentChecklistItem',
         [('ParentRecordId', 'In', REF('varT_HolderRecordIds')), ('DocumentTypeId', 'EqualTo', REF('GetPhotoType.Id')),
          ('Status', 'NotEqualTo', STR('Rejected'))], ['Id', 'Status', 'CreatedDate', 'ParentRecordId'], 'LoopThroughPhotoItems', sort=None)
F.formula('forB_PhotoCounts', 'Boolean', 'OR(TEXT({!LoopThroughPhotoItems.Status}) = "Accepted", AND({!LoopThroughPhotoItems.CreatedDate} >= NOW() - 1, '
          'OR(LEFT({!LoopThroughPhotoItems.ParentRecordId}, 3) = "500", CONTAINS({!varT_OpenRecordIds} & ";", ";" & {!LoopThroughPhotoItems.ParentRecordId} & ";"))))',
          'True for an accepted photo, or a photo item made in the last day that was not returned, on a Case or an application not Denied '
          'or Canceled (another application made with this one asks for it).')
F.loop('LoopThroughPhotoItems', 'Loop Through Photo Items', 'GetPhotoItems', 'DoesThisPhotoCount', 'LoopThroughTemplateItems')
F.decision('DoesThisPhotoCount', 'Does This Photo Count?', [
    ('Counts', 'Yes', [cond('forB_PhotoCounts', 'EqualTo', BOOL(True))], 'SetLeaveOutPhoto', 'and')], 'LoopThroughPhotoItems')
F.assignment('SetLeaveOutPhoto', 'Set Leave Out Photo to True', [('varB_PhotoOnFile', 'Assign', BOOL(True))], 'LoopThroughPhotoItems')

# One checklist item per template item
F.loop('LoopThroughTemplateItems', 'Loop Through Template Items', 'GetTemplateItems', 'SetItemDefaults', 'AreThereItemsToCreate')
F.assignment('SetItemDefaults', 'Set Item Defaults from Template Item', [
    ('varT_DocTypeId', 'Assign', STR('')), ('varT_TemplateCategoryId', 'Assign', STR('')), ('varT_LinkCategoryId', 'Assign', STR('')),
    ('varT_Instruction', 'Assign', STR('')), ('varT_AcceptedTypes', 'Assign', STR('')), ('varT_DocLabel', 'Assign', REF('LoopThroughTemplateItems.Name')),
    ('varB_Required', 'Assign', REF('LoopThroughTemplateItems.IsRequired'))], 'LoopThroughItemValues')
F.loop('LoopThroughItemValues', 'Loop Through Template Item Values', 'GetItemValues', 'WhichFieldDoesThisValueSet', 'IsTheItemNew')

def on_item(field):
    return [cond('LoopThroughItemValues.ActionPlanTemplateItemId', 'EqualTo', REF('LoopThroughTemplateItems.Id')),
            cond('LoopThroughItemValues.ItemEntityFieldName', 'EqualTo', STR(f'DocumentChecklistItem.{field}'))]

F.decision('WhichFieldDoesThisValueSet', 'Which Field Does This Value Set?', [
    ('DocumentType', 'Document Type', on_item('DocumentTypeId'), 'SetDocumentType', 'and'),
    ('Category', 'Category', on_item('DocumentCategoryId'), 'SetTemplateCategory', 'and'),
    ('Instruction', 'Instruction', on_item('Instruction'), 'SetInstruction', 'and'),
    ('ItemName', 'Name', on_item('Name'), 'SetName', 'and'),
    ('Required', 'Required', on_item('IsRequired'), 'SetRequired', 'and'),
    ('AcceptedTypes', 'Accepted Types', on_item('Comments'), 'SetAcceptedTypes', 'and')], 'LoopThroughItemValues', 'Another Item or Field')
F.assignment('SetDocumentType', 'Set Document Type', [('varT_DocTypeId', 'Assign', REF('LoopThroughItemValues.ValueLiteral'))], 'LoopThroughItemValues')
F.assignment('SetTemplateCategory', 'Set Template Category', [('varT_TemplateCategoryId', 'Assign', REF('LoopThroughItemValues.ValueLiteral'))], 'LoopThroughItemValues')
F.assignment('SetInstruction', 'Set Instruction', [('varT_Instruction', 'Assign', REF('LoopThroughItemValues.ValueLiteral'))], 'LoopThroughItemValues')
F.assignment('SetName', 'Set Name', [('varT_DocLabel', 'Assign', REF('LoopThroughItemValues.ValueLiteral'))], 'LoopThroughItemValues')
# A template item's Comments value is the list of document kinds its upload box offers (Identification Document Type
# values separated by semicolons). It goes into Accepted Identification Types, never into the item's own Comments,
# which staff use for review notes. Template items can only set standard checklist item fields, hence Comments.
F.assignment('SetAcceptedTypes', 'Set Accepted Identification Types', [('varT_AcceptedTypes', 'Assign', REF('LoopThroughItemValues.ValueLiteral'))], 'LoopThroughItemValues')
F.assignment('SetRequired', 'Set Required', [('varB_Required', 'Assign', REF('forB_ValueIsTrue'))], 'LoopThroughItemValues')

F.decision('IsTheItemNew', 'Is the Item New?', [
    ('New', 'Yes', [cond('varT_DocTypeId', 'IsNull', BOOL(False)), cond('forB_AlreadyOnApplication', 'EqualTo', BOOL(False)),
                    cond('forB_LeaveOut', 'EqualTo', BOOL(False))], 'LoopThroughCategoryLinks', 'and')], 'LoopThroughTemplateItems')
F.loop('LoopThroughCategoryLinks', 'Loop Through Category Links', 'GetCategoryLinks', 'IsThisTheItemsCategory', 'SetChecklistItem')
F.decision('IsThisTheItemsCategory', "Is This the Document Type's Category?", [
    ('CategoryMatch', 'Yes', [cond('LoopThroughCategoryLinks.DocumentTypeId', 'EqualTo', REF('varT_DocTypeId'))], 'SetLinkCategory', 'and')],
    'LoopThroughCategoryLinks')
F.assignment('SetLinkCategory', "Set Document Type's Category", [('varT_LinkCategoryId', 'Assign', REF('LoopThroughCategoryLinks.DocumentCategoryId'))],
             'LoopThroughCategoryLinks')
F.assignment('SetChecklistItem', 'Set Checklist Item', [
    ('varR_Item.Name', 'Assign', REF('varT_DocLabel')), ('varR_Item.ParentRecordId', 'Assign', REF('varT_ApplicationId')),
    ('varR_Item.AccountId', 'Assign', REF('varT_AccountId')), ('varR_Item.DocumentTypeId', 'Assign', REF('varT_DocTypeId')),
    ('varR_Item.IsRequired', 'Assign', REF('varB_Required')), ('varR_Item.Instruction', 'Assign', REF('varT_Instruction')),
    ('varR_Item.IsSentToBoard__c', 'Assign', REF('forB_IsSentToBoard')), ('varR_Item.Status', 'Assign', STR('New')),
    ('varR_Item.AcceptedIdentificationTypes__c', 'Assign', REF('varT_AcceptedTypes')),
    ('varR_Item.DocumentCategoryId', 'Assign', REF('forT_CategoryId')), ('varR_Items', 'Add', REF('varR_Item')),
    ('varT_ExistingTypeIds', 'Add', REF('forT_DocToken')), ('varN_ItemsCreated', 'Add', NUM(1))], 'LoopThroughTemplateItems')
F.decision('AreThereItemsToCreate', 'Are There Items to Create?', [
    ('Items', 'Yes', [cond('varN_ItemsCreated', 'GreaterThan', NUM(0))], 'CreateChecklistItems', 'and')], None)
F.create_many('CreateChecklistItems', 'Create Checklist Items', 'varR_Items', None, None)

# Variables
F.var('varT_ApplicationId', 'String', 'The Individual Application, Business License Application, Case or draft (Preliminary Application Reference).', inp=True)
F.var('varT_AccountId', 'String', "The applicant's account, stamped on each item.", inp=True)
F.var('varT_RecordType', 'String', 'Object and record type, for example IndividualApplication.Reciprocity; Case for a Case.', inp=True)
F.var('varT_LicenseTypeName', 'String', 'The license type name, for example Threading Permit.', inp=True)
F.var('varT_ApplicationPath', 'String', 'Regular, Military, International, Welcome Home Act or Previously Enrolled; blank when there is no path.', inp=True)
F.var('varT_ApplicationType', 'String', 'New, Renewal, Duplicate, Affidavit, Retake, an exam or student form type, or Address Change.', inp=True)
F.var('varB_LeaveOutReceipt', 'Boolean',
      'True to leave out the payment receipt: when staff enter a paper application (they record the payment with Record Payment), '
      'on all but the first application of a renewal form, which shares one receipt, and on drafts whose receipt is added on the application.',
      inp=True, default=BOOL(False))
F.var('varB_LeaveOutPhoto', 'Boolean', 'True to leave out the Photo of Applicant on a renewal, duplicate or new licensure checklist: staff '
      'entering a paper form. The person can add a photo later from My Licenses (Update My Photo).', inp=True, default=BOOL(False))
F.var('varB_PhotoOnFile', 'Boolean', 'True when the person has an accepted photo, or a photo item made in the last day that was not returned.', default=BOOL(False))
F.var('varT_HolderRecordIds', 'String', "The Ids of the person's applications and Cases, where their photos are.", coll=True)
F.var('varT_OpenRecordIds', 'String', "The person's applications not Denied or Canceled, each Id preceded by a semicolon.")
F.var('varN_HolderRecords', 'Number', "How many applications and Cases the person has.", default=NUM(0), scale=0)
F.var('varT_TemplateId', 'String', 'The template that applies.')
F.var('varN_BestRank', 'Number', 'How specific the template picked so far is (lower is more specific). Templates are read oldest first, so of two equally specific templates the newer is kept.', default=NUM(9), scale=0)
F.var('varT_ItemIds', 'String', "The template's item Ids.", coll=True)
F.var('varT_ExistingTypeIds', 'String', 'Document type Ids already on the application, each preceded by a semicolon.')
F.var('varT_DocTypeId', 'String', "The document type of the item being added.")
F.var('varT_DocLabel', 'String', "The name of the item being added.")
F.var('varT_Instruction', 'String', "The instruction of the item being added.")
F.var('varT_AcceptedTypes', 'String', "The kinds of document the item being added offers (from the template item's Comments value).")
F.var('varB_Required', 'Boolean', 'Whether the item being added is required.', default=BOOL(False))
F.var('varT_TemplateCategoryId', 'String', "The category the template gives the item.")
F.var('varT_LinkCategoryId', 'String', "The document type's usual category.")
F.var('varR_Item', 'SObject', 'The item being added.', obj='DocumentChecklistItem')
F.var('varR_Items', 'SObject', 'The items to create.', coll=True, obj='DocumentChecklistItem')
els['variables'].append('<variables><name>varN_ItemsCreated</name><description>How many checklist items were added.</description><dataType>Number</dataType>'
                        '<isCollection>false</isCollection><isInput>false</isInput><isOutput>true</isOutput><scale>0</scale>'
                        '<value><numberValue>0</numberValue></value></variables>')

# Latest published version first
els['recordLookups'] = [x.replace('<sortField>Version</sortField><sortOrder>Asc</sortOrder>', '<sortField>Version</sortField><sortOrder>Desc</sortOrder>')
                        for x in els['recordLookups']]

desc = ("Creates an application's document checklist from its document checklist template (Setup, Action Plan Templates): one "
        "Document Checklist Item per template item in the latest published version, with the item's name, document type, "
        "instruction and whether it is required. The template is the published one whose Unique Name or Name matches the record "
        "type with the licence type, path and application type, the most specific first, and the newest of equals, so a "
        "published clone replaces the template it was cloned from (see the admin guide). An item the template puts in "
        "the Sent to the Board category is ticked Sent to the Board and filed under its document type's usual category. "
        "The payment receipt is left out when asked. On renewal, duplicate and new licensure checklists the Photo of Applicant is left out when the person already has an accepted photo, when another application made with this one asks for it, or when staff enter a paper form. Items already on the application are not added twice, so it is safe "
        "to run again after an answer changes. Runs in system context to read the templates and document types.")
label = 'Subflow: Document Checklist Generate'
head = '<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata"><apiVersion>66.0</apiVersion>'
body = ''.join(els['assignments']) + ''.join(els['decisions']) + f'<description>{e(desc)}</description><environments>Default</environments>' + ''.join(els['formulas'])
body += f'<interviewLabel>{label} {{!$Flow.CurrentDateTime}}</interviewLabel><label>{label}</label>' + ''.join(els['loops'])
for k, v in [('BuilderType', 'LightningFlowBuilder'), ('CanvasMode', 'AUTO_LAYOUT_CANVAS'), ('OriginBuilderType', 'LightningFlowBuilder')]:
    body += f'<processMetadataValues><name>{k}</name><value><stringValue>{v}</stringValue></value></processMetadataValues>'
body += '<processType>AutoLaunchedFlow</processType>' + ''.join(els['recordCreates']) + ''.join(els['recordLookups'])
body += f'<runInMode>SystemModeWithoutSharing</runInMode><start>{loc()}{conn("GetTemplates")}</start><status>Active</status>'
body += ''.join(els['variables']) + '</Flow>\n'
open(sys.argv[1] + '/SubflowDocumentChecklistGenerate.flow-meta.xml', 'w').write(head + body)
print('written')
