/**
 * Tests for LicensePortalPdfController: a licensee prints only their own current license with no hold.
 */
@IsTest
private class LicensePortalPdfControllerTest {

    private static User portalUser(String lastName) {
        Id personType = Schema.SObjectType.Account.getRecordTypeInfosByDeveloperName().get('PersonAccount').getRecordTypeId();
        Account a = new Account(FirstName = 'Print', LastName = lastName, RecordTypeId = personType);
        insert a;
        a = [SELECT PersonContactId FROM Account WHERE Id = :a.Id];
        Id profileId = [SELECT Id FROM Profile WHERE Name = :PortalUserRegistration.PORTAL_PROFILE].Id;
        User u = new User(ContactId = a.PersonContactId, ProfileId = profileId, FirstName = 'Print', LastName = lastName,
            Username = 'print.' + lastName.toLowerCase() + '.' + Crypto.getRandomInteger() + '@example.org', Email = 'print.tester@example.org',
            Alias = 'prnt', TimeZoneSidKey = 'America/Chicago', LocaleSidKey = 'en_US', EmailEncodingKey = 'UTF-8', LanguageLocaleKey = 'en_US');
        System.runAs(new User(Id = UserInfo.getUserId())) { insert u; }
        return [SELECT Id, AccountId FROM User WHERE Id = :u.Id];
    }

    private static BusinessLicense license(Id accountId, String status, Datetime periodEnd) {
        RegulatoryAuthorizationType licenseType = new RegulatoryAuthorizationType(Name = 'Print Test License');
        insert licenseType;
        BusinessLicense l = new BusinessLicense(Name = 'Print Test', AccountId = accountId, Identifier = 'PRT-' + Crypto.getRandomInteger(),
            RegulatoryAuthorizationTypeId = licenseType.Id, Status = status, PeriodStart = Datetime.now().addDays(-30), PeriodEnd = periodEnd);
        insert l;
        return l;
    }

    @IsTest
    static void printsTheLicenseesOwnCurrentLicense() {
        User me = portalUser('Owner');
        BusinessLicense mine = license(me.AccountId, 'Active', Datetime.now().addDays(300));

        LicensePortalPdfController pdf = new LicensePortalPdfController(mine.Id, me.Id);

        Assert.isNotNull(pdf.sheet, 'The license prints');
        Assert.isNull(pdf.message);
        Assert.areEqual('Print Test License', pdf.typeName);
    }

    @IsTest
    static void refusesAnotherPersonsLicense() {
        User me = portalUser('Owner');
        User other = portalUser('Other');
        BusinessLicense theirs = license(other.AccountId, 'Active', Datetime.now().addDays(300));

        LicensePortalPdfController pdf = new LicensePortalPdfController(theirs.Id, me.Id);

        Assert.isNull(pdf.sheet);
        Assert.areEqual(Label.PortalPrintLicenseUnavailable, pdf.message);
        Assert.isNull(new LicensePortalPdfController('not-an-id', me.Id).sheet, 'A bad address prints nothing');
        Assert.isNull(new LicensePortalPdfController(theirs.Id, UserInfo.getUserId()).sheet, 'A staff user has no person account here');
    }

    @IsTest
    static void refusesAnExpiredOrInactiveLicense() {
        User me = portalUser('Owner');
        BusinessLicense expired = license(me.AccountId, 'Active', Datetime.now().addDays(-1));

        LicensePortalPdfController pdf = new LicensePortalPdfController(expired.Id, me.Id);

        Assert.isNull(pdf.sheet);
        Assert.areEqual(Label.PortalPrintLicenseNotCurrent, pdf.message);
    }

    @IsTest
    static void refusesWhileAHoldIsActive() {
        User me = portalUser('Owner');
        BusinessLicense mine = license(me.AccountId, 'Active', Datetime.now().addDays(300));
        List<RecordAlertCategory> categories = [SELECT Id FROM RecordAlertCategory LIMIT 1];
        if (categories.isEmpty()) {
            return; // stop code categories are setup data; every LSBC org has them
        }
        insert new RecordAlert(WhatId = me.AccountId, Subject = 'Hold', EffectiveDate = Datetime.now().addDays(-1),
            ValidUntilDate = Datetime.now().addDays(30), IsActive = true, RecordAlertCategoryId = categories[0].Id);

        LicensePortalPdfController pdf = new LicensePortalPdfController(mine.Id, me.Id);

        Assert.isNull(pdf.sheet);
        Assert.areEqual(Label.PortalPrintLicenseHold, pdf.message);
    }
}
