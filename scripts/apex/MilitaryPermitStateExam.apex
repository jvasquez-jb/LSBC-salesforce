// The Military Permit is issued only after the state exam is passed (Stephanie, 16 Dec 2026). Ticks Requires State Exam on
// the Military Permit license type and creates its state exam, Military Permit State, which staff record military
// applicants' state exam results against. Safe to rerun. Run in every org after the CLOSE exam load:
//   sf apex run --file scripts/apex/MilitaryPermitStateExam.apex [--target-org <org>]
RegulatoryAuthorizationType mp = [SELECT Id, RequiresStateExam__c FROM RegulatoryAuthorizationType WHERE RegulatoryAuthCode = 'MP' LIMIT 1];
if (!mp.RequiresStateExam__c) {
    mp.RequiresStateExam__c = true;
    update mp;
}
List<Examination> existing = [SELECT Id FROM Examination WHERE LicenseType__c = :mp.Id AND ExamType__c = 'State'];
if (existing.isEmpty()) {
    insert new Examination(Name = 'Military Permit State', LicenseType__c = mp.Id, ExamType__c = 'State');
}
System.debug('Military Permit State exam: ' + [SELECT Id, Name FROM Examination WHERE LicenseType__c = :mp.Id AND ExamType__c = 'State']);
