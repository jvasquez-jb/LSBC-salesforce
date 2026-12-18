import { LightningElement, api, track } from 'lwc';
import { FlowAttributeChangeEvent } from 'lightning/flowSupport';
import getItems from '@salesforce/apex/DocumentChecklistUploadController.getItems';
import addFileSlot from '@salesforce/apex/DocumentChecklistUploadController.addFileSlot';
import removeFile from '@salesforce/apex/DocumentChecklistUploadController.removeFile';
import checkUploadedFile from '@salesforce/apex/DocumentChecklistUploadController.checkUploadedFile';
import setIdentificationType from '@salesforce/apex/DocumentChecklistUploadController.setIdentificationType';
import ALLOWED_TYPES from '@salesforce/label/c.DocumentUploadAllowedTypes';
import L_FileLimit from '@salesforce/label/c.DocumentUploadFileLimit';
import L_StatusNew from '@salesforce/label/c.PortalUploadStatusNew';
import L_StatusPending from '@salesforce/label/c.PortalUploadStatusPending';
import L_StatusAccepted from '@salesforce/label/c.PortalUploadStatusAccepted';
import L_StatusRejected from '@salesforce/label/c.PortalUploadStatusRejected';
import L_SentToBoardText from '@salesforce/label/c.PortalUploadSentToBoardText';
import L_NoDocuments from '@salesforce/label/c.PortalUploadNoDocuments';
import L_LoadFailed from '@salesforce/label/c.PortalUploadLoadFailed';
import L_WhichIdentificationIs from '@salesforce/label/c.PortalUploadWhichIdentificationIs';
import L_ReplaceFile from '@salesforce/label/c.PortalUploadReplaceFile';
import L_Remove from '@salesforce/label/c.PortalUploadRemove';
import L_ReplaceNamed from '@salesforce/label/c.PortalUploadReplaceNamed';
import L_RemoveNamed from '@salesforce/label/c.PortalUploadRemoveNamed';
import L_ReplaceConfirm from '@salesforce/label/c.PortalUploadReplaceConfirm';
import L_RemoveConfirm from '@salesforce/label/c.PortalUploadRemoveConfirm';
import L_AnotherFile from '@salesforce/label/c.PortalUploadAnotherFile';
import L_SentToBoard from '@salesforce/label/c.PortalUploadSentToBoard';
import L_Required from '@salesforce/label/c.PortalUploadRequired';
import L_Optional from '@salesforce/label/c.PortalUploadOptional';
import L_ActionFailed from '@salesforce/label/c.PortalUploadActionFailed';
import L_Loading from '@salesforce/label/c.PortalUploadLoading';
import L_BoardNote from '@salesforce/label/c.PortalUploadBoardNote';
import L_Files from '@salesforce/label/c.PortalUploadFiles';
import L_Yes from '@salesforce/label/c.PortalUploadYes';
import L_No from '@salesforce/label/c.PortalUploadNo';
import L_WhichIdentificationPlaceholder from '@salesforce/label/c.PortalUploadWhichIdentificationPlaceholder';
import L_AddAnotherFile from '@salesforce/label/c.PortalUploadAddAnotherFile';
import L_WhichIdentificationFile from '@salesforce/label/c.PortalUploadWhichIdentificationFile';
import L_Cancel from '@salesforce/label/c.PortalUploadCancel';

// Fills {0} in a label. Labels are translated into the portal's languages in Translation Workbench.
const fill = (label, value) => label.replace('{0}', value);

// Display wording for each checklist status. Only presentation: the flow owns every status change.
const STATUS_TEXT = {
    New: L_StatusNew,
    Pending: L_StatusPending,
    Accepted: L_StatusAccepted,
    Rejected: L_StatusRejected
};

// Documents that reach the Board by mail or straight from another state or company. The applicant may upload a copy
// so review can start, but the official document still has to arrive as the instruction says.
const SENT_TO_BOARD_TEXT = L_SentToBoardText;

const OPEN = new Set(['New', 'Rejected']);

export default class DocumentChecklistUpload extends LightningElement {
    @api applicationId;
    @api includeCategories;
    @api excludeCategories;
    @api uploadedItemIds = [];
    // Staff entering a paper application can upload documents that are sent to the Board. Off on the portal.
    @api allowSentToBoard = false;

    // The file types the picker offers (custom label DocumentUploadAllowedTypes); the server checks them again.
    acceptedFormats = ALLOWED_TYPES.split(',').map((t) => '.' + t.trim().toLowerCase());

    // Fixed wording on the template, from custom labels.
    label = { loading: L_Loading, boardNote: L_BoardNote, files: L_Files, yes: L_Yes, no: L_No, whichPlaceholder: L_WhichIdentificationPlaceholder, addAnother: L_AddAnotherFile, whichFile: L_WhichIdentificationFile, cancel: L_Cancel, fileLimit: L_FileLimit };

    @track groups = [];
    loading = true;
    busy = false;
    errorMessage;
    // The file whose Remove was clicked and is waiting for Yes or No.
    confirmKey;
    // The checklist items last read from the server.
    items = [];

    connectedCallback() {
        this.load();
    }

    get hasItems() {
        return this.groups.length > 0;
    }

    // The general file types and size, shown only when a row takes them: a photo row carries its own JPG or PNG note.
    get showFileLimit() {
        return this.groups.some((g) => g.rows.some((r) => !r.fileTypesNote));
    }

    get noItemsMessage() {
        return !this.loading && !this.errorMessage && !this.hasItems ? L_NoDocuments : undefined;
    }

    // Flow calls this on Next. The server decides what is wrong with an Identification row (a file without its form of
    // identification, or a student's files that don't show the date of birth); the screen only stops and says so.
    @api
    validate() {
        const problems = (this.items || []).map((item) => item.identificationProblem).filter((p) => p);
        return problems.length ? { isValid: false, errorMessage: problems.join(' ') } : { isValid: true };
    }

    get showSpinner() {
        return this.loading || this.busy;
    }

    setUploaded(ids) {
        this.uploadedItemIds = [...ids];
        this.dispatchEvent(new FlowAttributeChangeEvent('uploadedItemIds', this.uploadedItemIds));
    }

    async load() {
        this.loading = true;
        try {
            const items = await getItems({
                applicationId: this.applicationId,
                includeCategories: this.includeCategories,
                excludeCategories: this.excludeCategories
            });
            const uploaded = new Set(this.uploadedItemIds || []);
            // An item holding a file staff haven't seen (on a New item, or added to a returned item after it was returned)
            // was uploaded in an earlier visit, or the upload finished after Next was clicked: count it as uploaded so
            // the flow sets it to Pending and lets the applicant continue. A returned item's old file doesn't count.
            const before = uploaded.size;
            items.forEach((item) => {
                if (item.hasNewFile) uploaded.add(item.id);
            });
            if (uploaded.size !== before) this.setUploaded(uploaded);
            this.items = items;
            this.buildGroups();
            this.errorMessage = undefined;
        } catch (e) {
            this.errorMessage = L_LoadFailed;
        } finally {
            this.loading = false;
        }
    }

    // Builds the rows from the items last loaded.
    buildGroups() {
        const items = this.items || [];
        const uploaded = new Set(this.uploadedItemIds || []);
        // Salesforce allows one file per checklist item, so extra files for a document sit on extra items. They are
        // shown inside their original item's row. An extra item whose original isn't listed gets its own row.
        const ids = new Set(items.map((item) => item.id));
        const extras = new Map();
        items.forEach((item) => {
            if (item.primaryItemId && ids.has(item.primaryItemId)) {
                if (!extras.has(item.primaryItemId)) extras.set(item.primaryItemId, []);
                extras.get(item.primaryItemId).push(item);
            }
        });

        const byCategory = new Map();
        items.forEach((item) => {
            if (item.primaryItemId && ids.has(item.primaryItemId)) return;
            if (!byCategory.has(item.category)) byCategory.set(item.category, []);
            byCategory.get(item.category).push(this.buildRow(item, extras.get(item.id) || [], uploaded));
        });
        this.groups = [...byCategory.entries()].map(([name, rows]) => ({ name, rows }));
    }

    buildRow(item, extraItems, uploaded) {
        const hasFile = (i) => i.files && i.files.length > 0;
        const justUploaded = [item, ...extraItems].some((i) => uploaded.has(i.id));
        const shownStatus = justUploaded && item.status !== 'Accepted' ? 'Pending' : item.status;
        const anyFile = hasFile(item) || extraItems.some(hasFile);
        const sentToBoard = item.isSentToBoard && !this.allowSentToBoard && item.status === 'New' && !anyFile;
        const returned = item.status === 'Rejected';
        // Identification rows: each file (each item) is one form of identification, chosen before its upload box opens
        // and changeable beside the file until the Board accepts the document.
        const typeOptions = item.identificationChoices || [];
        const asksType = typeOptions.length > 0;
        const typeLocked = item.status === 'Accepted';

        // Every file in the row, from the original item first, then its extra items. Whether a file can be removed is
        // decided by the server (own uploads for portal users, any file for staff, never once accepted).
        const files = [];
        [item, ...extraItems].forEach((i) => {
            (i.files || []).forEach((f) => {
                const key = i.id + ':' + f.contentDocumentId;
                files.push({
                    key,
                    itemId: i.id,
                    contentDocumentId: f.contentDocumentId,
                    name: f.name,
                    canRemove: f.canRemove,
                    asksType,
                    typeOptions,
                    typeValue: i.identificationType,
                    typeLocked,
                    typeLabel: fill(L_WhichIdentificationIs, f.name),
                    removeLabel: returned ? L_ReplaceFile : L_Remove,
                    removeAlt: fill(returned ? L_ReplaceNamed : L_RemoveNamed, f.name),
                    confirming: this.confirmKey === key,
                    confirmText: fill(returned ? L_ReplaceConfirm : L_RemoveConfirm, f.name)
                });
            });
        });

        // Upload boxes: the original item while it has no file (New or Returned), and each empty extra item, which
        // also has Cancel. A Pending or Accepted item already holds its file, even when the portal user can't see it.
        const slots = [];
        // A row with its own file types (a photo: images only) narrows the picker; the server checks again.
        const accept = item.fileTypes ? item.fileTypes.split(',').map((t) => '.' + t.trim()) : this.acceptedFormats;
        const slot = (i, label, isExtra) => ({
            itemId: i.id, label, isExtra, asksType, typeOptions, typeValue: i.identificationType,
            needsType: asksType && !i.identificationType, accept
        });
        if (OPEN.has(item.status) && !hasFile(item)) slots.push(slot(item, item.name, false));
        extraItems.forEach((i) => {
            if (OPEN.has(i.status) && !hasFile(i)) slots.push(slot(i, fill(L_AnotherFile, item.name), true));
        });

        return {
            ...item,
            requiredText: item.isSentToBoard ? L_SentToBoard : item.isRequired ? L_Required : L_Optional,
            requiredClass: item.isSentToBoard ? 'lsbc-badge lsbc-badge_board' : item.isRequired ? 'lsbc-badge lsbc-badge_required' : 'lsbc-badge',
            statusText: sentToBoard ? SENT_TO_BOARD_TEXT : STATUS_TEXT[shownStatus] || shownStatus,
            statusClass: 'lsbc-status lsbc-status_' + (shownStatus || 'New').toLowerCase(),
            isReturned: returned && !!item.comments,
            files,
            hasFiles: files.length > 0,
            slots,
            hasSlots: slots.length > 0,
            // Add another file: offered once the row holds a file, while no empty extra box is already showing.
            canAddFile: item.canAddFile && !slots.some((s) => s.isExtra)
        };
    }

    // The server checks the file against the upload limit and deletes it if it breaks it; only a file it keeps counts
    // as uploaded.
    async handleUploadFinished(event) {
        const itemId = event.target.dataset.id;
        const file = (event.detail.files || [])[0];
        const ids = new Set(this.uploadedItemIds || []);
        ids.add(itemId);
        await this.run(() => checkUploadedFile({ itemId, contentDocumentId: file && file.documentId }), ids);
    }

    // The form of identification for one file: chosen in its upload box, or changed beside the uploaded file.
    async handleTypeChange(event) {
        const itemId = event.target.dataset.id;
        await this.run(() => setIdentificationType({ itemId, identificationType: event.detail.value }));
    }

    async handleAddFile(event) {
        const itemId = event.currentTarget.dataset.id;
        // addFileSlot returns the new item's Id, which is not a message for the person.
        await this.run(async () => {
            await addFileSlot({ itemId });
        });
    }

    handleRemoveClick(event) {
        this.confirmKey = event.currentTarget.dataset.key;
        this.buildGroups();
    }

    handleRemoveCancel() {
        this.confirmKey = undefined;
        this.buildGroups();
    }

    async handleRemoveConfirm(event) {
        const { itemId, documentId } = event.currentTarget.dataset;
        this.confirmKey = undefined;
        const ids = new Set(this.uploadedItemIds || []);
        ids.delete(itemId);
        await this.run(() => removeFile({ itemId, contentDocumentId: documentId }), ids);
    }

    async handleSlotCancel(event) {
        const itemId = event.currentTarget.dataset.id;
        const ids = new Set(this.uploadedItemIds || []);
        ids.delete(itemId);
        await this.run(() => removeFile({ itemId, contentDocumentId: null }), ids);
    }

    // Runs a server action, then reloads. The server's message is shown when it refuses.
    async run(action, uploadedAfter) {
        this.busy = true;
        try {
            // An action may return a message instead of failing (a refused upload: an error would undo its delete).
            const refused = await action();
            if (typeof refused === 'string' && refused) {
                this.errorMessage = refused;
            } else {
                if (uploadedAfter) this.setUploaded(uploadedAfter);
                this.errorMessage = undefined;
            }
        } catch (e) {
            this.errorMessage = (e && e.body && e.body.message) || L_ActionFailed;
        } finally {
            this.busy = false;
        }
        const message = this.errorMessage;
        await this.load();
        this.errorMessage = message;
    }
}
