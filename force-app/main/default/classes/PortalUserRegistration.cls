/**
 * Creates an LSBC portal login for a person account.
 *
 * Called from two places:
 * - Screen Flow: Account Portal Registration (Sign Up), on the portal, after the flow has matched a
 *   licensee to their person account (license number, last or maiden name, and ZIP code). Matching
 *   stays in the flow; this class only does the one thing a guest-run flow can't: create the user.
 * - Screen Flow: Account Review Portal Sign-Up, run by staff when they approve a sign-up from
 *   someone new to the Board. Site.createExternalUser works only on the portal, so outside it the
 *   user is inserted directly; the portal's welcome email then sends the set-password link.
 * Either way Salesforce emails the new user a link to set their password.
 *
 * Licences and the Portal Licensee permission set are assigned afterwards by
 * Record-Trigger: User After Save, outside this transaction.
 */
public without sharing class PortalUserRegistration {

    public static final String PORTAL_PROFILE = 'LSBC Portal User';
    /** The portal's languages. Anything else, or none, gives English. */
    public static final Set<String> PORTAL_LANGUAGES = new Set<String>{ 'en_US', 'es', 'vi' };

    public class Request {
        @InvocableVariable(label='Person Account Id' required=true)
        public Id accountId;
        @InvocableVariable(label='Email' required=true)
        public String email;
        @InvocableVariable(label='Language Code' description='The language the portal is shown in for this user: en_US, es or vi. Blank gives English.')
        public String languageCode;
    }

    public class Result {
        @InvocableVariable(label='User Id')
        public Id userId;
        @InvocableVariable(label='Error Message')
        public String errorMessage;
    }

    @InvocableMethod(label='Create Portal User' description='Creates the LSBC portal login for a matched person account and emails the person a link to set their password.')
    public static List<Result> createPortalUsers(List<Request> requests) {
        List<Result> results = new List<Result>();
        Id profileId = [SELECT Id FROM Profile WHERE Name = :PORTAL_PROFILE LIMIT 1].Id;
        for (Request req : requests) {
            results.add(createOne(req, profileId));
        }
        return results;
    }

    private static Result createOne(Request req, Id profileId) {
        Result res = new Result();
        String email = req.email == null ? '' : req.email.trim().toLowerCase();
        Account acc = [SELECT Id, FirstName, LastName, PersonContactId FROM Account WHERE Id = :req.accountId AND IsPersonAccount = true LIMIT 1];

        if (![SELECT Id FROM User WHERE ContactId = :acc.PersonContactId LIMIT 1].isEmpty()) {
            res.errorMessage = System.Label.PortalRegistrationAlreadyHasLogin;
            return res;
        }
        if (![SELECT Id FROM User WHERE Username = :email LIMIT 1].isEmpty()) {
            res.errorMessage = System.Label.PortalRegistrationEmailInUse;
            return res;
        }

        User u = new User(
            Username = email,
            Email = email,
            FirstName = acc.FirstName,
            LastName = acc.LastName,
            ContactId = acc.PersonContactId,
            ProfileId = profileId,
            CommunityNickname = uniqueNickname(acc),
            Alias = alias(acc),
            TimeZoneSidKey = 'America/Chicago',
            LocaleSidKey = 'en_US',
            EmailEncodingKey = 'UTF-8',
            LanguageLocaleKey = languageFor(req.languageCode)
        );
        try {
            if (Site.getSiteId() == null) {
                insert u;
                res.userId = u.Id;
            } else {
                res.userId = Site.createExternalUser(u, acc.Id, null, true);
            }
            if (res.userId == null) {
                res.errorMessage = System.Label.PortalRegistrationFailed;
            }
        } catch (Exception e) {
            res.errorMessage = System.Label.PortalRegistrationFailed;
            System.debug(LoggingLevel.ERROR, 'Portal registration failed for ' + acc.Id + ': ' + e.getMessage());
        }
        return res;
    }

    @TestVisible
    private static String languageFor(String code) {
        return PORTAL_LANGUAGES.contains(code) ? code : 'en_US';
    }

    private static String uniqueNickname(Account acc) {
        String base = ((acc.FirstName == null ? '' : acc.FirstName) + '.' + acc.LastName).replaceAll('[^A-Za-z0-9.]', '').left(30);
        return base + '.' + String.valueOf(Crypto.getRandomInteger()).replace('-', '').left(6);
    }

    private static String alias(Account acc) {
        String a = ((acc.FirstName == null ? 'x' : acc.FirstName.left(1)) + acc.LastName).replaceAll('[^A-Za-z0-9]', '');
        return a.left(8);
    }
}
