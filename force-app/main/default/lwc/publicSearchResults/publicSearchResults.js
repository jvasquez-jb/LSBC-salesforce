import { LightningElement, api } from 'lwc';
import LICENSE_NUMBER from '@salesforce/label/c.PortalCardLicenseNumber';
import EXPIRES from '@salesforce/label/c.PortalCardExpires';
import CITY from '@salesforce/label/c.PortalCardCity';
import OWNER from '@salesforce/label/c.PortalCardOwner';
import ADDRESS from '@salesforce/label/c.PortalCardAddress';
import PHONE from '@salesforce/label/c.PortalCardPhone';
import STATUS from '@salesforce/label/c.PortalCardStatus';
import RESULTS from '@salesforce/label/c.PortalCardResults';

// The heading for each kind of value the flow sends. Custom labels, so they read in the page's language.
const FIELD_LABELS = { number: LICENSE_NUMBER, expires: EXPIRES, city: CITY, owner: OWNER, address: ADDRESS, phone: PHONE };
// Badge colours by status: current licenses green, expired amber, revoked red, the rest grey. The text always says the status too.
// Values of any length sit on the line under their label, so every card lines up whatever the number's length.
const STACKED = new Set(['number']);
const BADGE = { Active: 'badge badge-active', Expired: 'badge badge-expired', Revoked: 'badge badge-revoked' };

/**
 * Public search results as cards with large text. The flow finds the records, works out the status wording and passes the
 * cards as JSON; this component only lays them out (no business logic).
 */
export default class PublicSearchResults extends LightningElement {
    @api cards;

    labels = { status: STATUS, results: RESULTS };

    get items() {
        let parsed = [];
        try {
            // A street typed on two lines reaches the component with a raw line break, which JSON refuses:
            // join such lines with a comma (the JSON's own structure never contains one).
            const text = (this.cards || '[]').replace(/\r?\n/g, ', ').replace(/[\u0000-\u001f]/g, ' ');
            parsed = JSON.parse(text);
        } catch (e) {
            parsed = [];
        }
        return (Array.isArray(parsed) ? parsed : []).map((card, i) => ({
            key: 'card-' + i,
            title: card.title,
            subtitle: card.subtitle,
            status: card.status,
            hasStatus: !!card.status,
            badgeClass: BADGE[card.statusKey] || 'badge badge-other',
            fields: (card.fields || [])
                .filter((f) => f && f.v)
                .map((f, j) => ({
                    key: 'f-' + i + '-' + j,
                    label: FIELD_LABELS[f.k] || f.k,
                    value: f.v,
                    cssClass: STACKED.has(f.k) ? 'card-field card-field-stacked' : 'card-field'
                }))
        }));
    }

    get hasItems() {
        return this.items.length > 0;
    }
}
