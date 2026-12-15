/**
 * The verification QR code for a license number, for the portal's My Licenses tab (component licenseQrCode).
 *
 * The code holds the same address the printed license's code holds: the License QR Setting (record Default) Verify Base
 * Url plus /verify-license?license=<number>, which opens the public Verify License page. The setting's Is Enabled switch is
 * for printing only (it keeps the code off paper until the portal is published); the portal shows the code whenever an
 * address is set, since anyone seeing My Licenses can already reach the portal. Nothing is stored.
 */
public with sharing class LicenseQrController {

    /** The setting the code is built from. Tests set their own; otherwise the Default record. */
    @TestVisible
    private static LicenseQrSetting__mdt qrSetting {
        get {
            if (qrSetting == null) {
                qrSetting = LicenseQrSetting__mdt.getInstance('Default');
            }
            return qrSetting;
        }
        set;
    }

    /** The address the code opens for a license number, or null when no address is set or no number is given. */
    @TestVisible
    private static String verifyAddress(String licenseNumber) {
        LicenseQrSetting__mdt setting = qrSetting;
        if (setting == null || String.isBlank(setting.VerifyBaseUrl__c) || String.isBlank(licenseNumber)) {
            return null;
        }
        return setting.VerifyBaseUrl__c.removeEnd('/') + '/verify-license?license='
            + EncodingUtil.urlEncode(licenseNumber.trim(), 'UTF-8');
    }

    /**
     * The QR code's modules, one string per row, '1' for a dark cell and '0' for a light one (no quiet zone). An empty list
     * when no address is set or no number is given, so the component draws nothing.
     */
    @AuraEnabled(cacheable=true)
    public static List<String> qrModules(String licenseNumber) {
        List<String> rows = new List<String>();
        String address = verifyAddress(licenseNumber);
        if (address == null) {
            return rows;
        }
        for (List<Boolean> row : QrEncoder.encode(address)) {
            List<String> cells = new List<String>();
            for (Boolean dark : row) {
                cells.add(dark ? '1' : '0');
            }
            rows.add(String.join(cells, ''));
        }
        return rows;
    }
}
