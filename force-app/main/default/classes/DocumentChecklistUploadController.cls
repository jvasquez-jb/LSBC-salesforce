/**
 * Data and file actions for the Document Checklist Upload screen component: an application's checklist items with
 * their category and files, plus adding a file slot and removing a file.
 *
 * Salesforce allows one file per checklist item. A row on the screen can still hold several files: each extra file
 * sits on its own extra item (same name, document type and category, optional), whose Primary Checklist Item holds the
 * original item's Id. The screen shows extra items inside the original item's row, and when staff accept or return the
 * original item, Record-Trigger: Document Checklist Item After Save gives its extra items the same status.
 *
 * Who may remove a file (only while the item is New, Pending or Returned): a portal user only a file they uploaded;
 * staff any file. A file is deleted when the person removes their own upload. It is kept on the application instead
 * when staff remove someone else's file or when the item was returned (the Board keeps what it returned).
 *
 * Reads run with sharing, so a portal user only reaches their own application's items. File names are read without
 * sharing so files staff uploaded are counted too. The calling flow sets uploaded items to Pending and decides whether
 * anything required is still missing.
 */
public with sharing class DocumentChecklistUploadController {

    private static final Set<String> OPEN_STATUSES = new Set<String>{ 'New', 'Pending', 'Rejected' };

    // The Identification rows: each file is one form of identification. Every upload box on the row (the original item
    // and each extra item) asks which one before it opens, and the choice is saved on that item, so each item says what
    // its file is. The same form may be chosen for several files (the front and back of a card). Only a student's
    // identification offers a birth certificate.
    private static final String ADULT_ID = 'IdentificationDocument';
    private static final String STUDENT_ID = 'StudentIdentificationDocument';
    private static final String BIRTH_CERTIFICATE = 'BirthCertificate';
    // A student's identification must prove their age: at least one file other than the Social Security card, which
    // shows no date of birth (Jonathan, 30 Nov 2026). Checked when the applicant clicks Next, so the card can come first.
    private static final String SOCIAL_SECURITY_CARD = 'SocialSecurityCard';

    public class Choice {
        @AuraEnabled public String label;
        @AuraEnabled public String value;
        Choice(String label, String value) { this.label = label; this.value = value; }
    }

    public class FileInfo {
        @AuraEnabled public Id contentDocumentId;
        @AuraEnabled public String name;
        @AuraEnabled public Boolean canRemove = false;
    }

    public class Item {
        @AuraEnabled public Id id;
        @AuraEnabled public String name;
        @AuraEnabled public String instruction;
        @AuraEnabled public Boolean isRequired;
        @AuraEnabled public String status;
        @AuraEnabled public String comments;
        @AuraEnabled public String category;
        @AuraEnabled public Boolean isSentToBoard;
        // Blank on an original item; on an extra item, the Id of the original item whose row it belongs to.
        @AuraEnabled public Id primaryItemId;
        @AuraEnabled public List<String> fileNames = new List<String>();
        @AuraEnabled public List<FileInfo> files = new List<FileInfo>();
        // True on an original item that holds a file and is still open: the row offers Add another file.
        @AuraEnabled public Boolean canAddFile = false;
        // True when the item holds a file staff haven't seen: any file on a New item, or on a returned item a file added
        // after it was returned (the returned file stays on the item until the applicant replaces it).
        @AuraEnabled public Boolean hasNewFile = false;
        // On an Identification item (original or extra): the forms of identification offered, and the one its file is
        // (blank until chosen). Empty on other rows.
        @AuraEnabled public List<Choice> identificationChoices = new List<Choice>();
        @AuraEnabled public String identificationType;
        // On an Identification row's original item: why the applicant can't continue yet (a file whose form isn't
        // chosen, or a student's files that don't show the date of birth). Blank when the row is fine.
        @AuraEnabled public String identificationProblem;
        // The file types this row's upload box takes, when narrower than the upload limit (a photo: image files only, so
        // it can print on the license), and the line saying so. Blank for every other row.
        @AuraEnabled public String fileTypes;
        @AuraEnabled public String fileTypesNote;
    }

    // Photo of Applicant: the license prints only an image, so the upload box takes only these (and the server refuses
    // anything else). A phone's HEIC photo is turned into a JPG by the phone when the box asks for images.
    private static final String PHOTO_TYPE = 'PhotoOfApplicant';
    private static final Set<String> PHOTO_FILE_TYPES = new Set<String>{ 'jpg', 'jpeg', 'png' };

    /**
     * @param applicationId the Individual Application or Business License Application
     * @param includeCategories comma-separated category developer names to show; blank shows all
     * @param excludeCategories comma-separated category developer names to leave out
     */
    @AuraEnabled
    public static List<Item> getItems(Id applicationId, String includeCategories, String excludeCategories) {
        Set<String> include = toSet(includeCategories);
        Set<String> exclude = toSet(excludeCategories);
        Map<Id, Item> items = new Map<Id, Item>();
        Map<Id, Datetime> changed = new Map<Id, Datetime>();
        Map<Id, String> documentTypes = new Map<Id, String>();
        for (DocumentChecklistItem d : [
                SELECT Id, Name, Instruction, IsRequired, Status, Comments, IsSentToBoard__c, PrimaryChecklistItem__c,
                       LastModifiedDate, DocumentCategory.DeveloperName, DocumentCategory.MasterLabel,
                       DocumentType.DeveloperName, IdentificationDocumentType__c, AcceptedIdentificationTypes__c
                FROM DocumentChecklistItem
                WHERE ParentRecordId = :applicationId
                ORDER BY CreatedDate, Name]) {
            String cat = d.DocumentCategory?.DeveloperName;
            if (!include.isEmpty() && !include.contains(cat)) continue;
            if (cat != null && exclude.contains(cat)) continue;
            Item i = new Item();
            i.id = d.Id;
            i.name = d.Name;
            i.instruction = d.Instruction;
            i.isRequired = d.IsRequired;
            i.status = d.Status;
            i.comments = d.Comments;
            i.isSentToBoard = d.IsSentToBoard__c;
            i.primaryItemId = toId(d.PrimaryChecklistItem__c);
            i.category = d.DocumentCategory?.MasterLabel == null ? System.Label.PortalUploadOtherDocuments : d.DocumentCategory.MasterLabel;
            i.identificationChoices = identificationChoices(d.DocumentType?.DeveloperName, d.AcceptedIdentificationTypes__c);
            // One form per file. An item saved before that with several forms shows none, so the applicant picks one.
            if (!i.identificationChoices.isEmpty() && String.isNotBlank(d.IdentificationDocumentType__c)
                    && !d.IdentificationDocumentType__c.contains(';')) {
                i.identificationType = d.IdentificationDocumentType__c;
            }
            if (d.DocumentType?.DeveloperName == PHOTO_TYPE) {
                i.fileTypes = String.join(new List<String>(PHOTO_FILE_TYPES), ',');
                i.fileTypesNote = System.Label.PortalPhotoUpdateFileTypes;
            }
            documentTypes.put(d.Id, d.DocumentType?.DeveloperName);
            items.put(i.id, i);
            changed.put(i.id, d.LastModifiedDate);
        }
        if (!items.isEmpty()) {
            Boolean staff = isStaff();
            Id me = UserInfo.getUserId();
            for (ContentDocumentLink l : new FileAccess().linksFor(items.keySet())) {
                Item i = items.get(l.LinkedEntityId);
                String ext = l.ContentDocument.FileExtension;
                FileInfo f = new FileInfo();
                f.contentDocumentId = l.ContentDocumentId;
                f.name = l.ContentDocument.Title + (String.isBlank(ext) ? '' : '.' + ext);
                f.canRemove = OPEN_STATUSES.contains(i.status) && (staff || l.ContentDocument.OwnerId == me);
                i.files.add(f);
                i.fileNames.add(f.name);
                if (i.status == 'New' || (i.status == 'Rejected' && l.ContentDocument.CreatedDate > changed.get(i.id))) {
                    i.hasNewFile = true;
                }
            }
            for (Item i : items.values()) {
                i.canAddFile = i.primaryItemId == null && !i.files.isEmpty() && OPEN_STATUSES.contains(i.status);
            }
            setIdentificationProblems(items, documentTypes);
        }
        return items.values();
    }

    // Checks each Identification row (its original item and the extra items in it): every file needs its form of
    // identification, and a student's files must include one that shows the date of birth. Accepted rows are left alone.
    private static void setIdentificationProblems(Map<Id, Item> items, Map<Id, String> documentTypes) {
        Map<Id, List<Item>> rows = new Map<Id, List<Item>>();
        for (Item i : items.values()) {
            if (i.identificationChoices.isEmpty()) continue;
            Id rowId = i.primaryItemId != null && items.containsKey(i.primaryItemId) ? i.primaryItemId : i.id;
            if (!rows.containsKey(rowId)) rows.put(rowId, new List<Item>());
            rows.get(rowId).add(i);
        }
        for (Id rowId : rows.keySet()) {
            Item row = items.get(rowId);
            if (row.status == 'Accepted') continue;
            List<String> forms = new List<String>();
            Boolean unchosen = false;
            for (Item i : rows.get(rowId)) {
                if (i.files.isEmpty()) continue;
                if (String.isBlank(i.identificationType)) unchosen = true;
                else forms.add(i.identificationType);
            }
            if (unchosen) {
                row.identificationProblem = System.Label.PortalUploadChooseEachType.replace('{0}', row.name);
            } else if (documentTypes.get(rowId) == STUDENT_ID && !forms.isEmpty() && !showsDateOfBirth(forms)) {
                row.identificationProblem = System.Label.PortalUploadNeedsBirthDateFile.replace('{0}', row.name);
            }
        }
    }

    /**
     * Gives a row room for one more file: returns an empty extra item for the original item, reusing one left empty
     * earlier, or creating it.
     * @param itemId the row's original item (an extra item's Id is resolved to its original item)
     */
    @AuraEnabled
    public static Id addFileSlot(Id itemId) {
        DocumentChecklistItem primary = visibleItem(itemId);
        if (primary.PrimaryChecklistItem__c != null) primary = visibleItem(toId(primary.PrimaryChecklistItem__c));
        if (!OPEN_STATUSES.contains(primary.Status)) {
            throw error(System.Label.PortalUploadAcceptedNoMoreFiles);
        }
        FileAccess files = new FileAccess();
        List<DocumentChecklistItem> emptyExtras = files.emptyExtras(primary.Id);
        if (!emptyExtras.isEmpty()) return emptyExtras[0].Id;
        DocumentChecklistItem extra = new DocumentChecklistItem(
            Name = primary.Name,
            ParentRecordId = primary.ParentRecordId,
            DocumentTypeId = primary.DocumentTypeId,
            DocumentCategoryId = primary.DocumentCategoryId,
            Instruction = primary.Instruction,
            IsSentToBoard__c = primary.IsSentToBoard__c,
            AcceptedIdentificationTypes__c = primary.AcceptedIdentificationTypes__c,
            IsRequired = false,
            Status = 'New',
            PrimaryChecklistItem__c = primary.Id);
        files.insertItem(extra);
        return extra.Id;
    }

    /**
     * Takes a file off a checklist item. With no file given, removes an empty extra item (an unused file slot).
     * After the removal: an empty extra item is deleted; an original item left empty takes the first file of its extra
     * items (unless it was returned, when the applicant is replacing the files); an original item left empty and
     * Pending goes back to New so its upload box comes back.
     */
    @AuraEnabled
    public static void removeFile(Id itemId, Id contentDocumentId) {
        DocumentChecklistItem item = visibleItem(itemId);
        FileAccess files = new FileAccess();
        try {
            if (contentDocumentId == null) {
                if (item.PrimaryChecklistItem__c != null && files.linksFor(new Set<Id>{ item.Id }).isEmpty()) {
                    files.deleteItem(item);
                }
                return;
            }
            if (!OPEN_STATUSES.contains(item.Status)) {
                throw error(System.Label.PortalUploadAcceptedCannotRemove);
            }
            ContentDocumentLink link = files.link(item.Id, contentDocumentId);
            if (link == null) throw error(System.Label.PortalUploadFileGone);
            Id me = UserInfo.getUserId();
            Boolean own = link.ContentDocument.OwnerId == me;
            if (!own && !isStaff()) throw error(System.Label.PortalUploadOnlyOwnFiles);

            Boolean keepCopy = !own || item.Status == 'Rejected';
            if (keepCopy) files.linkTo(contentDocumentId, item.ParentRecordId, link);
            files.deleteLink(link);
            if (!keepCopy) files.deleteDocument(contentDocumentId);

            if (!files.linksFor(new Set<Id>{ item.Id }).isEmpty()) return;
            if (item.PrimaryChecklistItem__c != null) {
                files.deleteItem(item);
                return;
            }
            if (item.Status != 'Rejected' && files.promoteExtraFile(item)) return;
            if (item.Status == 'Pending') files.setStatus(item, 'New');
        } catch (AuraHandledException e) {
            throw e;
        } catch (Exception e) {
            throw error(System.Label.PortalUploadRemoveFailed);
        }
    }

    /**
     * Checks a file just uploaded to a checklist item against the upload limit: the file types in custom label
     * DocumentUploadAllowedTypes and the size in DocumentUploadMaxMegabytes (the screen states both through
     * DocumentUploadFileLimit). A file that breaks the limit is deleted and the person is told why, so it never counts
     * as uploaded. The file picker already offers only the allowed types; this catches anything that gets past it.
     * Returns the message for the person when the file was deleted, or null when it is kept. The message is returned,
     * not thrown: an error would roll back the delete and leave the file on the item.
     */
    @AuraEnabled
    public static String checkUploadedFile(Id itemId, Id contentDocumentId) {
        DocumentChecklistItem item = visibleItem(itemId);
        FileAccess files = new FileAccess();
        ContentDocumentLink link = files.link(item.Id, contentDocumentId);
        if (link == null) return null;
        ContentDocument doc = [SELECT Id, Title, FileExtension, ContentSize FROM ContentDocument WHERE Id = :contentDocumentId];
        String problem = uploadProblem(doc.FileExtension, doc.ContentSize, item.DocumentType?.DeveloperName);
        if (problem == null) {
            // The file details check reads the file in the background and records what it finds for staff.
            System.enqueueJob(new DocumentFileCheck(item.Id, contentDocumentId));
            return null;
        }
        files.deleteLink(link);
        files.deleteDocument(contentDocumentId);
        String refused = System.Label.PortalUploadFileRefused.replace('{0}', doc.Title).replace('{1}', problem);
        // A photo row states its own types (JPG or PNG), so the general list would contradict it.
        return problem == System.Label.PortalPhotoUpdateFileTypes ? refused : refused + ' ' + System.Label.DocumentUploadFileLimit;
    }

    /**
     * Saves which form of identification a file on an Identification row is (the original item or an extra item). Chosen
     * before the upload box opens, and changeable beside the file until the Board accepts the document.
     */
    @AuraEnabled
    public static void setIdentificationType(Id itemId, String identificationType) {
        DocumentChecklistItem item = visibleItem(itemId);
        List<Choice> offered = identificationChoices(item.DocumentType?.DeveloperName, item.AcceptedIdentificationTypes__c);
        if (offered.isEmpty()) throw error(System.Label.PortalUploadNoIdentificationAsked);
        if (!OPEN_STATUSES.contains(item.Status)) throw error(System.Label.PortalUploadAcceptedCannotChange);
        if (String.isBlank(identificationType)) throw error(System.Label.PortalUploadChooseType);
        Boolean allowed = false;
        for (Choice c : offered) if (c.value == identificationType) allowed = true;
        if (!allowed) throw error(System.Label.PortalUploadTypeNotAccepted);
        new FileAccess().saveIdentificationType(item, identificationType);
    }

    private static Boolean showsDateOfBirth(List<String> chosen) {
        for (String t : chosen) if (t != SOCIAL_SECURITY_CARD) return true;
        return false;
    }

    // The kinds of document an upload box asks the applicant to choose from, in the value set's order; empty when the item
    // asks for no choice. The form's checklist template sets the list on the item (Accepted Identification Types, a
    // semicolon list of Identification Document Type values), so an admin changes it without code: proof of address, the
    // affidavit's certifications, NIC results, proof of a name change, or a narrower list of IDs. Without a list, an
    // Identification row offers every identification type (Birth Certificate only on a student's).
    @TestVisible
    private static List<Choice> identificationChoices(String documentType, String accepted) {
        List<Choice> choices = new List<Choice>();
        Set<String> allowed = new Set<String>();
        if (String.isNotBlank(accepted)) {
            for (String v : accepted.split(';')) if (String.isNotBlank(v)) allowed.add(v.trim());
        }
        if (allowed.isEmpty() && documentType != ADULT_ID && documentType != STUDENT_ID) return choices;
        for (Schema.PicklistEntry e : DocumentChecklistItem.IdentificationDocumentType__c.getDescribe().getPicklistValues()) {
            if (!e.isActive()) continue;
            if (!allowed.isEmpty()) {
                if (allowed.contains(e.getValue())) choices.add(new Choice(e.getLabel(), e.getValue()));
                continue;
            }
            if (!IDENTIFICATION_TYPES.contains(e.getValue())) continue;
            if (e.getValue() == BIRTH_CERTIFICATE && documentType != STUDENT_ID) continue;
            choices.add(new Choice(e.getLabel(), e.getValue()));
        }
        return choices;
    }

    // The forms of identification an Identification row offers when its template sets no list.
    private static final Set<String> IDENTIFICATION_TYPES = new Set<String>{
        'DriversLicenseOrStateId', 'Passport', SOCIAL_SECURITY_CARD, 'MilitaryId', BIRTH_CERTIFICATE };

    // Why a file breaks the upload limit, or null when it is within it.
    @TestVisible
    private static String uploadProblem(String extension, Integer sizeInBytes, String documentType) {
        String ext = extension == null ? '' : extension.toLowerCase();
        if (documentType == PHOTO_TYPE && !PHOTO_FILE_TYPES.contains(ext)) return System.Label.PortalPhotoUpdateFileTypes;
        return uploadProblem(extension, sizeInBytes);
    }

    @TestVisible
    private static String uploadProblem(String extension, Integer sizeInBytes) {
        Set<String> allowed = new Set<String>();
        for (String t : System.Label.DocumentUploadAllowedTypes.split(',')) allowed.add(t.trim().toLowerCase());
        String ext = extension == null ? '' : extension.toLowerCase();
        if (!allowed.contains(ext)) return System.Label.PortalUploadFileTypeRefused;
        Decimal maxBytes = Decimal.valueOf(System.Label.DocumentUploadMaxMegabytes.trim()) * 1024 * 1024;
        if (sizeInBytes != null && sizeInBytes > maxBytes) return System.Label.PortalUploadFileTooLarge;
        return null;
    }

    // The item, read with sharing: a user who can't see it gets an error, never another user's item.
    private static DocumentChecklistItem visibleItem(Id itemId) {
        List<DocumentChecklistItem> found = [
            SELECT Id, Name, ParentRecordId, DocumentTypeId, DocumentType.DeveloperName, DocumentCategoryId, Instruction,
                   IsSentToBoard__c, Status, PrimaryChecklistItem__c, AcceptedIdentificationTypes__c
            FROM DocumentChecklistItem WHERE Id = :itemId];
        if (found.isEmpty()) throw error(System.Label.PortalUploadDocumentNotFound);
        return found[0];
    }

    // Lets a test act as a portal user without creating one.
    @TestVisible private static Boolean actAsPortalUser = false;

    // Staff are internal users; portal users have a contact.
    private static Boolean isStaff() {
        return !actAsPortalUser && UserInfo.getUserType() == 'Standard';
    }

    private static AuraHandledException error(String message) {
        AuraHandledException e = new AuraHandledException(message);
        e.setMessage(message);
        return e;
    }

    private static Id toId(String value) {
        return String.isBlank(value) ? null : Id.valueOf(value);
    }

    /**
     * File links and item changes, without sharing. Every caller first reads the item with sharing (visibleItem), so
     * this only reaches items the user can see. A portal user can't see a file staff uploaded, and can't always create
     * or delete checklist items or file links directly.
     */
    private without sharing class FileAccess {
        List<ContentDocumentLink> linksFor(Set<Id> itemIds) {
            return [SELECT Id, LinkedEntityId, ContentDocumentId, ContentDocument.Title, ContentDocument.FileExtension,
                           ContentDocument.OwnerId, ContentDocument.CreatedDate, ShareType, Visibility
                    FROM ContentDocumentLink WHERE LinkedEntityId IN :itemIds
                    ORDER BY ContentDocument.CreatedDate];
        }

        ContentDocumentLink link(Id itemId, Id contentDocumentId) {
            List<ContentDocumentLink> found = [
                SELECT Id, LinkedEntityId, ContentDocumentId, ContentDocument.OwnerId, ShareType, Visibility
                FROM ContentDocumentLink WHERE LinkedEntityId = :itemId AND ContentDocumentId = :contentDocumentId];
            return found.isEmpty() ? null : found[0];
        }

        List<DocumentChecklistItem> emptyExtras(Id primaryId) {
            List<DocumentChecklistItem> out = new List<DocumentChecklistItem>();
            Map<Id, DocumentChecklistItem> extras = new Map<Id, DocumentChecklistItem>([
                SELECT Id FROM DocumentChecklistItem
                WHERE PrimaryChecklistItem__c = :primaryId AND Status = 'New' ORDER BY CreatedDate]);
            if (extras.isEmpty()) return out;
            Set<Id> filled = new Set<Id>();
            for (ContentDocumentLink l : linksFor(extras.keySet())) filled.add(l.LinkedEntityId);
            for (DocumentChecklistItem d : extras.values()) if (!filled.contains(d.Id)) out.add(d);
            return out;
        }

        // Puts a copy of the file on another record (the application), unless it is already there.
        void linkTo(Id contentDocumentId, Id recordId, ContentDocumentLink source) {
            if (![SELECT Id FROM ContentDocumentLink WHERE LinkedEntityId = :recordId AND ContentDocumentId = :contentDocumentId].isEmpty()) return;
            insert new ContentDocumentLink(ContentDocumentId = contentDocumentId, LinkedEntityId = recordId,
                                           ShareType = source.ShareType, Visibility = source.Visibility);
        }

        void deleteLink(ContentDocumentLink link) {
            delete new ContentDocumentLink(Id = link.Id);
        }

        void saveIdentificationType(DocumentChecklistItem item, String identificationType) {
            update new DocumentChecklistItem(Id = item.Id, IdentificationDocumentType__c = identificationType);
        }

        void deleteDocument(Id contentDocumentId) {
            delete new ContentDocument(Id = contentDocumentId);
        }

        void insertItem(DocumentChecklistItem item) {
            insert item;
        }

        void deleteItem(DocumentChecklistItem item) {
            delete new DocumentChecklistItem(Id = item.Id);
        }

        void setStatus(DocumentChecklistItem item, String status) {
            update new DocumentChecklistItem(Id = item.Id, Status = status);
        }

        // Moves the first file of the original item's extra items onto it, with the form of identification chosen for
        // it, and deletes that extra item, so the original (possibly required) item still holds a file. False when no
        // extra item has a file.
        Boolean promoteExtraFile(DocumentChecklistItem primary) {
            Map<Id, DocumentChecklistItem> extras = new Map<Id, DocumentChecklistItem>(
                [SELECT Id, IdentificationDocumentType__c FROM DocumentChecklistItem WHERE PrimaryChecklistItem__c = :primary.Id]);
            if (extras.isEmpty()) return false;
            List<ContentDocumentLink> links = linksFor(extras.keySet());
            if (links.isEmpty()) return false;
            ContentDocumentLink first = links[0];
            delete new ContentDocumentLink(Id = first.Id);
            insert new ContentDocumentLink(ContentDocumentId = first.ContentDocumentId, LinkedEntityId = primary.Id,
                                           ShareType = first.ShareType, Visibility = first.Visibility);
            update new DocumentChecklistItem(Id = primary.Id,
                IdentificationDocumentType__c = extras.get(first.LinkedEntityId).IdentificationDocumentType__c);
            delete new DocumentChecklistItem(Id = first.LinkedEntityId);
            return true;
        }
    }

    private static Set<String> toSet(String csv) {
        Set<String> out = new Set<String>();
        if (String.isBlank(csv)) return out;
        for (String s : csv.split(',')) if (String.isNotBlank(s)) out.add(s.trim());
        return out;
    }
}
