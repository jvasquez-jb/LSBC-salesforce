/**
 * Print my license, from My Licenses on the portal: lays one of the signed-in licensee's own licenses out on plain
 * letter paper (component LicenseSheetPlain, page LicensePdfPortal), with the same verification QR code as the card and
 * the licensee's newest accepted photo (LicensePhoto). Without one, the license still prints, with a note on how to add one.
 *
 * Page parameter: id (the license). The license prints only when it belongs to the signed-in person, is Active and not
 * past its end date, and its holder has no active stop code: the same hold check Licenses Ready to Print makes. Anything
 * else, another person's license included, gets a short message instead of the license.
 *
 * Runs without sharing because portal users can't read stop codes (Record Alerts are private), and a hold they can't see
 * must still stop printing. The ownership check above is what keeps a licensee to their own licenses. Printing at home
 * changes nothing on the license: the staff print queue (Ready to Print, Mark Printed) is left as it is.
 */
public without sharing class LicensePortalPdfController {
    /** The license to print, or null when it can't be printed; message then says why. */
    public LicensePdfController.Sheet sheet { get; private set; }
    public String message { get; private set; }
    public String typeName { get; private set; }
    public String governor { get { return Label.LicenseGovernorName; } }
    /** This controller, for the LicenseSheetPlain component the page hands it to. */
    public LicensePortalPdfController pdf { get { return this; } }

    public LicensePortalPdfController() {
        String licenseId = ApexPages.currentPage().getParameters().get('id');
        build(licenseId, UserInfo.getUserId());
    }

    @TestVisible
    private LicensePortalPdfController(String licenseId, Id userId) {
        build(licenseId, userId);
    }

    private void build(String licenseId, Id userId) {
        message = Label.PortalPrintLicenseUnavailable;
        Id holderId = [SELECT AccountId FROM User WHERE Id = :userId].AccountId;
        if (holderId == null || String.isBlank(licenseId) || !(licenseId instanceof Id)) {
            return;
        }
        List<BusinessLicense> licenses = [
            SELECT Id, Identifier, Status, PeriodEnd, PrintRequestedDate__c, LastDuplicateDate__c, RenewalCount__c, IsReadyToPrint__c,
                RegulatoryAuthorizationType.Name, RegulatoryAuthorizationType.RegulatoryAuthCode, AccountId, Account.Name, Account.IsPersonAccount, Account.FirstName, Account.LastName,
                Account.CertificationNumber__pc, Account.CertificationNumber__c, Account.PersonMailingStreet, Account.PersonMailingCity, Account.PersonMailingState,
                Account.PersonMailingPostalCode, Account.BillingStreet, Account.BillingCity, Account.BillingState, Account.BillingPostalCode
            FROM BusinessLicense
            WHERE Id = :licenseId AND AccountId = :holderId
        ];
        if (licenses.isEmpty()) {
            return;
        }
        BusinessLicense license = licenses[0];
        if (license.Status != 'Active' || license.PeriodEnd == null || license.PeriodEnd < Datetime.now()) {
            message = Label.PortalPrintLicenseNotCurrent;
            return;
        }
        Boolean held = ![
            SELECT Id FROM RecordAlert
            WHERE WhatId = :holderId AND IsActive = true AND ValidUntilDate > :Datetime.now() AND RecordAlertCategoryId != null
            LIMIT 1
        ].isEmpty();
        if (held) {
            message = Label.PortalPrintLicenseHold;
            return;
        }
        sheet = new LicensePdfController.Sheet(license, LicensePhoto.latestVersionIds(new Set<Id>{ holderId }).get(holderId));
        typeName = license.RegulatoryAuthorizationType.Name;
        message = null;
    }
}
