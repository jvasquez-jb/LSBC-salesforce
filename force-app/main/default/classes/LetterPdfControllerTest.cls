/**
 * Tests for LetterPdfController and LetterPdfSaveAction. They use the deployed Letter Templates
 * (custom metadata is visible to tests) and check the merge fields, the address and the saved file.
 */
@IsTest
private class LetterPdfControllerTest {

    private static Account person() {
        Id personType = Schema.SObjectType.Account.getRecordTypeInfosByDeveloperName().get('PersonAccount').getRecordTypeId();
        Account a = new Account(
            RecordTypeId = personType, FirstName = 'Letter', LastName = 'Tester',
            PersonMailingStreet = '100 Main Street', PersonMailingCity = 'Baton Rouge',
            PersonMailingState = 'Louisiana', PersonMailingPostalCode = '70801'
        );
        insert a;
        return a;
    }

    private static IndividualApplication application(Id accountId) {
        RegulatoryAuthorizationType licenseType = new RegulatoryAuthorizationType(Name = 'Letter Test License');
        insert licenseType;
        IndividualApplication app = new IndividualApplication(AccountId = accountId, Category = 'License', LicenseTypeId = licenseType.Id);
        insert app;
        return [SELECT Id, Name FROM IndividualApplication WHERE Id = :app.Id];
    }

    @IsTest
    static void returnLetterListsMissingItemsAndEscapesDetails() {
        Account a = person();
        IndividualApplication app = application(a.Id);
        insert new List<DocumentChecklistItem>{
            new DocumentChecklistItem(Name = 'Proof of Training Hours', ParentRecordId = app.Id, IsRequired = true, Status = 'New'),
            new DocumentChecklistItem(Name = 'Photo ID', ParentRecordId = app.Id, IsRequired = true, Status = 'Accepted')
        };

        LetterPdfController letter = new LetterPdfController(app.Id, 'ReturnLetter', 'Send <b>both</b> pages.');

        System.assertEquals('Letter Tester', letter.addresseeName);
        System.assertEquals(new List<String>{ '100 Main Street', 'Baton Rouge, Louisiana 70801' }, letter.addressLines);
        System.assert(letter.heading.contains(app.Name), letter.heading);
        System.assert(letter.bodyHtml.contains('<li>Proof of Training Hours</li>'), letter.bodyHtml);
        System.assert(!letter.bodyHtml.contains('Photo ID'), 'Accepted items are not missing');
        System.assert(letter.bodyHtml.contains('Send &lt;b&gt;both&lt;/b&gt; pages.'), 'Typed text is escaped');
        System.assert(!letter.bodyHtml.contains('{{'), 'Every merge field is replaced');
        System.assert(letter.bodyHtml.contains('Please send the items listed above'), 'The whole body is used, not the first 255 characters');
        System.assert(!letter.bodyHtml.contains('Licensing Division'), 'The page signs the letter, not the body');
        System.assertEquals('FullName', letter.signatureStyle);
    }

    @IsTest
    static void balanceDueTotalsOpenFeesOnTheAccount() {
        Account a = person();
        RegulatoryTrxnFee due = new RegulatoryTrxnFee(AccountId = a.Id, Status = 'DUE');
        RegulatoryTrxnFee paid = new RegulatoryTrxnFee(AccountId = a.Id, Status = 'PAID');
        insert new List<RegulatoryTrxnFee>{ due, paid };
        insert new List<RegulatoryTrxnFeeItem>{
            new RegulatoryTrxnFeeItem(Name = 'Renewal', RegulatoryTrxnFeeId = due.Id, FeeAmount = 1250.5),
            new RegulatoryTrxnFeeItem(Name = 'Late', RegulatoryTrxnFeeId = paid.Id, FeeAmount = 25)
        };

        LetterPdfController letter = new LetterPdfController(a.Id, 'BalanceDue', null);

        System.assert(letter.bodyHtml.contains('Our records show a total of $1,250.50 in Late Fees and Renewal Fees due.'), letter.bodyHtml);
        System.assert(letter.bodyHtml.contains('<td>Renewal</td>'), 'Each open fee item is listed');
        System.assert(!letter.bodyHtml.contains('<td>Late</td>'), 'Paid fees are not listed');
        System.assert(letter.bodyHtml.contains('<b>$1,250.50</b>'), 'The total is bold');
    }

    @IsTest
    static void balanceDueShowsTheLicenseExpirationAndAmountPaid() {
        Account a = person();
        IndividualApplication app = application(a.Id);
        RegulatoryAuthorizationType licenseType = [SELECT Id FROM RegulatoryAuthorizationType WHERE Name = 'Letter Test License'];
        BusinessLicense license = new BusinessLicense(Name = 'Letter Test', AccountId = a.Id, Identifier = 'LTR-1001', RegulatoryAuthorizationTypeId = licenseType.Id,
            Status = 'Active', PeriodStart = Datetime.newInstance(2025, 3, 1), PeriodEnd = Datetime.newInstance(2026, 3, 1, 12, 0, 0));
        insert license;
        app.LicensePermitNameId = license.Id;
        update app;
        RegulatoryTrxnFee due = new RegulatoryTrxnFee(AccountId = a.Id, ParentRecordId = app.Id, Status = 'PARTIALLY_PAID', AmountPaid__c = 20);
        insert due;
        insert new List<RegulatoryTrxnFeeItem>{
            new RegulatoryTrxnFeeItem(Name = 'Renewal', RegulatoryTrxnFeeId = due.Id, FeeAmount = 50),
            new RegulatoryTrxnFeeItem(Name = 'Late Fee', RegulatoryTrxnFeeId = due.Id, FeeAmount = 35)
        };

        LetterPdfController letter = new LetterPdfController(app.Id, 'BalanceDue', null);

        System.assert(letter.bodyHtml.contains('Expiration date, license LTR-1001'), letter.bodyHtml);
        System.assert(letter.bodyHtml.contains('<td>Late Fee</td><td class="amount">$35.00</td>'), letter.bodyHtml);
        System.assert(letter.bodyHtml.contains('-$20.00'), 'The amount already paid is taken off');
        System.assert(letter.bodyHtml.contains('<b>$65.00</b>'), letter.bodyHtml);
    }

    @IsTest
    static void returnedMailPrintsOnlyTheTickedReasons() {
        Account a = person();

        LetterPdfController financialOnly = new LetterPdfController(a.Id, 'ReturnedMail', 'Your check is post-dated.',
            'Missing signature on your check or money order; Other:');
        System.assertEquals('Initials', financialOnly.signatureStyle);
        System.assert(financialOnly.bodyHtml.contains('FINANCIAL:'), financialOnly.bodyHtml);
        System.assert(financialOnly.bodyHtml.contains('<li>Missing signature on your check or money order</li>'), financialOnly.bodyHtml);
        System.assert(financialOnly.bodyHtml.contains('<li>Other: Your check is post-dated.</li>'), 'Other prints the typed details');
        System.assert(!financialOnly.bodyHtml.contains('Current lease'), 'No documents lists without a name or address reason');
        System.assert(!financialOnly.bodyHtml.contains('LAST NAME/ADDRESS CHANGES:'), 'Empty groups are left out');
        System.assert(!financialOnly.bodyHtml.contains('{{'), financialOnly.bodyHtml);
        System.assert(financialOnly.bodyHtml.contains('10 CALENDAR DAYS'), financialOnly.bodyHtml);

        LetterPdfController address = new LetterPdfController(a.Id, 'ReturnedMail', null, ';ReturnedMailNoProofOfResidence');
        System.assert(address.bodyHtml.contains('LAST NAME/ADDRESS CHANGES:'), address.bodyHtml);
        System.assert(address.bodyHtml.contains('<li>Current lease</li>'), 'The documents lists print with a name or address reason');
        System.assert(!address.bodyHtml.contains('FINANCIAL:'), address.bodyHtml);
        System.assert(!address.showHeading, 'No certification number on file, so no RE: line');
    }

    @IsTest
    static void problemLetterIsTheTypedText() {
        Account a = person();
        LetterPdfController letter = new LetterPdfController(a.Id, 'ProblemLetter', 'You owe $50 for violation V-1.\n\nPlease call us.');
        System.assertEquals('<p>You owe $50 for violation V-1.</p><p>Please call us.</p>', letter.bodyHtml);
        System.assert(!letter.showHeading, 'An account letter has no application number');
    }

    @IsTest
    static void moneyFormatsWithoutTheUserLocale() {
        System.assertEquals('$0.00', LetterPdfController.money(0));
        System.assertEquals('$1,234,567.80', LetterPdfController.money(1234567.8));
        System.assertEquals('-$25.00', LetterPdfController.money(-25));
    }

    @IsTest
    static void refusesAnUnknownTemplate() {
        Account a = person();
        try {
            new LetterPdfController(a.Id, 'NoSuchTemplate', null);
            System.assert(false, 'An unknown template should fail');
        } catch (LetterPdfController.LetterException e) {
            System.assert(e.getMessage().contains('not found'));
        }
    }

    @IsTest
    static void saveActionAttachesTheLetterToTheRecord() {
        Account a = person();
        LetterPdfSaveAction.Request request = new LetterPdfSaveAction.Request();
        request.recordId = a.Id;
        request.templateName = 'ReturnedPayment';
        request.details = 'Check 1042 for $105.00, returned on 3 November 2026.';
        LetterPdfSaveAction.Request mail = new LetterPdfSaveAction.Request();
        mail.recordId = a.Id;
        mail.templateName = 'ReturnedMail';
        // As the letter flow sends them: the ticked checkboxes' labels, joined by semicolons.
        mail.reasons = 'Missing signature on your check or money order; ;Missing information. (You will need to fill out the enclosed form)';

        Test.startTest();
        List<LetterPdfSaveAction.Result> results = LetterPdfSaveAction.save(new List<LetterPdfSaveAction.Request>{ request, mail });
        Test.stopTest();

        System.assertEquals(2, results.size());
        System.assert(!results[0].enclosesRenewalForm, 'No reasons ticked');
        System.assert(results[1].enclosesRenewalForm, 'Missing information encloses the License Renewal Form');
        System.assert(results[0].title.startsWith('Returned Payment'), results[0].title);
        System.assertEquals(1, [SELECT COUNT() FROM ContentDocumentLink WHERE LinkedEntityId = :a.Id AND ContentDocumentId = :results[0].contentDocumentId]);
    }
}
