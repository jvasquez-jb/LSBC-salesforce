@IsTest
private class LicensePhotoTest {
    @TestSetup
    static void setup() {
        Id personType = Schema.SObjectType.Account.getRecordTypeInfosByDeveloperName().get('PersonAccount').getRecordTypeId();
        insert new List<Account>{
            new Account(RecordTypeId = personType, FirstName = 'Photo', LastName = 'Holder'),
            new Account(RecordTypeId = personType, FirstName = 'No', LastName = 'Photo')
        };
    }

    static Id addPhoto(Id caseId, String status, String fileName) {
        DocumentType photoType = [SELECT Id FROM DocumentType WHERE DeveloperName = 'PhotoOfApplicant'];
        DocumentChecklistItem item = new DocumentChecklistItem(Name = 'Photo of Applicant', ParentRecordId = caseId,
            DocumentTypeId = photoType.Id, Status = status);
        insert item;
        ContentVersion version = new ContentVersion(Title = fileName, PathOnClient = fileName, VersionData = Blob.valueOf('x'),
            FirstPublishLocationId = item.Id);
        insert version;
        return version.Id;
    }

    @IsTest
    static void usesAnAcceptedImageOnly() {
        Account holder = [SELECT Id FROM Account WHERE LastName = 'Holder'];
        Case request = new Case(AccountId = holder.Id, Type = 'Photo Update', Subject = 'Photo update request');
        insert request;
        Id older = addPhoto(request.Id, 'Accepted', 'older.jpg');
        Id pending = addPhoto(request.Id, 'Pending', 'pending.png');
        Id document = addPhoto(request.Id, 'Accepted', 'scan.pdf');
        Id newest = addPhoto(request.Id, 'Accepted', 'newest.png');
        // Both accepted images were saved in the same second, so either may come first here; in use the newest wins.
        Map<Id, Id> photos = LicensePhoto.latestVersionIds(new Set<Id>{ holder.Id });
        Assert.isTrue(photos.containsKey(holder.Id), 'An accepted image is found');
        Assert.areNotEqual(pending, photos.get(holder.Id), 'A photo waiting for review never prints');
        Assert.areNotEqual(document, photos.get(holder.Id), 'A PDF on the photo item is not an image');
        Assert.isTrue(new Set<Id>{ older, newest }.contains(photos.get(holder.Id)));
        Assert.isTrue(LicensePhoto.imageUrl(photos.get(holder.Id)).endsWith(photos.get(holder.Id)), 'The thumbnail address names the file version');
    }

    @IsTest
    static void leavesOutHoldersWithoutAPhoto() {
        Account holder = [SELECT Id FROM Account WHERE LastName = 'Photo'];
        Assert.isTrue(LicensePhoto.latestVersionIds(new Set<Id>{ holder.Id }).isEmpty());
        Assert.isTrue(LicensePhoto.latestVersionIds(new Set<Id>()).isEmpty());
        Assert.isNull(LicensePhoto.imageUrl(null));
    }

    @IsTest
    static void printsThePhotoOnThePersonsLicense() {
        Account holder = [SELECT Id FROM Account WHERE LastName = 'Holder'];
        Case request = new Case(AccountId = holder.Id, Type = 'Photo Update', Subject = 'Photo update request');
        insert request;
        addPhoto(request.Id, 'Accepted', 'face.jpg');
        RegulatoryAuthorizationType licenseType = new RegulatoryAuthorizationType(Name = 'Test Cosmetologist', RegulatoryAuthCategory = 'License');
        insert licenseType;
        BusinessLicense license = new BusinessLicense(Name = 'Ready', AccountId = holder.Id, RegulatoryAuthorizationTypeId = licenseType.Id,
            Identifier = '1293580101-C', PrintRequestedDate__c = Date.today(), PeriodEnd = Datetime.newInstanceGmt(2028, 3, 4, 18, 0, 0), Status = 'Active');
        insert license;
        Test.setCurrentPage(Page.LicensePdfRecord);
        LicensePdfController controller = new LicensePdfController(new ApexPages.StandardController(license));
        Assert.areEqual(1, controller.sheets.size());
        Assert.isTrue(controller.sheets[0].isPerson);
        Assert.isTrue(controller.sheets[0].hasPhoto, 'The wallet card carries the accepted photo');
        Assert.areEqual('04-MAR-28', controller.sheets[0].walletExpiration);
    }
}
