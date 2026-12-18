/**
 * Lays licenses out on the Board's three-part license stock (form LBC-19) for the LicensePdf page:
 * a wall certificate at the top, the renewal stub in the middle with its wallet card (the holder's photo, name, license type,
 * number and expiration), and a second wall certificate at the bottom, one sheet per license.
 *
 * Opened from the Print Licenses button on the Licenses Ready to Print list view with the ticked
 * licenses (page LicensePdf), or from Print License on one license's page (page LicensePdfRecord); both pages
 * lay the sheets out with the LicenseSheets component. Prints only licenses waiting to print (Ready to Print) whose holder has no active stop
 * code, the same check Mark Printed makes. Printing does not mark anything printed: staff run
 * Mark Printed once the sheets have printed correctly.
 *
 * The number printed is the holder's Certification Number (a person's or an establishment's, shared by
 * all their licenses), or the License Number when the holder has none (a school). It prints with an L in
 * front, as the previous system printed it, so licensees know it is their license number. The governor's
 * name comes from the custom label License Governor Name.
 *
 * When the custom metadata License QR Setting (record Default) is enabled, each wall certificate also carries a QR code
 * that opens the portal's Verify License page for the license number (QrEncoder draws the grid; nothing is stored).
 *
 * The photo is the holder's newest accepted Photo of Applicant image (LicensePhoto). A person with none gets a
 * "No photo on file" box on the wallet card; businesses and schools get no photo box.
 */
public with sharing class LicensePdfController {
    public List<Sheet> sheets { get; private set; }
    public Integer skippedCount { get; private set; }
    public String governor { get { return Label.LicenseGovernorName; } }
    /** Moves everything on the sheet, in inches, to suit a printer: page parameters dx (right) and dy (down). */
    public Decimal offsetX { get; private set; }
    public Decimal offsetY { get; private set; }

    /** The QR code switch and address. Tests set their own; otherwise the Default record of License QR Setting. */
    @TestVisible
    private static LicenseQrSetting__mdt qrSetting {
        get {
            if (qrSetting == null) {
                qrSetting = LicenseQrSetting__mdt.getInstance('Default');
            }
            return qrSetting;
        }
        set;
    }

    /** This controller, for the LicenseSheets component the pages hand it to. */
    public LicensePdfController pdf { get { return this; } }

    public LicensePdfController(ApexPages.StandardSetController controller) {
        List<Id> ids = new List<Id>();
        for (SObject record : controller.getSelected()) {
            ids.add(record.Id);
        }
        readOffsets();
        build(ids);
    }

    /** One license, from Print License on its page. The same checks apply: Ready to Print and no active stop code. */
    public LicensePdfController(ApexPages.StandardController controller) {
        readOffsets();
        build(new List<Id>{ controller.getId() });
    }

    private void readOffsets() {
        Map<String, String> params = ApexPages.currentPage().getParameters();
        offsetX = toInches(params.get('dx'));
        offsetY = toInches(params.get('dy'));
    }

    @TestVisible
    private LicensePdfController(List<Id> licenseIds) {
        offsetX = 0;
        offsetY = 0;
        build(licenseIds);
    }

    private static Decimal toInches(String value) {
        try {
            return String.isBlank(value) ? 0 : Decimal.valueOf(value);
        } catch (TypeException e) {
            return 0;
        }
    }

    private void build(List<Id> licenseIds) {
        sheets = new List<Sheet>();
        List<BusinessLicense> licenses = [
            SELECT Id, Identifier, PeriodEnd, PrintRequestedDate__c, LastDuplicateDate__c, RenewalCount__c, IsReadyToPrint__c,
                RegulatoryAuthorizationType.Name, RegulatoryAuthorizationType.RegulatoryAuthCode, AccountId, Account.Name, Account.IsPersonAccount, Account.FirstName, Account.LastName,
                Account.CertificationNumber__pc, Account.CertificationNumber__c, Account.PersonMailingStreet, Account.PersonMailingCity, Account.PersonMailingState,
                Account.PersonMailingPostalCode, Account.BillingStreet, Account.BillingCity, Account.BillingState, Account.BillingPostalCode
            FROM BusinessLicense
            WHERE Id IN :licenseIds
            ORDER BY Account.Name, RegulatoryAuthorizationType.Name
        ];
        Set<Id> held = new Set<Id>();
        Set<Id> holderIds = new Set<Id>();
        for (BusinessLicense license : licenses) {
            holderIds.add(license.AccountId);
        }
        for (RecordAlert alert : [
            SELECT WhatId FROM RecordAlert
            WHERE WhatId IN :holderIds AND IsActive = true AND ValidUntilDate > :Datetime.now() AND RecordAlertCategoryId != null
        ]) {
            held.add(alert.WhatId);
        }
        Map<Id, Id> photos = LicensePhoto.latestVersionIds(holderIds);
        for (BusinessLicense license : licenses) {
            if (license.IsReadyToPrint__c && !held.contains(license.AccountId)) {
                sheets.add(new Sheet(license, photos.get(license.AccountId)));
            }
        }
        skippedCount = licenses.size() - sheets.size();
    }

    /** What prints on one sheet. */
    public class Sheet {
        public String certificationNumber { get; private set; }
        public String typeLine { get; private set; }
        public String issueDate { get; private set; }
        public String expirationDate { get; private set; }
        public String holderName { get; private set; }
        public List<String> addressLines { get; private set; }
        /** The license type in capitals and the expiration as 31-MAR-27, for the wallet card. */
        public String walletType { get; private set; }
        public String walletExpiration { get; private set; }
        /** The holder's photo (a thumbnail address), or null; only people get a photo box. */
        public String photoUrl { get; private set; }
        public Boolean hasPhoto { get { return String.isNotBlank(photoUrl); } }
        public Boolean isPerson { get; private set; }
        /** The verification QR code's dark runs, in inches from the code's top-left corner; empty when no code prints. */
        public List<QrRun> qrRuns { get; private set; }
        public Boolean hasQrCode { get { return !qrRuns.isEmpty(); } }

        public Sheet(BusinessLicense license) {
            this(license, null);
        }

        public Sheet(BusinessLicense license, Id photoVersionId) {
            Account holder = license.Account;
            isPerson = holder.IsPersonAccount == true;
            photoUrl = isPerson ? LicensePhoto.imageUrl(photoVersionId) : null;
            String holderNumber = holder.IsPersonAccount ? holder.CertificationNumber__pc : holder.CertificationNumber__c;
            // The L goes only in front of a certification number; a typed license number (schools, older licenses) prints as it is.
            certificationNumber = String.isNotBlank(holderNumber) ? 'L' + holderNumber : license.Identifier;
            String typeName = license.RegulatoryAuthorizationType.Name;
            typeLine = typeName + '-' + reason(license) + permitCount(license);
            walletType = typeName == null ? '' : typeName.toUpperCase();
            walletExpiration = license.PeriodEnd == null ? '' : license.PeriodEnd.format('dd-MMM-yy', 'America/Chicago').toUpperCase();
            issueDate = license.PrintRequestedDate__c == null ? ''
                : Datetime.newInstance(license.PrintRequestedDate__c, Time.newInstance(12, 0, 0, 0)).format('MMMM d, yyyy');
            expirationDate = license.PeriodEnd == null ? '' : license.PeriodEnd.format('MMMM d, yyyy', 'America/Chicago');
            holderName = holder.IsPersonAccount && String.isNotBlank(holder.LastName)
                ? holder.LastName + (String.isNotBlank(holder.FirstName) ? ', ' + holder.FirstName : '') : holder.Name;
            addressLines = addressOf(holder);
            qrRuns = qrRunsFor(license.Identifier);
        }
    }

    /** One horizontal run of dark cells in the QR code, in inches. */
    public class QrRun {
        public Decimal x { get; private set; }
        public Decimal y { get; private set; }
        public Decimal width { get; private set; }
        public Decimal height { get; private set; }

        QrRun(Decimal x, Decimal y, Decimal width, Decimal height) {
            this.x = x.setScale(4);
            this.y = y.setScale(4);
            this.width = width.setScale(4);
            this.height = height.setScale(4);
        }
    }

    /** The printed code's size, quiet zone included: about 0.9 in square, as a phone camera reads it from a wall. */
    private static final Decimal QR_SIZE_INCHES = 0.9;
    /** A hair of overlap so neighbouring cells print as one dark area, with no white line between them. */
    private static final Decimal QR_OVERLAP_INCHES = 0.001;

    /**
     * The QR code for a license number, as dark runs, or none when the switch is off, no address is set or the license
     * has no number yet. The code holds the Verify License address for the number and nothing else.
     */
    @TestVisible
    private static List<QrRun> qrRunsFor(String licenseNumber) {
        List<QrRun> runs = new List<QrRun>();
        LicenseQrSetting__mdt setting = qrSetting;
        if (setting == null || !setting.IsEnabled__c || String.isBlank(setting.VerifyBaseUrl__c) || String.isBlank(licenseNumber)) {
            return runs;
        }
        String address = setting.VerifyBaseUrl__c.removeEnd('/') + '/verify-license?license=' + EncodingUtil.urlEncode(licenseNumber, 'UTF-8');
        List<List<Boolean>> rows = QrEncoder.encode(address);
        Integer cells = rows.size() + 8; // four light cells of quiet zone on each side
        Decimal cell = QR_SIZE_INCHES / cells;
        for (Integer y = 0; y < rows.size(); y++) {
            List<Boolean> row = rows[y];
            Integer x = 0;
            while (x < row.size()) {
                if (!row[x]) {
                    x++;
                    continue;
                }
                Integer start = x;
                while (x < row.size() && row[x]) {
                    x++;
                }
                runs.add(new QrRun((start + 4) * cell, (y + 4) * cell, (x - start) * cell + QR_OVERLAP_INCHES, cell + QR_OVERLAP_INCHES));
            }
        }
        return runs;
    }

    /**
     * A temporary permit is granted once and renewed once, two permits in all, so its Type line says which one it is:
     * " (Permit 1 of 2)" before any renewal, " (Permit 2 of 2)" after. Staff used to write the number on by hand.
     */
    @TestVisible
    private static String permitCount(BusinessLicense license) {
        if (license.RegulatoryAuthorizationType?.RegulatoryAuthCode != TEMPORARY_PERMIT_CODE) {
            return '';
        }
        Integer renewals = license.RenewalCount__c == null ? 0 : license.RenewalCount__c.intValue();
        return ' (Permit ' + Math.min(renewals + 1, 2) + ' of 2)';
    }

    /** The license type code of the temporary permit. */
    private static final String TEMPORARY_PERMIT_CODE = 'TP';

    /** Why the license is printing: a duplicate, a renewal or a new license. */
    @TestVisible
    private static String reason(BusinessLicense license) {
        if (license.LastDuplicateDate__c != null && license.LastDuplicateDate__c == license.PrintRequestedDate__c) {
            return 'Duplicate';
        }
        return license.RenewalCount__c != null && license.RenewalCount__c > 0 ? 'Renewal' : 'New';
    }

    private static List<String> addressOf(Account holder) {
        Boolean usePerson = holder.IsPersonAccount && String.isNotBlank(holder.PersonMailingStreet);
        String street = usePerson ? holder.PersonMailingStreet : holder.BillingStreet;
        String city = usePerson ? holder.PersonMailingCity : holder.BillingCity;
        String state = usePerson ? holder.PersonMailingState : holder.BillingState;
        String postal = usePerson ? holder.PersonMailingPostalCode : holder.BillingPostalCode;
        List<String> lines = new List<String>();
        if (String.isNotBlank(street)) {
            lines.addAll(street.split('\n'));
        }
        String cityLine = (String.isNotBlank(city) ? city : '') + (String.isNotBlank(state) ? ', ' + state : '') + (String.isNotBlank(postal) ? ' ' + postal : '');
        if (String.isNotBlank(cityLine)) {
            lines.add(cityLine.removeStart(', '));
        }
        return lines;
    }
}
