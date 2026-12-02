@IsTest
private class GuestCaptchaVerificationTest {

    private class GoogleMock implements HttpCalloutMock {
        private Boolean success;
        GoogleMock(Boolean success) { this.success = success; }
        public HttpResponse respond(HttpRequest req) {
            System.assertEquals('https://www.google.com/recaptcha/api/siteverify', req.getEndpoint());
            HttpResponse res = new HttpResponse();
            res.setStatusCode(200);
            res.setBody('{"success": ' + success + '}');
            return res;
        }
    }

    private static Boolean run(String token) {
        GuestCaptchaVerification.Request req = new GuestCaptchaVerification.Request();
        req.token = token;
        return GuestCaptchaVerification.verify(new List<GuestCaptchaVerification.Request>{ req })[0].isVerified;
    }

    private static Boolean keysEntered() {
        return ![SELECT Id FROM ReCaptchaSetting__mdt WHERE DeveloperName = 'Default' AND SecretKey__c != null].isEmpty();
    }

    @IsTest
    static void acceptsOnlyAnAnswerGoogleConfirms() {
        Test.setMock(HttpCalloutMock.class, new GoogleMock(true));
        Test.startTest();
        Boolean ok = run('token');
        Test.stopTest();
        // With keys entered Google decides; with none, every answer is refused.
        System.assertEquals(keysEntered(), ok);
    }

    @IsTest
    static void refusesAnAnswerGoogleRejects() {
        Test.setMock(HttpCalloutMock.class, new GoogleMock(false));
        Test.startTest();
        Boolean ok = run('token');
        Test.stopTest();
        System.assertEquals(false, ok, 'A rejected answer fails');
    }

    @IsTest
    static void refusesAMissingAnswer() {
        Test.setMock(HttpCalloutMock.class, new GoogleMock(true));
        System.assertEquals(false, run(''), 'No answer fails without asking Google');
    }

    @IsTest
    static void givesThePageTheSiteKey() {
        System.assertNotEquals(null, new GuestCaptchaVerification().siteKey);
    }
}
