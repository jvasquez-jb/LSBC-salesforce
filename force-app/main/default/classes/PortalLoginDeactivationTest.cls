@isTest
private class PortalLoginDeactivationTest {

    private static User portalUser() {
        Id personType = Schema.SObjectType.Account.getRecordTypeInfosByDeveloperName().get('PersonAccount').getRecordTypeId();
        Account a = new Account(FirstName = 'Hold', LastName = 'Tester', RecordTypeId = personType);
        insert a;
        a = [SELECT PersonContactId FROM Account WHERE Id = :a.Id];
        Id profileId = [SELECT Id FROM Profile WHERE Name = :PortalUserRegistration.PORTAL_PROFILE].Id;
        User u = new User(ContactId = a.PersonContactId, ProfileId = profileId, FirstName = 'Hold', LastName = 'Tester',
            Username = 'hold.tester.' + Crypto.getRandomInteger() + '@example.org', Email = 'hold.tester@example.org',
            Alias = 'holdt', TimeZoneSidKey = 'America/Chicago', LocaleSidKey = 'en_US', EmailEncodingKey = 'UTF-8', LanguageLocaleKey = 'en_US');
        System.runAs(new User(Id = UserInfo.getUserId())) { insert u; }
        return u;
    }

    @isTest
    static void deactivatesAPortalLoginButNeverAStaffUser() {
        User portal = portalUser();
        Test.startTest();
        PortalLoginDeactivation.deactivate(new List<Id>{ portal.Id, UserInfo.getUserId(), null });
        Test.stopTest();
        Assert.isFalse([SELECT IsActive FROM User WHERE Id = :portal.Id].IsActive, 'The portal login is deactivated');
        Assert.isTrue([SELECT IsActive FROM User WHERE Id = :UserInfo.getUserId()].IsActive, 'Staff users are left alone');
    }
}
