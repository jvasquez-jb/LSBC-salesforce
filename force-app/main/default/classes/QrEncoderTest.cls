@IsTest
private class QrEncoderTest {
    // Expected grids from Project Nayuki's reference QR Code generator (Python qrcodegen), byte mode, Medium.
    private static final List<String> HELLO = new List<String>{
            '111111100100101111111',
            '100000101110001000001',
            '101110100101101011101',
            '101110100111001011101',
            '101110100110101011101',
            '100000101110001000001',
            '111111101010101111111',
            '000000001110100000000',
            '000011110100101100010',
            '101110011100011101111',
            '110011110110100110010',
            '011101001011101010000',
            '111100111111000000110',
            '000000001110000001011',
            '111111101000111001010',
            '100000101111011100010',
            '101110101001000110101',
            '101110100101001001011',
            '101110100101010111000',
            '100000100001011000000',
            '111111100101100110101'
    };
    private static final List<String> VERIFY_URL = new List<String>{
            '11111110011010110001000100001111101111111',
            '10000010010000011010001000010100101000001',
            '10111010100000000000100110111110101011101',
            '10111010111010010010011010000000001011101',
            '10111010110010101101010001100111001011101',
            '10000010100000101010110000111000101000001',
            '11111110101010101010101010101010101111111',
            '00000000100111001011011100111010000000000',
            '10111110011111010110101111010101001111100',
            '01100100011111010111100101000101111110101',
            '00011111110110001100111001110100101110010',
            '01011001101010001001110110000011100101010',
            '11010010100100000101011001110101100101110',
            '10001100011010011000111011011100010111111',
            '01001010000111001101011000000100110100100',
            '00100001100000100011111010101010001101011',
            '10111111100000000111100001100100010100110',
            '00011100111010001101011101001001101110111',
            '00001110011010111100010011111010111011000',
            '10110000111101110110011101001001010011000',
            '10101010101111000001110110100010110000110',
            '00001101011001010111101111001001111011011',
            '01000011111101100100101000110110101100000',
            '11110001000001010011110000111000110110011',
            '01111110101000111101001101111101000001100',
            '01100100000001001001110100000011011011001',
            '10001111100011001100010001011110110110010',
            '00101100011011101011010010100001101001000',
            '00110010001011111100111011111101010001110',
            '10110100110101111010000000010010110111001',
            '10011110110101010000111111011111011000000',
            '10100000111100000010011100110001111011000',
            '10111011011010101110100111111101111110100',
            '00000000101111111001001100000110100011011',
            '11111110001001001010101000011101101010100',
            '10000010100101000000000000111111100011001',
            '10111010101111101010011010011000111111110',
            '10111010100100000001010101101011010100000',
            '10111010100001001010111000111110111110000',
            '10000010001000110110010100010010101010010',
            '11111110111010010011001111100101011111100'
    };

    @IsTest
    static void matchesReferenceCodes() {
        Assert.areEqual(HELLO, asStrings(QrEncoder.encode('HELLO')), 'HELLO: version 1, boosted to High, mask 4');
        Assert.areEqual(VERIFY_URL, asStrings(QrEncoder.encode('https://lsbc2--lasandbox.sandbox.my.site.com/LPI/s/verify-license?license=1846410407-C')),
            'A verification address: version 6, Medium, mask 2');
    }

    @IsTest
    static void refusesEmptyText() {
        for (String text : new List<String>{ null, '' }) {
            try {
                QrEncoder.encode(text);
                Assert.fail('Empty text must be refused');
            } catch (QrEncoder.QrEncoderException e) {
                Assert.isTrue(e.getMessage().contains('no text'));
            }
        }
    }

    @IsTest
    static void encodesTheLongestAddress() {
        // A long production address with a long license number still fits a code that prints at 0.9 in.
        String address = 'https://online.lsbc.louisiana.gov/LPI/s/verify-license?license=' + '9'.repeat(10) + '-AH' + '&x=' + 'a'.repeat(60);
        List<List<Boolean>> rows = QrEncoder.encode(address);
        Assert.isTrue(rows.size() <= 57, 'Version 10 or smaller: ' + rows.size());
        Assert.areEqual(rows.size(), rows[0].size(), 'The grid is square');
        Assert.isTrue(rows[0][0] && rows[0][6] && rows[6][0] && !rows[1][1], 'The top-left finder pattern is drawn');
    }

    @IsTest
    static void refusesTextTooLong() {
        try {
            QrEncoder.encode('x'.repeat(3000));
            Assert.fail('3,000 bytes are more than any QR code holds');
        } catch (QrEncoder.QrEncoderException e) {
            Assert.isTrue(e.getMessage().contains('too long'));
        }
    }

    @IsTest
    static void encodesFortyAddressesWithinTheTimeLimit() {
        // A print run of forty licenses: the first codes get the full mask search, the rest the quick one.
        Integer start = Limits.getCpuTime();
        for (Integer i = 0; i < 40; i++) {
            QrEncoder.encode('https://lsbc2--lasandbox.sandbox.my.site.com/LPI/s/verify-license?license=18464104' + String.valueOf(10 + i) + '-C');
        }
        Integer spent = Limits.getCpuTime() - start;
        Assert.isTrue(spent < 7000, 'Forty codes took ' + spent + ' ms of CPU');
    }

    @IsTest
    static void choosesAQuickMaskOnceTimeIsShort() {
        QrEncoder.penaltyCpuLimit = 0;
        List<String> rows = asStrings(QrEncoder.encode('https://lsbc2--lasandbox.sandbox.my.site.com/LPI/s/verify-license?license=1846410407-C'));
        Assert.areEqual(VERIFY_URL.size(), rows.size(), 'Same version');
        Assert.areEqual(VERIFY_URL[0].substring(0, 7), rows[0].substring(0, 7), 'Finder patterns are fixed');
    }

    private static List<String> asStrings(List<List<Boolean>> rows) {
        List<String> result = new List<String>();
        for (List<Boolean> row : rows) {
            String line = '';
            for (Boolean dark : row) {
                line += dark ? '1' : '0';
            }
            result.add(line);
        }
        return result;
    }
}
