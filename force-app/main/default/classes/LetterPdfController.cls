/**
 * Formats a letter for the LetterPdf page: the addressee, the date, and the template's heading and
 * body with its merge fields filled in. The wording lives in Letter Template custom metadata; this
 * class only reads records and lays the letter out.
 *
 * Page parameters: id (an Account, Individual Application or Business License Application),
 * template (the Letter Template's developer name), details (text staff typed, optional) and
 * reasons (the Letter Reasons staff ticked, developer names separated by semicolons, optional).
 * The signature is printed by the page from the generating user's own name, title and initials.
 */
public with sharing class LetterPdfController {
    public String addresseeName { get; private set; }
    public List<String> addressLines { get; private set; }
    public String letterDate { get; private set; }
    public String heading { get; private set; }
    public String bodyHtml { get; private set; }
    /** FullName or Initials, from the template's Signature Style. */
    public String signatureStyle { get; private set; }
    /** False when the heading came out empty, for example a letter about an account with no application number. */
    public Boolean showHeading { get; private set; }

    private static final Set<String> OPEN_FEE_STATUSES = new Set<String>{ 'DUE', 'PARTIALLY_PAID' };
    private static final Set<String> MISSING_ITEM_STATUSES = new Set<String>{ 'New', 'Rejected' };

    public LetterPdfController() {
        Map<String, String> params = ApexPages.currentPage().getParameters();
        build(params.get('id'), params.get('template'), params.get('details'), params.get('reasons'));
    }

    @TestVisible
    private LetterPdfController(String recordId, String templateName, String details) {
        build(recordId, templateName, details, null);
    }

    @TestVisible
    private LetterPdfController(String recordId, String templateName, String details, String reasons) {
        build(recordId, templateName, details, reasons);
    }

    private void build(String recordId, String templateName, String details, String reasons) {
        // Queried, not getInstance(): getInstance() cuts long text fields to 255 characters.
        List<LetterTemplate__mdt> templates = [SELECT Heading__c, Body__c, SignatureStyle__c FROM LetterTemplate__mdt WHERE DeveloperName = :templateName LIMIT 1];
        LetterTemplate__mdt template = templates.isEmpty() ? null : templates[0];
        if (template == null || String.isBlank(recordId)) {
            throw new LetterException('Letter template or record not found.');
        }
        Id parentId = (Id) recordId;
        String objectName = parentId.getSobjectType().getDescribe().getName();
        String applicationNumber = '';
        Id accountId;
        if (objectName == 'Account') {
            accountId = parentId;
        } else if (objectName == 'IndividualApplication') {
            IndividualApplication app = [SELECT Name, AccountId FROM IndividualApplication WHERE Id = :parentId];
            accountId = app.AccountId;
            applicationNumber = app.Name;
        } else if (objectName == 'BusinessLicenseApplication') {
            BusinessLicenseApplication app = [SELECT Name, AccountId FROM BusinessLicenseApplication WHERE Id = :parentId];
            accountId = app.AccountId;
            applicationNumber = app.Name;
        } else {
            throw new LetterException('Letters can only be generated from an account or an application.');
        }

        Account holder = [
            SELECT Name, IsPersonAccount, PersonMailingStreet, PersonMailingCity, PersonMailingState, PersonMailingPostalCode,
                BillingStreet, BillingCity, BillingState, BillingPostalCode, CertificationNumber__c, CertificationNumber__pc
            FROM Account WHERE Id = :accountId
        ];
        addresseeName = holder.Name;
        addressLines = addressOf(holder);
        letterDate = Date.today().format();
        signatureStyle = String.isBlank(template.SignatureStyle__c) ? 'FullName' : template.SignatureStyle__c;

        MergeValues m = new MergeValues();
        m.name = holder.Name;
        m.applicationNumber = applicationNumber;
        m.certificationNumber = holder.IsPersonAccount ? holder.CertificationNumber__pc : holder.CertificationNumber__c;
        m.details = details == null ? '' : details.trim();
        m.parentId = parentId;
        m.accountId = accountId;
        m.objectName = objectName;
        m.reasons = tickedReasons(reasons);
        heading = fillMergeFields(template.Heading__c, m, false).trim();
        showHeading = String.isNotBlank(heading) && heading != 'L';
        bodyHtml = fillMergeFields(template.Body__c, m, true);
    }

    /** What the merge fields are filled from. */
    private class MergeValues {
        String name;
        String applicationNumber;
        String certificationNumber;
        String details;
        Id parentId;
        Id accountId;
        String objectName;
        List<LetterReason__mdt> reasons;
    }

    /**
     * The Letter Reasons ticked, in their group's order (as the Reason Group picklist lists them), then by Sort Order.
     * Takes the ticked values separated by semicolons: each a reason's text or its developer name.
     */
    public static List<LetterReason__mdt> tickedReasons(String reasons) {
        Set<String> names = new Set<String>();
        for (String name : (reasons == null ? '' : reasons).split(';')) {
            if (String.isNotBlank(name)) {
                names.add(name.trim());
            }
        }
        List<LetterReason__mdt> ordered = new List<LetterReason__mdt>();
        if (names.isEmpty()) {
            return ordered;
        }
        // The letter flow's checkboxes hand over the reasons' texts (a checkbox group gives its choices' labels);
        // a developer name works too.
        List<LetterReason__mdt> found = new List<LetterReason__mdt>();
        for (LetterReason__mdt reason : [
            SELECT DeveloperName, ReasonGroup__c, ReasonText__c, SortOrder__c, ShowsChangeDocuments__c, AddsDetails__c, EnclosesRenewalForm__c
            FROM LetterReason__mdt ORDER BY SortOrder__c, DeveloperName
        ]) {
            if (names.contains(reason.DeveloperName) || (reason.ReasonText__c != null && names.contains(reason.ReasonText__c.trim()))) {
                found.add(reason);
            }
        }
        for (Schema.PicklistEntry groupValue : LetterReason__mdt.ReasonGroup__c.getDescribe().getPicklistValues()) {
            for (LetterReason__mdt reason : found) {
                if (reason.ReasonGroup__c == groupValue.getValue()) {
                    ordered.add(reason);
                }
            }
        }
        for (LetterReason__mdt reason : found) {
            if (String.isBlank(reason.ReasonGroup__c)) {
                ordered.add(reason);
            }
        }
        return ordered;
    }

    private static List<String> addressOf(Account holder) {
        String street = holder.IsPersonAccount && String.isNotBlank(holder.PersonMailingStreet) ? holder.PersonMailingStreet : holder.BillingStreet;
        String city = holder.IsPersonAccount && String.isNotBlank(holder.PersonMailingStreet) ? holder.PersonMailingCity : holder.BillingCity;
        String state = holder.IsPersonAccount && String.isNotBlank(holder.PersonMailingStreet) ? holder.PersonMailingState : holder.BillingState;
        String postal = holder.IsPersonAccount && String.isNotBlank(holder.PersonMailingStreet) ? holder.PersonMailingPostalCode : holder.BillingPostalCode;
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

    /**
     * Replaces the merge fields. As HTML, text is escaped, blank lines become paragraphs, line breaks stay,
     * and lines starting "- " become a bulleted list. The part between {{#ChangeDocuments}} and
     * {{/ChangeDocuments}} prints only when a ticked reason has Shows Change Documents.
     */
    private static String fillMergeFields(String text, MergeValues m, Boolean asHtml) {
        if (text == null) {
            return '';
        }
        text = text.replace('\r\n', '\n');
        Boolean showChangeDocuments = false;
        for (LetterReason__mdt reason : m.reasons) {
            showChangeDocuments = showChangeDocuments || reason.ShowsChangeDocuments__c;
        }
        text = showChangeDocuments
            ? text.replace('{{#ChangeDocuments}}', '').replace('{{/ChangeDocuments}}', '')
            : text.replaceAll('(?s)\\{\\{#ChangeDocuments\\}\\}.*?\\{\\{/ChangeDocuments\\}\\}', '');
        Map<String, String> values = new Map<String, String>{
            '{{Name}}' => m.name,
            '{{Date}}' => Date.today().format(),
            '{{ApplicationNumber}}' => m.applicationNumber,
            '{{CertificationNumber}}' => m.certificationNumber,
            '{{Details}}' => m.details
        };
        // Merge fields that stand as a paragraph of their own and print as HTML blocks.
        Map<String, String> blocks = new Map<String, String>();
        if (text.contains('{{BalanceDue}}') || text.contains('{{FeeBreakdown}}')) {
            FeeSummary fees = feeSummary(m.parentId, m.accountId, m.objectName);
            values.put('{{BalanceDue}}', money(fees.total));
            values.put('{{FeeBreakdown}}', fees.text);
            blocks.put('{{FeeBreakdown}}', fees.html);
        }
        if (text.contains('{{MissingItems}}')) {
            List<String> missing = missingItems(m.parentId);
            values.put('{{MissingItems}}', String.join(missing, '; '));
            blocks.put('{{MissingItems}}', bulletList(missing));
        }
        if (text.contains('{{Reasons}}')) {
            values.put('{{Reasons}}', reasonsText(m.reasons, m.details));
            blocks.put('{{Reasons}}', reasonsHtml(m.reasons, m.details));
        }
        if (!asHtml) {
            String result = text;
            for (String token : values.keySet()) {
                result = result.replace(token, values.get(token) == null ? '' : values.get(token));
            }
            return result;
        }
        // Typed details go in before the text is split, so their own blank lines and "- " lines become paragraphs and lists.
        text = text.replace('{{Details}}', m.details.replace('\r\n', '\n'));
        String html = '';
        for (String paragraph : text.split('\n\\s*\n')) {
            String trimmed = paragraph.trim();
            if (blocks.containsKey(trimmed)) {
                html += blocks.get(trimmed);
                continue;
            }
            String text2 = '';
            List<String> bullets = new List<String>();
            for (String line : trimmed.split('\n')) {
                String escaped = line.trim().escapeHtml4();
                for (String token : values.keySet()) {
                    String value = values.get(token) == null ? '' : values.get(token);
                    escaped = escaped.replace(token, value.escapeHtml4().replace('\n', '<br/>'));
                }
                if (line.trim().startsWith('- ')) {
                    bullets.add(escaped.substring(2));
                    continue;
                }
                if (!bullets.isEmpty()) {
                    html += paragraphHtml(text2) + listHtml(bullets);
                    text2 = '';
                    bullets = new List<String>();
                }
                text2 += (String.isBlank(text2) ? '' : '<br/>') + escaped;
            }
            html += paragraphHtml(text2) + listHtml(bullets);
        }
        return html;
    }

    private static String paragraphHtml(String content) {
        return String.isBlank(content) ? '' : '<p>' + content + '</p>';
    }

    /** Items already escaped. */
    private static String listHtml(List<String> items) {
        if (items.isEmpty()) {
            return '';
        }
        String html = '<ul>';
        for (String item : items) {
            html += '<li>' + item + '</li>';
        }
        return html + '</ul>';
    }

    private static String bulletList(List<String> items) {
        List<String> escaped = new List<String>();
        for (String item : items) {
            escaped.add(item.escapeHtml4());
        }
        return listHtml(escaped);
    }

    private static String reasonLine(LetterReason__mdt reason, String details) {
        return reason.ReasonText__c + (reason.AddsDetails__c && String.isNotBlank(details) ? ' ' + details : '');
    }

    /** The ticked reasons under their group's name in capitals, as the returned mail letter prints them. */
    private static String reasonsHtml(List<LetterReason__mdt> reasons, String details) {
        String html = '';
        String currentGroup;
        List<String> items = new List<String>();
        Map<String, String> groupLabels = groupLabels();
        for (LetterReason__mdt reason : reasons) {
            if (reason.ReasonGroup__c != currentGroup) {
                html += listHtml(items);
                items = new List<String>();
                currentGroup = reason.ReasonGroup__c;
                if (String.isNotBlank(currentGroup)) {
                    html += '<p class="reasongroup">' + groupLabels.get(currentGroup).toUpperCase().escapeHtml4() + ':</p>';
                }
            }
            items.add(reasonLine(reason, details).escapeHtml4().replace('\n', '<br/>'));
        }
        return html + listHtml(items);
    }

    private static String reasonsText(List<LetterReason__mdt> reasons, String details) {
        List<String> lines = new List<String>();
        for (LetterReason__mdt reason : reasons) {
            lines.add(reasonLine(reason, details));
        }
        return String.join(lines, '; ');
    }

    private static Map<String, String> groupLabels() {
        Map<String, String> labels = new Map<String, String>();
        for (Schema.PicklistEntry entry : LetterReason__mdt.ReasonGroup__c.getDescribe().getPicklistValues()) {
            labels.put(entry.getValue(), entry.getLabel());
        }
        return labels;
    }

    private static List<String> missingItems(Id parentId) {
        List<String> names = new List<String>();
        for (DocumentChecklistItem item : [
            SELECT Name FROM DocumentChecklistItem
            WHERE ParentRecordId = :parentId AND IsRequired = true AND Status IN :MISSING_ITEM_STATUSES
            ORDER BY Name
        ]) {
            names.add(item.Name);
        }
        if (names.isEmpty()) {
            names.add('None. All required documents have been received.');
        }
        return names;
    }

    /** The open fees' total, and the breakdown the balance due letter lists. */
    private class FeeSummary {
        Decimal total = 0;
        String html = '';
        String text = '';
    }

    /**
     * Open fees on the record (or, for an account, all the holder's open fees): the expiration date of each
     * license they are for, each fee item, anything already paid, and the total in bold.
     */
    private static FeeSummary feeSummary(Id parentId, Id accountId, String objectName) {
        List<RegulatoryTrxnFee> fees = objectName == 'Account'
            ? [SELECT ParentRecordId, TotalFeeAmount, AmountPaid__c, (SELECT Name, FeeAmount, ForYear__c FROM RegulatoryTrxnFeeItems ORDER BY CreatedDate, ForYear__c, Name)
               FROM RegulatoryTrxnFee WHERE AccountId = :accountId AND Status IN :OPEN_FEE_STATUSES ORDER BY CreatedDate]
            : [SELECT ParentRecordId, TotalFeeAmount, AmountPaid__c, (SELECT Name, FeeAmount, ForYear__c FROM RegulatoryTrxnFeeItems ORDER BY CreatedDate, ForYear__c, Name)
               FROM RegulatoryTrxnFee WHERE ParentRecordId = :parentId AND Status IN :OPEN_FEE_STATUSES ORDER BY CreatedDate];
        Set<Id> applicationIds = new Set<Id>();
        for (RegulatoryTrxnFee fee : fees) {
            if (fee.ParentRecordId != null) {
                applicationIds.add(fee.ParentRecordId);
            }
        }
        if (objectName != 'Account') {
            applicationIds.add(parentId);
        }
        Set<Id> licenseIds = new Set<Id>();
        for (IndividualApplication app : [SELECT LicensePermitNameId FROM IndividualApplication WHERE Id IN :applicationIds AND LicensePermitNameId != null]) {
            licenseIds.add(app.LicensePermitNameId);
        }
        for (BusinessLicenseApplication app : [SELECT LicensePermitNameId FROM BusinessLicenseApplication WHERE Id IN :applicationIds AND LicensePermitNameId != null]) {
            licenseIds.add(app.LicensePermitNameId);
        }

        FeeSummary summary = new FeeSummary();
        List<String> rows = new List<String>();
        List<String> lines = new List<String>();
        for (BusinessLicense license : [SELECT Identifier, Name, PeriodEnd FROM BusinessLicense WHERE Id IN :licenseIds AND PeriodEnd != null ORDER BY PeriodEnd]) {
            String label = 'Expiration date, license ' + (String.isNotBlank(license.Identifier) ? license.Identifier : license.Name);
            String value = license.PeriodEnd.date().format();
            rows.add(row(label, value, false));
            lines.add(label + ': ' + value);
        }
        Decimal paid = 0;
        for (RegulatoryTrxnFee fee : fees) {
            for (RegulatoryTrxnFeeItem item : fee.RegulatoryTrxnFeeItems) {
                Decimal amount = item.FeeAmount == null ? 0 : item.FeeAmount;
                // The year tells apart the late fees of several missed years.
                String itemLabel = item.Name + (String.isNotBlank(item.ForYear__c) ? ' (' + item.ForYear__c.trim() + ')' : '');
                rows.add(row(itemLabel, money(amount), false));
                lines.add(itemLabel + ': ' + money(amount));
            }
            paid += fee.AmountPaid__c == null ? 0 : fee.AmountPaid__c;
            summary.total += (fee.TotalFeeAmount == null ? 0 : fee.TotalFeeAmount) - (fee.AmountPaid__c == null ? 0 : fee.AmountPaid__c);
        }
        if (paid > 0) {
            rows.add(row('Less amount already paid', money(-paid), false));
            lines.add('Less amount already paid: ' + money(-paid));
        }
        rows.add(row('Total due', money(summary.total), true));
        lines.add('Total due: ' + money(summary.total));
        summary.html = '<table class="fees" cellpadding="0" cellspacing="0">' + String.join(rows, '') + '</table>';
        summary.text = String.join(lines, '; ');
        return summary;
    }

    private static String row(String label, String value, Boolean bold) {
        String open = bold ? '<b>' : '';
        String close = bold ? '</b>' : '';
        return '<tr' + (bold ? ' class="total"' : '') + '><td>' + open + label.escapeHtml4() + close + '</td><td class="amount">' + open + value.escapeHtml4() + close + '</td></tr>';
    }

    /** $1,234.50 style, independent of the user's locale. */
    @TestVisible
    private static String money(Decimal amount) {
        String plain = amount.setScale(2).abs().toPlainString();
        String whole = plain.substringBefore('.');
        String grouped = '';
        while (whole.length() > 3) {
            grouped = ',' + whole.right(3) + grouped;
            whole = whole.left(whole.length() - 3);
        }
        return (amount < 0 ? '-' : '') + '$' + whole + grouped + '.' + plain.substringAfter('.');
    }

    public class LetterException extends Exception {
    }
}
