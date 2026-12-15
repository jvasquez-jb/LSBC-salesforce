// Ticks Non-Payable on the Unlicensed Operator violation types (Erin and William, 15 Dec 2026: violations
// against unlicensed individuals carry no fee and go to an administrative hearing). Safe to rerun.
List<ViolationType> types = [SELECT Id FROM ViolationType WHERE Type = 'Unlicensed Operator' AND IsNonPayable__c = false];
for (ViolationType t : types) t.IsNonPayable__c = true;
update types;
System.debug('Ticked ' + types.size() + ' violation types');
