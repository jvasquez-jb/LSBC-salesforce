/**
 * Google reCAPTCHA for the portal's File a Complaint form, which guests use without logging in.
 *
 * - As the controller of the Visualforce page GuestCaptcha, it gives the page the site key, so the page can show the
 *   reCAPTCHA box. The page sends the answer (a token) to the guestCaptcha component on the flow screen.
 * - As an invocable action, Screen Flow: Case Public Complaint calls it with that token just before it creates the Case.
 *   It asks Google whether the token is a real, unused answer, and the flow creates the Case only if it is.
 *
 * The keys are in custom metadata ReCaptchaSetting__mdt, record Default (protected), never in this code. Google is
 * reached through the remote site setting GoogleRecaptcha. With no keys entered, every answer is refused.
 */
public with sharing class GuestCaptchaVerification {

    private static ReCaptchaSetting__mdt setting() {
        List<ReCaptchaSetting__mdt> rows = [SELECT SiteKey__c, SecretKey__c FROM ReCaptchaSetting__mdt WHERE DeveloperName = 'Default' LIMIT 1];
        return rows.isEmpty() ? null : rows[0];
    }

    /** The site key, for the Visualforce page. Blank when no key is entered. */
    public String siteKey {
        get {
            ReCaptchaSetting__mdt s = setting();
            return (s == null || s.SiteKey__c == null) ? '' : s.SiteKey__c;
        }
    }

    public class Request {
        @InvocableVariable(label='reCAPTCHA token' description='The answer token from the guestCaptcha screen component.')
        public String token;
    }

    public class Result {
        @InvocableVariable(label='Is Verified' description='True when Google confirms the token is a real, unused answer.')
        public Boolean isVerified;
    }

    @InvocableMethod(label='Verify reCAPTCHA' description='Checks a reCAPTCHA answer with Google before a guest form saves anything.' callout=true)
    public static List<Result> verify(List<Request> requests) {
        List<Result> results = new List<Result>();
        ReCaptchaSetting__mdt s = setting();
        for (Request req : requests) {
            Result r = new Result();
            r.isVerified = false;
            if (s != null && String.isNotBlank(s.SecretKey__c) && String.isNotBlank(req.token)) {
                HttpRequest http = new HttpRequest();
                http.setEndpoint('https://www.google.com/recaptcha/api/siteverify');
                http.setMethod('POST');
                http.setHeader('Content-Type', 'application/x-www-form-urlencoded');
                http.setBody('secret=' + EncodingUtil.urlEncode(s.SecretKey__c, 'UTF-8') + '&response=' + EncodingUtil.urlEncode(req.token, 'UTF-8'));
                http.setTimeout(10000);
                try {
                    HttpResponse res = new Http().send(http);
                    if (res.getStatusCode() == 200) {
                        Map<String, Object> body = (Map<String, Object>) JSON.deserializeUntyped(res.getBody());
                        r.isVerified = body.get('success') == true;
                    }
                } catch (Exception e) {
                    r.isVerified = false;
                }
            }
            results.add(r);
        }
        return results;
    }
}
