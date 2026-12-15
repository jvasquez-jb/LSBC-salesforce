// Moves reciprocity retakes to the Examination record type and links each to the applicant's reciprocity
// application (the newest one that isn't itself a retake or a permit), as the retake form does since 15 Dec 2026.
// Safe to rerun: only Reciprocity-record-type retakes are touched.
Id recip = Schema.SObjectType.IndividualApplication.getRecordTypeInfosByDeveloperName().get('Reciprocity').getRecordTypeId();
Id exam = Schema.SObjectType.IndividualApplication.getRecordTypeInfosByDeveloperName().get('Examination').getRecordTypeId();
List<IndividualApplication> retakes = [SELECT Id, Name, AccountId, ParentApplicationId FROM IndividualApplication
    WHERE RecordTypeId = :recip AND ApplicationType = 'Retake'];
Set<Id> accounts = new Set<Id>();
for (IndividualApplication r : retakes) accounts.add(r.AccountId);
Map<Id, Id> parentByAccount = new Map<Id, Id>();
for (IndividualApplication a : [SELECT Id, AccountId FROM IndividualApplication WHERE RecordTypeId = :recip AND AccountId IN :accounts
        AND ApplicationType != 'Retake' AND Category = 'License' AND Status != 'Draft' ORDER BY CreatedDate ASC]) {
    parentByAccount.put(a.AccountId, a.Id); // the newest wins
}
Integer linked = 0;
for (IndividualApplication r : retakes) {
    r.RecordTypeId = exam;
    if (r.ParentApplicationId == null && parentByAccount.containsKey(r.AccountId)) { r.ParentApplicationId = parentByAccount.get(r.AccountId); linked++; }
}
update retakes;
System.debug('RESULT moved ' + retakes.size() + ' retakes, linked ' + linked);
