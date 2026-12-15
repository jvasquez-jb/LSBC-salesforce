@IsTest
private class LicenseQrControllerTest {

    private static LicenseQrSetting__mdt setting(String url, Boolean enabled) {
        return new LicenseQrSetting__mdt(DeveloperName = 'Default', VerifyBaseUrl__c = url, IsEnabled__c = enabled);
    }

    @IsTest
    static void buildsTheVerifyAddressAndAGrid() {
        LicenseQrController.qrSetting = setting('https://example.com/LPI/s/', false);
        System.assertEquals('https://example.com/LPI/s/verify-license?license=1846410407-C',
            LicenseQrController.verifyAddress(' 1846410407-C '), 'Same address as the printed license, trailing slash removed');

        List<String> rows = LicenseQrController.qrModules('1846410407-C');
        System.assert(!rows.isEmpty(), 'The portal shows the code even while printing is switched off');
        for (String row : rows) {
            System.assertEquals(rows.size(), row.length(), 'The grid is square');
            System.assert(row.containsOnly('01'), 'Only 0 and 1');
        }
        System.assert(rows[0].startsWith('1111111'), 'Top-left finder pattern');
    }

    @IsTest
    static void drawsNothingWithoutAnAddressOrNumber() {
        LicenseQrController.qrSetting = setting(null, true);
        System.assert(LicenseQrController.qrModules('1846410407-C').isEmpty(), 'No address set');
        LicenseQrController.qrSetting = setting('https://example.com/LPI/s', true);
        System.assert(LicenseQrController.qrModules('  ').isEmpty(), 'No number');
        System.assertEquals(null, LicenseQrController.verifyAddress(null), 'No number, no address');
    }

    @IsTest
    static void readsTheDefaultRecordWhenNoneIsSet() {
        LicenseQrSetting__mdt fromOrg = LicenseQrSetting__mdt.getInstance('Default');
        List<String> rows = LicenseQrController.qrModules('TEST-1');
        System.assertEquals(fromOrg == null || String.isBlank(fromOrg.VerifyBaseUrl__c), rows.isEmpty(),
            'Follows the Default record');
    }
}
