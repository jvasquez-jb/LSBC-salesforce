/**
 * The file details check: after an upload, reads the hidden details stored inside the file (EXIF and XMP in photos,
 * the producer in PDFs, content credentials) and records on the checklist item what it found, for staff:
 *  - High: an AI-generated tag (C2PA content credentials, the "trained algorithmic media" source type, or an AI
 *    generator's name), or a JPG, PNG or PDF whose contents are not that kind of file (a PDF renamed .jpg gets past
 *    the upload check, which reads only the name).
 *  - Medium: editing software recorded (Photoshop, GIMP, Canva and the like).
 *  - Low: no warning sign. A JPEG with no camera details, or a PNG (usually a screenshot), is noted in the review.
 *  - Not Checked: a payment receipt, or a file over 4 MB (the background job can hold about 12 MB, and the check
 *    needs the file and an encoded copy).
 * It catches careless fakes only: someone who strips the details gets past it. A flag means look closer, never a
 * refusal. Runs in the background (queued by DocumentChecklistUploadController.checkUploadedFile) so the upload
 * doesn't wait, and without sharing so a portal upload can record the result staff see.
 */
public without sharing class DocumentFileCheck implements Queueable {

    @TestVisible private static final Integer MAX_BYTES = 4 * 1024 * 1024;
    private static final List<String> AI_MARKERS = new List<String>{
        'c2pa', 'trainedAlgorithmicMedia', 'OpenAI', 'DALL-E', 'ChatGPT', 'Midjourney', 'Stable Diffusion',
        'Adobe Firefly', 'Imagen', 'Gemini' };
    private static final List<String> EDITOR_MARKERS = new List<String>{
        'Photoshop', 'GIMP', 'Canva', 'Pixelmator', 'Affinity Photo', 'Paint.NET', 'paint.net', 'Photopea', 'PicsArt', 'Fotor' };

    // How each kind of file begins, in base64: JPG FF D8 FF, PNG 89 50 4E 47 0D 0A 1A 0A, PDF "%PDF-".
    private static final Map<String, String> KIND_STARTS = new Map<String, String>{
        'jpg' => '/9j/', 'jpeg' => '/9j/', 'png' => 'iVBORw0KGgo', 'pdf' => 'JVBERi0' };
    private static final Map<String, String> KIND_NAMES = new Map<String, String>{
        'jpg' => 'JPG', 'jpeg' => 'JPG', 'png' => 'PNG', 'pdf' => 'PDF' };

    private final Id itemId;
    private final Id contentDocumentId;

    public DocumentFileCheck(Id itemId, Id contentDocumentId) {
        this.itemId = itemId;
        this.contentDocumentId = contentDocumentId;
    }

    public void execute(QueueableContext context) {
        List<DocumentChecklistItem> items = [SELECT Id, DocumentType.DeveloperName FROM DocumentChecklistItem WHERE Id = :itemId];
        if (items.isEmpty()) return;
        DocumentChecklistItem item = items[0];
        Result r;
        if (item.DocumentType?.DeveloperName == 'PaymentReceipt') {
            r = new Result('Not Checked', 'Payment receipts are not checked.');
        } else {
            ContentDocument doc = [SELECT Id, FileExtension, ContentSize FROM ContentDocument WHERE Id = :contentDocumentId];
            if (doc.ContentSize > MAX_BYTES) {
                r = new Result('Not Checked', 'The file is over 4 MB, too large to check automatically. Review it closely.');
            } else {
                Blob data = [SELECT VersionData FROM ContentVersion WHERE ContentDocumentId = :doc.Id AND IsLatest = true].VersionData;
                r = assess(doc.FileExtension, data);
            }
        }
        update new DocumentChecklistItem(Id = item.Id, AuthenticityRisk__c = r.risk, AuthenticityReview__c = r.review,
            AuthenticityCheckedDate__c = System.now());
    }

    public class Result {
        public String risk;
        public String review;
        Result(String risk, String review) { this.risk = risk; this.review = review; }
    }

    // What the file's details show. Exposed for tests.
    @TestVisible
    private static Result assess(String extension, Blob data) {
        String encoded = EncodingUtil.base64Encode(data);
        String ext = extension == null ? '' : extension.toLowerCase();
        String kind = KIND_NAMES.get(ext);
        if (kind != null && !encoded.startsWith(KIND_STARTS.get(ext))) {
            return new Result('High', 'The file is named .' + ext + ' but is not a ' + kind + ' file: it may have been renamed. '
                + 'Open it before accepting, and return it if it is not what was asked for.');
        }
        List<String> ai = found(encoded, AI_MARKERS);
        if (!ai.isEmpty()) {
            return new Result('High', 'The file carries a tag that AI image tools add (' + String.join(ai, ', ')
                + '). It may have been generated or altered with AI. Ask for the original or use Place On Hold.');
        }
        List<String> editors = found(encoded, EDITOR_MARKERS);
        if (!editors.isEmpty()) {
            return new Result('Medium', 'The file was saved by editing software (' + String.join(editors, ', ')
                + '). A genuine document may be cropped or straightened, but check closely that nothing was changed.');
        }
        String note = 'No warning signs in the file\'s details. This does not prove the document is genuine.';
        if ((ext == 'jpg' || ext == 'jpeg') && found(encoded, new List<String>{ 'Exif' }).isEmpty()) {
            note += ' The photo has no camera details, so it may not have been taken directly with a camera.';
        } else if (ext == 'png') {
            note += ' It is a PNG image, usually a screenshot or an image made on a computer rather than a camera photo.';
        }
        return new Result('Low', note);
    }

    // The markers whose bytes appear in the file. The file is searched in its base64 form: each marker is encoded at
    // the three byte alignments it can have in the file, keeping only the characters made from the marker alone.
    private static List<String> found(String encoded, List<String> markers) {
        List<String> hits = new List<String>();
        for (String m : markers) {
            String hex = EncodingUtil.convertToHex(Blob.valueOf(m));
            Integer n = m.length();
            for (Integer k = 0; k < 3; k++) {
                String enc = EncodingUtil.base64Encode(EncodingUtil.convertFromHex('00'.repeat(k) + hex));
                Integer first = (8 * k + 5) / 6;
                Integer last = (8 * (k + n)) / 6;
                if (last > first && foundAligned(encoded, enc.substring(first, last), first)) {
                    hits.add(m);
                    break;
                }
            }
        }
        return hits;
    }

    // True when the piece appears where a marker at that byte alignment would sit: base64 encodes each 3 bytes as 4
    // characters, so a marker's piece always starts at a character index whose remainder by 4 is the piece's own
    // start in its group. A match anywhere else is a chance run of characters in a large file, not the marker.
    private static Boolean foundAligned(String encoded, String piece, Integer offset) {
        Integer at = encoded.indexOf(piece);
        while (at >= 0) {
            if (Math.mod(at, 4) == offset) return true;
            at = encoded.indexOf(piece, at + 1);
        }
        return false;
    }
}
