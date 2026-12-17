import { LightningElement, api } from 'lwc';
import qrModules from '@salesforce/apex/LicenseQrController.qrModules';
import LICENSE_NUMBER from '@salesforce/label/c.PortalCardLicenseNumber';
import EXPIRES from '@salesforce/label/c.PortalCardExpires';
import STATUS from '@salesforce/label/c.PortalCardStatus';
import SHOW_INSPECTOR from '@salesforce/label/c.PortalMyLicensesShowInspector';
import QR_ALT from '@salesforce/label/c.PortalMyLicensesQrAlt';
import LIST_LABEL from '@salesforce/label/c.PortalMyLicensesListLabel';
import PRINT from '@salesforce/label/c.PortalPrintMyLicense';
import PRINT_HOLD from '@salesforce/label/c.PortalPrintLicenseHold';
import PRINT_NOT_CURRENT from '@salesforce/label/c.PortalPrintLicenseNotCurrent';

const FIELD_LABELS = { number: LICENSE_NUMBER, expires: EXPIRES };
// Values of any length sit on the line under their label, so every card lines up whatever the number's length.
const STACKED = new Set(['number']);
// Why a license can't be printed at home, as the flow decides it (printNote).
const PRINT_NOTES = { hold: PRINT_HOLD, notcurrent: PRINT_NOT_CURRENT };
const BADGE = { Active: 'badge badge-active', Expired: 'badge badge-expired', Revoked: 'badge badge-revoked' };
// Light cells around the code, as the QR standard asks, so phone cameras find its edges.
const QUIET = 4;

/**
 * My Licenses: one card per license with its verification QR code. The flow finds the user's own licenses and words the
 * type and status (JSON, the same card shape as Public Search Results); LicenseQrController turns each license number
 * into the code's grid of dark and light cells. This component only draws them (no business logic). The flow also says
 * whether each license may be printed at home: a Print my license link (printUrl) or the reason it can't (printNote).
 */
export default class LicenseQrCode extends LightningElement {
    @api cards;

    labels = { status: STATUS, showInspector: SHOW_INSPECTOR, qrAlt: QR_ALT, list: LIST_LABEL, print: PRINT };
    codes = {};
    requested = new Set();

    get parsed() {
        let list = [];
        try {
            list = JSON.parse(this.cards || '[]');
        } catch (e) {
            list = [];
        }
        return Array.isArray(list) ? list : [];
    }

    get items() {
        return this.parsed.map((card, i) => {
            const fields = card.fields || [];
            const numberField = fields.find((f) => f && f.k === 'number');
            const number = numberField ? numberField.v : null;
            const code = number ? this.codes[number] : null;
            return {
                key: 'card-' + i,
                title: card.title,
                status: card.status,
                hasStatus: !!card.status,
                badgeClass: BADGE[card.statusKey] || 'badge badge-other',
                fields: fields
                    .filter((f) => f && f.v)
                    .map((f, j) => ({
                        key: 'f-' + i + '-' + j,
                        label: FIELD_LABELS[f.k] || f.k,
                        value: f.v,
                        cssClass: STACKED.has(f.k) ? 'card-field card-field-stacked' : 'card-field'
                    })),
                printUrl: card.printUrl,
                printLabel: PRINT + ': ' + card.title,
                printNote: card.printUrl ? null : PRINT_NOTES[card.printNote] || null,
                hasCode: !!(code && code.path),
                path: code ? code.path : '',
                viewBox: code ? code.viewBox : '0 0 1 1'
            };
        });
    }

    get hasItems() {
        return this.parsed.length > 0;
    }

    connectedCallback() {
        this.loadCodes();
    }

    renderedCallback() {
        this.loadCodes();
    }

    loadCodes() {
        this.parsed.forEach((card) => {
            const numberField = (card.fields || []).find((f) => f && f.k === 'number');
            const number = numberField ? numberField.v : null;
            if (!number || this.requested.has(number)) {
                return;
            }
            this.requested.add(number);
            qrModules({ licenseNumber: number })
                .then((rows) => {
                    this.codes = { ...this.codes, [number]: LicenseQrCode.draw(rows) };
                })
                .catch(() => {
                    // No code is drawn; the card still shows the license.
                });
        });
    }

    /** One SVG path of 1x1 squares for the dark cells, offset by the quiet zone. */
    static draw(rows) {
        if (!rows || !rows.length) {
            return null;
        }
        let path = '';
        rows.forEach((row, y) => {
            let x = 0;
            while (x < row.length) {
                if (row[x] === '1') {
                    let end = x;
                    while (end < row.length && row[end] === '1') {
                        end++;
                    }
                    path += `M${x + QUIET} ${y + QUIET}h${end - x}v1h-${end - x}z`;
                    x = end;
                } else {
                    x++;
                }
            }
        });
        const size = rows.length + QUIET * 2;
        return { path, viewBox: `0 0 ${size} ${size}` };
    }
}
