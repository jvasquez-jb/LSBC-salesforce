@isTest
private class DocumentFileCheckTest {

    private static Blob fileWith(String hidden) {
        // A JPG's first bytes, then some more so the marker lands at different alignments.
        return EncodingUtil.convertFromHex('FFD8FFE0' + EncodingUtil.convertToHex(Blob.valueOf('xx\u0001header ' + hidden + ' trailer')));
    }

    @isTest
    static void aFileThatIsNotWhatItsNameSaysIsHigh() {
        Blob pdf = Blob.valueOf('%PDF-1.7 a document');
        Assert.areEqual('High', DocumentFileCheck.assess('jpg', pdf).risk);
        Assert.areEqual('High', DocumentFileCheck.assess('png', pdf).risk);
        Assert.areEqual('Low', DocumentFileCheck.assess('pdf', pdf).risk);
        Blob png = EncodingUtil.convertFromHex('89504E470D0A1A0A0000000D49484452');
        Assert.areEqual('Low', DocumentFileCheck.assess('png', png).risk);
        Assert.isTrue(DocumentFileCheck.assess('jpg', png).review.contains('not a JPG'));
    }

    @isTest
    static void anAiTagIsHigh() {
        for (String lead : new List<String>{ '', 'a', 'ab' }) {
            DocumentFileCheck.Result r = DocumentFileCheck.assess('jpg', fileWith(lead + '<Iptc4xmpExt:DigitalSourceType>trainedAlgorithmicMedia'));
            Assert.areEqual('High', r.risk, 'Found at any alignment: ' + lead);
        }
    }

    @isTest
    static void aChanceRunOfCharactersIsNotAMarker() {
        // "YzJwY" is how c2pa reads when it starts a 3-byte group; here it sits one character later, where no marker can
        // start, so the bytes are not c2pa (a large photo hit this by chance).
        Blob data = EncodingUtil.base64Decode('AAAYzJwYQAAA');
        Assert.isFalse(data.toString().contains('c2pa'));
        Assert.areEqual('Low', DocumentFileCheck.assess('heic', data).risk);
    }

    @isTest
    static void editingSoftwareIsMedium() {
        DocumentFileCheck.Result r = DocumentFileCheck.assess('jpg', fileWith('Exif Software: Adobe Photoshop 25.0'));
        Assert.areEqual('Medium', r.risk);
        Assert.isTrue(r.review.contains('Photoshop'), r.review);
    }

    @isTest
    static void aPlainPhotoIsLowAndAMissingCameraRecordIsNoted() {
        Assert.areEqual('Low', DocumentFileCheck.assess('jpg', fileWith('Exif Make: Apple')).risk);
        DocumentFileCheck.Result r = DocumentFileCheck.assess('jpg', fileWith('no details'));
        Assert.areEqual('Low', r.risk);
        Assert.isTrue(r.review.contains('no camera details'), r.review);
    }

    @isTest
    static void theCheckRecordsItsResultOnTheItem() {
        Id personType = Schema.SObjectType.Account.getRecordTypeInfosByDeveloperName().get('PersonAccount').getRecordTypeId();
        Account acc = new Account(FirstName = 'File', LastName = 'Check', RecordTypeId = personType);
        insert acc;
        RegulatoryAuthorizationType licenseType = new RegulatoryAuthorizationType(Name = 'File Check Test License');
        insert licenseType;
        IndividualApplication app = new IndividualApplication(AccountId = acc.Id, Category = 'License', LicenseTypeId = licenseType.Id);
        insert app;
        DocumentChecklistItem item = new DocumentChecklistItem(Name = 'Identification', ParentRecordId = app.Id, Status = 'New');
        insert item;
        ContentVersion v = new ContentVersion(Title = 'id', PathOnClient = 'id.jpg', VersionData = fileWith('GIMP 2.10'),
            FirstPublishLocationId = item.Id);
        insert v;
        Id docId = [SELECT ContentDocumentId FROM ContentVersion WHERE Id = :v.Id].ContentDocumentId;

        Test.startTest();
        System.enqueueJob(new DocumentFileCheck(item.Id, docId));
        Test.stopTest();

        DocumentChecklistItem after = [SELECT AuthenticityRisk__c, AuthenticityReview__c, AuthenticityCheckedDate__c FROM DocumentChecklistItem WHERE Id = :item.Id];
        Assert.areEqual('Medium', after.AuthenticityRisk__c);
        Assert.isNotNull(after.AuthenticityCheckedDate__c);
    }
}
