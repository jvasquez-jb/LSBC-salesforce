/**
 * The licensee's photo for printed licenses: the newest Photo of Applicant image that staff accepted on any of the
 * holder's Individual Applications or Cases (the Update My Photo request from My Licenses is a Case). Only accepted
 * items count, and only image files (JPG, PNG, GIF): a PDF or other file on the item is ignored.
 *
 * Used by LicensePdfController (staff printing on the Board's stock) and LicensePortalPdfController (Print my license).
 * The renewal and new licensure checklists make the same check in Subflow: Document Checklist Generate. The page shows Salesforce's own thumbnail of the
 * file (720 x 480 rendition), so a large phone photo never has to be read into memory.
 *
 * Runs without sharing: it reads only the holders' own accepted photos, for pages that have already decided the user
 * may print those licenses. A portal user can't see a photo item that staff uploaded or a Case's items otherwise.
 */
public without sharing class LicensePhoto {
    @TestVisible
    private static final Set<String> IMAGE_TYPES = new Set<String>{ 'jpg', 'jpeg', 'png', 'gif' };
    private static final String RENDITION_URL = '/sfc/servlet.shepherd/version/renditionDownload?rendition=THUMB720BY480&versionId=';

    /** Holder Id to the ContentVersion Id of their newest accepted photo; holders with none are left out. */
    public static Map<Id, Id> latestVersionIds(Set<Id> holderIds) {
        Map<Id, Id> result = new Map<Id, Id>();
        if (holderIds == null || holderIds.isEmpty()) {
            return result;
        }
        Map<Id, Id> holderOfParent = new Map<Id, Id>();
        for (IndividualApplication application : [SELECT Id, AccountId FROM IndividualApplication WHERE AccountId IN :holderIds]) {
            holderOfParent.put(application.Id, application.AccountId);
        }
        for (Case request : [SELECT Id, AccountId FROM Case WHERE AccountId IN :holderIds]) {
            holderOfParent.put(request.Id, request.AccountId);
        }
        if (holderOfParent.isEmpty()) {
            return result;
        }
        // Newest accepted first, so the first image found for each holder is the one to print.
        List<DocumentChecklistItem> items = [
            SELECT Id, ParentRecordId FROM DocumentChecklistItem
            WHERE ParentRecordId IN :holderOfParent.keySet() AND DocumentType.DeveloperName = 'PhotoOfApplicant' AND Status = 'Accepted'
            ORDER BY LastModifiedDate DESC
        ];
        if (items.isEmpty()) {
            return result;
        }
        Map<Id, Id> imageOfItem = new Map<Id, Id>();
        for (ContentDocumentLink link : [
            SELECT LinkedEntityId, ContentDocument.FileExtension, ContentDocument.LatestPublishedVersionId
            FROM ContentDocumentLink WHERE LinkedEntityId IN :new Map<Id, DocumentChecklistItem>(items).keySet()
        ]) {
            String extension = link.ContentDocument.FileExtension == null ? '' : link.ContentDocument.FileExtension.toLowerCase();
            if (IMAGE_TYPES.contains(extension)) {
                imageOfItem.put(link.LinkedEntityId, link.ContentDocument.LatestPublishedVersionId);
            }
        }
        for (DocumentChecklistItem item : items) {
            Id holderId = holderOfParent.get(item.ParentRecordId);
            if (imageOfItem.containsKey(item.Id) && !result.containsKey(holderId)) {
                result.put(holderId, imageOfItem.get(item.Id));
            }
        }
        return result;
    }

    /** The address of the photo's thumbnail, for an image on a printed page; null when there is no photo. */
    public static String imageUrl(Id versionId) {
        return versionId == null ? null : RENDITION_URL + versionId;
    }
}
