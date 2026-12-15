/*
 * QR Code generator library (Apex port)
 *
 * Adapted from the Java version of Project Nayuki's QR Code generator library:
 * https://www.nayuki.io/page/qr-code-generator-library
 *
 * Copyright (c) Project Nayuki. (MIT License)
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy of
 * this software and associated documentation files (the "Software"), to deal in
 * the Software without restriction, including without limitation the rights to
 * use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
 * the Software, and to permit persons to whom the Software is furnished to do so,
 * subject to the following conditions:
 * - The above copyright notice and this permission notice shall be included in
 *   all copies or substantial portions of the Software.
 * - The Software is provided "as is", without warranty of any kind, express or
 *   implied, including but not limited to the warranties of merchantability,
 *   fitness for a particular purpose and noninfringement. In no event shall the
 *   authors or copyright holders be liable for any claim, damages or other
 *   liability, whether in an action of contract, tort or otherwise, arising from,
 *   out of or in connection with the Software or the use or other dealings in the
 *   Software.
 */

/**
 * Turns a piece of text (the license verification address) into a QR code: a square grid of dark and light
 * cells, which LicensePdf draws on the printed license. Byte mode, error correction Medium or better, version
 * chosen to fit, mask chosen by the standard's penalty rules. Encoding only: no query, no callout, no business
 * logic. Nothing leaves the org.
 */
public with sharing class QrEncoder {
    private static final Integer MIN_VERSION = 1;
    private static final Integer MAX_VERSION = 40;
    // Error correction levels in rising strength: Low, Medium, Quartile, High. The format bits differ from the order.
    private static final List<Integer> FORMAT_BITS = new List<Integer>{ 1, 0, 3, 2 };
    private static final Integer LEVEL_MEDIUM = 1;

    private static final List<List<Integer>> ECC_CODEWORDS_PER_BLOCK = new List<List<Integer>>{
        new List<Integer>{ -1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30 },
        new List<Integer>{ -1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28 },
        new List<Integer>{ -1, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30 },
        new List<Integer>{ -1, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30 }
    };
    private static final List<List<Integer>> NUM_ERROR_CORRECTION_BLOCKS = new List<List<Integer>>{
        new List<Integer>{ -1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25 },
        new List<Integer>{ -1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49 },
        new List<Integer>{ -1, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43, 45, 48, 51, 53, 56, 59, 62, 65, 68 },
        new List<Integer>{ -1, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51, 54, 57, 60, 63, 66, 70, 74, 77, 81 }
    };
    private static final Integer PENALTY_N1 = 3;
    private static final Integer PENALTY_N2 = 3;
    private static final Integer PENALTY_N3 = 40;
    private static final Integer PENALTY_N4 = 10;
    // Below this much CPU time (ms) used in the transaction, the mask is chosen by the full penalty rules; a large print
    // run past it uses the quicker balance rule, so the page stays inside Salesforce's time limit.
    @TestVisible private static Integer penaltyCpuLimit = 3000;
    private static final Map<Integer, Layout> LAYOUTS = new Map<Integer, Layout>();

    /** Raised when the text is empty or too long for any QR code. */
    public class QrEncoderException extends Exception {}

    private Integer version;
    private Integer size;
    private Integer level;
    private List<Boolean> modules;
    private List<Boolean> isFunction;
    private Map<Integer, List<Integer>> maskCells;

    /**
     * The QR code for the text, as rows of cells: rows[y][x] is true for a dark cell. The grid has no quiet zone;
     * the drawing adds the light margin of four cells a scanner needs.
     */
    public static List<List<Boolean>> encode(String text) {
        if (String.isEmpty(text)) {
            throw new QrEncoderException('There is no text to encode.');
        }
        QrEncoder qr = new QrEncoder(utf8Bytes(text));
        List<List<Boolean>> rows = new List<List<Boolean>>();
        for (Integer y = 0; y < qr.size; y++) {
            List<Boolean> row = new List<Boolean>();
            for (Integer x = 0; x < qr.size; x++) {
                row.add(qr.modules[y * qr.size + x]);
            }
            rows.add(row);
        }
        return rows;
    }

    private QrEncoder(List<Integer> data) {
        // The smallest version that holds the data at Medium, then the strongest level that still fits it.
        Integer dataUsedBits;
        for (version = MIN_VERSION; ; version++) {
            dataUsedBits = 4 + charCountBits(version) + data.size() * 8;
            if (data.size() < (1 << charCountBits(version)) && dataUsedBits <= numDataCodewords(version, LEVEL_MEDIUM) * 8) {
                break;
            }
            if (version >= MAX_VERSION) {
                throw new QrEncoderException('The text is too long for a QR code.');
            }
        }
        level = LEVEL_MEDIUM;
        for (Integer stronger = LEVEL_MEDIUM + 1; stronger <= 3; stronger++) {
            if (dataUsedBits <= numDataCodewords(version, stronger) * 8) {
                level = stronger;
            }
        }

        // The bit stream: byte mode, character count, the bytes, terminator and padding.
        List<Integer> bits = new List<Integer>();
        appendBits(bits, 4, 4);
        appendBits(bits, data.size(), charCountBits(version));
        for (Integer b : data) {
            appendBits(bits, b, 8);
        }
        Integer capacityBits = numDataCodewords(version, level) * 8;
        appendBits(bits, 0, Math.min(4, capacityBits - bits.size()));
        appendBits(bits, 0, Math.mod(8 - Math.mod(bits.size(), 8), 8));
        for (Integer pad = 236; bits.size() < capacityBits; pad = pad ^ (236 ^ 17)) {
            appendBits(bits, pad, 8);
        }
        List<Integer> codewords = new List<Integer>();
        for (Integer i = 0; i < bits.size(); i += 8) {
            Integer b = 0;
            for (Integer j = 0; j < 8; j++) {
                b = (b << 1) | bits[i + j];
            }
            codewords.add(b);
        }

        size = version * 4 + 17;
        Layout layout = LAYOUTS.get(version);
        if (layout == null) {
            layout = new Layout();
            modules = new List<Boolean>();
            isFunction = new List<Boolean>();
            for (Integer i = 0; i < size * size; i++) {
                modules.add(false);
                isFunction.add(false);
            }
            drawFunctionPatterns();
            layout.modules = new List<Boolean>(modules);
            layout.isFunction = isFunction;
            layout.dataCells = dataCellOrder();
            layout.maskCells = new Map<Integer, List<Integer>>();
            LAYOUTS.put(version, layout);
        }
        modules = new List<Boolean>(layout.modules);
        isFunction = layout.isFunction;
        maskCells = layout.maskCells;
        List<Integer> allCodewords = addEccAndInterleave(codewords);
        Integer totalBits = Math.min(allCodewords.size() * 8, layout.dataCells.size());
        for (Integer i = 0; i < totalBits; i++) {
            modules[layout.dataCells[i]] = bit(allCodewords[i >>> 3], 7 - (i & 7));
        }

        Integer bestMask = Limits.getCpuTime() < penaltyCpuLimit ? maskByPenalty() : maskByBalance();
        applyMask(bestMask);
        drawFormatBits(bestMask);
    }

    /** The mask with the lowest penalty under the standard's four rules. */
    private Integer maskByPenalty() {
        Integer bestMask = 0;
        Integer minPenalty = 2147483647;
        for (Integer m = 0; m < 8; m++) {
            applyMask(m);
            drawFormatBits(m);
            Integer penalty = penaltyScore();
            if (penalty < minPenalty) {
                bestMask = m;
                minPenalty = penalty;
            }
            applyMask(m); // XOR undoes it
        }
        return bestMask;
    }

    /**
     * When a large print run has used much of its time, the mask whose dark and light cells are closest to half and
     * half (the standard's fourth rule alone). Any mask makes a valid code; this one keeps the code evenly toned.
     */
    private Integer maskByBalance() {
        Integer dark = 0;
        for (Boolean m : modules) {
            if (m) {
                dark++;
            }
        }
        Integer total = size * size;
        Integer bestMask = 0;
        Integer bestDistance = 2147483647;
        for (Integer m = 0; m < 8; m++) {
            Integer flippedDark = dark;
            for (Integer idx : maskCellsOf(m)) {
                flippedDark += modules[idx] ? -1 : 1;
            }
            Integer distance = Math.abs(flippedDark * 2 - total);
            if (distance < bestDistance) {
                bestMask = m;
                bestDistance = distance;
            }
        }
        return bestMask;
    }

    /** The cells that hold codeword bits, in the zigzag order they are filled. The same for every code of a version. */
    private List<Integer> dataCellOrder() {
        List<Integer> cells = new List<Integer>();
        for (Integer right = size - 1; right >= 1; right -= 2) {
            if (right == 6) {
                right = 5;
            }
            for (Integer vert = 0; vert < size; vert++) {
                for (Integer j = 0; j < 2; j++) {
                    Integer x = right - j;
                    Boolean upward = ((right + 1) & 2) == 0;
                    Integer y = upward ? size - 1 - vert : vert;
                    if (!isFunction[y * size + x]) {
                        cells.add(y * size + x);
                    }
                }
            }
        }
        return cells;
    }

    /** A version's fixed patterns, data cell order and mask cells, worked out once per transaction. */
    private class Layout {
        List<Boolean> modules;
        List<Boolean> isFunction;
        List<Integer> dataCells;
        Map<Integer, List<Integer>> maskCells;
    }

    // ---- Function patterns ----

    private void drawFunctionPatterns() {
        for (Integer i = 0; i < size; i++) {
            setFunction(6, i, Math.mod(i, 2) == 0);
            setFunction(i, 6, Math.mod(i, 2) == 0);
        }
        drawFinder(3, 3);
        drawFinder(size - 4, 3);
        drawFinder(3, size - 4);
        List<Integer> positions = alignmentPositions();
        Integer n = positions.size();
        for (Integer i = 0; i < n; i++) {
            for (Integer j = 0; j < n; j++) {
                if (!((i == 0 && j == 0) || (i == 0 && j == n - 1) || (i == n - 1 && j == 0))) {
                    drawAlignment(positions[i], positions[j]);
                }
            }
        }
        drawFormatBits(0); // placeholder, overwritten once the mask is chosen
        drawVersion();
    }

    private void drawFormatBits(Integer mask) {
        Integer data = (FORMAT_BITS[level] << 3) | mask;
        Integer rem = data;
        for (Integer i = 0; i < 10; i++) {
            rem = (rem << 1) ^ ((rem >>> 9) * 1335);
        }
        Integer bits = ((data << 10) | rem) ^ 21522;
        for (Integer i = 0; i <= 5; i++) {
            setFunction(8, i, bit(bits, i));
        }
        setFunction(8, 7, bit(bits, 6));
        setFunction(8, 8, bit(bits, 7));
        setFunction(7, 8, bit(bits, 8));
        for (Integer i = 9; i < 15; i++) {
            setFunction(14 - i, 8, bit(bits, i));
        }
        for (Integer i = 0; i < 8; i++) {
            setFunction(size - 1 - i, 8, bit(bits, i));
        }
        for (Integer i = 8; i < 15; i++) {
            setFunction(8, size - 15 + i, bit(bits, i));
        }
        setFunction(8, size - 8, true);
    }

    private void drawVersion() {
        if (version < 7) {
            return;
        }
        Integer rem = version;
        for (Integer i = 0; i < 12; i++) {
            rem = (rem << 1) ^ ((rem >>> 11) * 7973);
        }
        Integer bits = (version << 12) | rem;
        for (Integer i = 0; i < 18; i++) {
            Boolean dark = bit(bits, i);
            Integer a = size - 11 + Math.mod(i, 3);
            Integer b = i / 3;
            setFunction(a, b, dark);
            setFunction(b, a, dark);
        }
    }

    private void drawFinder(Integer x, Integer y) {
        for (Integer dy = -4; dy <= 4; dy++) {
            for (Integer dx = -4; dx <= 4; dx++) {
                Integer dist = Math.max(Math.abs(dx), Math.abs(dy));
                Integer xx = x + dx;
                Integer yy = y + dy;
                if (xx >= 0 && xx < size && yy >= 0 && yy < size) {
                    setFunction(xx, yy, dist != 2 && dist != 4);
                }
            }
        }
    }

    private void drawAlignment(Integer x, Integer y) {
        for (Integer dy = -2; dy <= 2; dy++) {
            for (Integer dx = -2; dx <= 2; dx++) {
                setFunction(x + dx, y + dy, Math.max(Math.abs(dx), Math.abs(dy)) != 1);
            }
        }
    }

    private void setFunction(Integer x, Integer y, Boolean dark) {
        modules[y * size + x] = dark;
        isFunction[y * size + x] = true;
    }

    private List<Integer> alignmentPositions() {
        if (version == 1) {
            return new List<Integer>();
        }
        Integer numAlign = version / 7 + 2;
        Integer step = (version * 8 + numAlign * 3 + 5) / (numAlign * 4 - 4) * 2;
        List<Integer> result = new List<Integer>();
        for (Integer i = 0; i < numAlign; i++) {
            result.add(0);
        }
        result[0] = 6;
        Integer pos = size - 7;
        for (Integer i = numAlign - 1; i >= 1; i--) {
            result[i] = pos;
            pos -= step;
        }
        return result;
    }

    // ---- Codewords and error correction ----

    private List<Integer> addEccAndInterleave(List<Integer> data) {
        Integer numBlocks = NUM_ERROR_CORRECTION_BLOCKS[level][version];
        Integer blockEccLen = ECC_CODEWORDS_PER_BLOCK[level][version];
        Integer rawCodewords = numRawDataModules(version) / 8;
        Integer numShortBlocks = numBlocks - Math.mod(rawCodewords, numBlocks);
        Integer shortBlockLen = rawCodewords / numBlocks;
        List<Integer> divisor = reedSolomonDivisor(blockEccLen);
        List<List<Integer>> blocks = new List<List<Integer>>();
        Integer k = 0;
        for (Integer i = 0; i < numBlocks; i++) {
            Integer len = shortBlockLen - blockEccLen + (i < numShortBlocks ? 0 : 1);
            List<Integer> dat = new List<Integer>();
            for (Integer j = k; j < k + len; j++) {
                dat.add(data[j]);
            }
            k += len;
            List<Integer> ecc = reedSolomonRemainder(dat, divisor);
            List<Integer> block = new List<Integer>(dat);
            if (i < numShortBlocks) {
                block.add(0); // a gap, skipped when interleaving
            }
            block.addAll(ecc);
            blocks.add(block);
        }
        List<Integer> result = new List<Integer>();
        for (Integer i = 0; i < blocks[0].size(); i++) {
            for (Integer j = 0; j < blocks.size(); j++) {
                if (i != shortBlockLen - blockEccLen || j >= numShortBlocks) {
                    result.add(blocks[j][i]);
                }
            }
        }
        return result;
    }

    private void applyMask(Integer mask) {
        for (Integer idx : maskCellsOf(mask)) {
            modules[idx] = !modules[idx];
        }
    }

    /** The non-function cells a mask flips, worked out once per version. */
    private List<Integer> maskCellsOf(Integer mask) {
        List<Integer> cells = maskCells.get(mask);
        if (cells == null) {
            cells = new List<Integer>();
            for (Integer y = 0; y < size; y++) {
                for (Integer x = 0; x < size; x++) {
                    Integer xy = x * y;
                    Boolean invert;
                    if (mask == 0) {
                        invert = Math.mod(x + y, 2) == 0;
                    } else if (mask == 1) {
                        invert = Math.mod(y, 2) == 0;
                    } else if (mask == 2) {
                        invert = Math.mod(x, 3) == 0;
                    } else if (mask == 3) {
                        invert = Math.mod(x + y, 3) == 0;
                    } else if (mask == 4) {
                        invert = Math.mod(x / 3 + y / 2, 2) == 0;
                    } else if (mask == 5) {
                        invert = Math.mod(xy, 2) + Math.mod(xy, 3) == 0;
                    } else if (mask == 6) {
                        invert = Math.mod(Math.mod(xy, 2) + Math.mod(xy, 3), 2) == 0;
                    } else {
                        invert = Math.mod(Math.mod(x + y, 2) + Math.mod(xy, 3), 2) == 0;
                    }
                    Integer idx = y * size + x;
                    if (invert && !isFunction[idx]) {
                        cells.add(idx);
                    }
                }
            }
            maskCells.put(mask, cells);
        }
        return cells;
    }

    // ---- Penalty score (the standard's four rules) ----

    private Integer penaltyScore() {
        Integer result = 0;
        for (Integer pass = 0; pass < 2; pass++) {
            for (Integer a = 0; a < size; a++) {
                Boolean runColor = false;
                Integer runLength = 0;
                List<Integer> history = new List<Integer>{ 0, 0, 0, 0, 0, 0, 0 };
                for (Integer b = 0; b < size; b++) {
                    Boolean dark = pass == 0 ? modules[a * size + b] : modules[b * size + a];
                    if (dark == runColor) {
                        runLength++;
                        if (runLength == 5) {
                            result += PENALTY_N1;
                        } else if (runLength > 5) {
                            result++;
                        }
                    } else {
                        addHistory(runLength, history);
                        if (!runColor) {
                            result += countFinderPatterns(history) * PENALTY_N3;
                        }
                        runColor = dark;
                        runLength = 1;
                    }
                }
                result += terminateAndCount(runColor, runLength, history) * PENALTY_N3;
            }
        }
        for (Integer y = 0; y < size - 1; y++) {
            for (Integer x = 0; x < size - 1; x++) {
                Boolean c = modules[y * size + x];
                if (c == modules[y * size + x + 1] && c == modules[(y + 1) * size + x] && c == modules[(y + 1) * size + x + 1]) {
                    result += PENALTY_N2;
                }
            }
        }
        Integer dark = 0;
        for (Boolean m : modules) {
            if (m) {
                dark++;
            }
        }
        Integer total = size * size;
        Integer k = (Math.abs(dark * 20 - total * 10) + total - 1) / total - 1;
        result += k * PENALTY_N4;
        return result;
    }

    private Integer countFinderPatterns(List<Integer> h) {
        Integer n = h[1];
        Boolean core = n > 0 && h[2] == n && h[3] == n * 3 && h[4] == n && h[5] == n;
        return (core && h[0] >= n * 4 && h[6] >= n ? 1 : 0) + (core && h[6] >= n * 4 && h[0] >= n ? 1 : 0);
    }

    private Integer terminateAndCount(Boolean currentRunColor, Integer currentRunLength, List<Integer> history) {
        if (currentRunColor) {
            addHistory(currentRunLength, history);
            currentRunLength = 0;
        }
        currentRunLength += size;
        addHistory(currentRunLength, history);
        return countFinderPatterns(history);
    }

    private void addHistory(Integer currentRunLength, List<Integer> history) {
        if (history[0] == 0) {
            currentRunLength += size;
        }
        for (Integer i = 6; i > 0; i--) {
            history[i] = history[i - 1];
        }
        history[0] = currentRunLength;
    }

    // ---- Helpers ----

    private static Integer charCountBits(Integer ver) {
        return ver <= 9 ? 8 : 16;
    }

    private static Integer numRawDataModules(Integer ver) {
        Integer result = (16 * ver + 128) * ver + 64;
        if (ver >= 2) {
            Integer numAlign = ver / 7 + 2;
            result -= (25 * numAlign - 10) * numAlign - 55;
            if (ver >= 7) {
                result -= 36;
            }
        }
        return result;
    }

    private static Integer numDataCodewords(Integer ver, Integer lvl) {
        return numRawDataModules(ver) / 8 - ECC_CODEWORDS_PER_BLOCK[lvl][ver] * NUM_ERROR_CORRECTION_BLOCKS[lvl][ver];
    }

    private static List<Integer> reedSolomonDivisor(Integer degree) {
        List<Integer> result = new List<Integer>();
        for (Integer i = 0; i < degree; i++) {
            result.add(0);
        }
        result[degree - 1] = 1;
        Integer root = 1;
        for (Integer i = 0; i < degree; i++) {
            for (Integer j = 0; j < degree; j++) {
                result[j] = gfMultiply(result[j], root);
                if (j + 1 < degree) {
                    result[j] = result[j] ^ result[j + 1];
                }
            }
            root = gfMultiply(root, 2);
        }
        return result;
    }

    private static List<Integer> reedSolomonRemainder(List<Integer> data, List<Integer> divisor) {
        List<Integer> result = new List<Integer>();
        for (Integer i = 0; i < divisor.size(); i++) {
            result.add(0);
        }
        for (Integer b : data) {
            Integer factor = b ^ result.remove(0);
            result.add(0);
            for (Integer i = 0; i < result.size(); i++) {
                result[i] = result[i] ^ gfMultiply(divisor[i], factor);
            }
        }
        return result;
    }

    // Log and antilog tables of GF(2^8) with the QR polynomial 0x11D, built once per transaction.
    private static List<Integer> gfExp;
    private static List<Integer> gfLog;

    private static Integer gfMultiply(Integer x, Integer y) {
        if (x == 0 || y == 0) {
            return 0;
        }
        if (gfExp == null) {
            gfExp = new List<Integer>();
            gfLog = new List<Integer>();
            for (Integer i = 0; i < 256; i++) {
                gfLog.add(0);
            }
            Integer v = 1;
            for (Integer i = 0; i < 255; i++) {
                gfExp.add(v);
                gfLog[v] = i;
                v = v << 1;
                if (v >= 256) {
                    v ^= 285;
                }
            }
            for (Integer i = 0; i < 255; i++) {
                gfExp.add(gfExp[i]);
            }
        }
        return gfExp[gfLog[x] + gfLog[y]];
    }

    private static void appendBits(List<Integer> bits, Integer value, Integer len) {
        for (Integer i = len - 1; i >= 0; i--) {
            bits.add((value >>> i) & 1);
        }
    }

    private static Boolean bit(Integer x, Integer i) {
        return ((x >>> i) & 1) != 0;
    }

    private static List<Integer> utf8Bytes(String text) {
        String hex = EncodingUtil.convertToHex(Blob.valueOf(text));
        List<Integer> result = new List<Integer>();
        for (Integer i = 0; i < hex.length(); i += 2) {
            result.add(hexValue(hex.substring(i, i + 1)) * 16 + hexValue(hex.substring(i + 1, i + 2)));
        }
        return result;
    }

    private static Integer hexValue(String digit) {
        return '0123456789abcdef'.indexOf(digit.toLowerCase());
    }
}
