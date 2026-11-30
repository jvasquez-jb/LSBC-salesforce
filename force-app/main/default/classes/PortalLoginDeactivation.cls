/**
 * Deactivates portal logins for a flow. A flow that changes ordinary records (an application canceled by
 * Individual Application Schedule: Expired On Hold Applications) can't change a user in the same transaction
 * (Salesforce's mixed DML rule), so the logins are deactivated in a separate transaction a moment later.
 * Only portal logins (users with a contact) are touched; staff users never are. Staff reactivate a login by hand.
 */
public with sharing class PortalLoginDeactivation {

    @InvocableMethod(label='Deactivate Portal Logins'
        description='Deactivates the given portal logins in a separate transaction. Staff users are ignored.')
    public static void deactivate(List<Id> userIds) {
        Set<Id> ids = new Set<Id>();
        for (Id i : userIds) if (i != null) ids.add(i);
        if (ids.isEmpty()) return;
        if (System.isFuture() || System.isBatch()) {
            deactivateNow(ids);
        } else {
            deactivateLater(ids);
        }
    }

    @future
    private static void deactivateLater(Set<Id> userIds) {
        deactivateNow(userIds);
    }

    private static void deactivateNow(Set<Id> userIds) {
        List<User> users = [SELECT Id FROM User WHERE Id IN :userIds AND IsActive = true AND ContactId != null];
        for (User u : users) u.IsActive = false;
        update users;
    }
}
