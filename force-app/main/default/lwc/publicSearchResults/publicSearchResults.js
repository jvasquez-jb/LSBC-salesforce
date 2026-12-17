import { LightningElement, api } from 'lwc';
import LANG from '@salesforce/i18n/lang';
import LICENSE_NUMBER from '@salesforce/label/c.PortalCardLicenseNumber';
import EXPIRES from '@salesforce/label/c.PortalCardExpires';
import CITY from '@salesforce/label/c.PortalCardCity';
import OWNER from '@salesforce/label/c.PortalCardOwner';
import ADDRESS from '@salesforce/label/c.PortalCardAddress';
import PHONE from '@salesforce/label/c.PortalCardPhone';
import STATUS from '@salesforce/label/c.PortalCardStatus';
import RESULTS from '@salesforce/label/c.PortalCardResults';
import EMAIL from '@salesforce/label/c.PortalCardEmail';
import WEBSITE from '@salesforce/label/c.PortalCardWebsite';
import PROGRAMS from '@salesforce/label/c.PortalCardPrograms';
import STAFF from '@salesforce/label/c.PortalCardStaff';
import HOURS from '@salesforce/label/c.PortalCardHours';
import VIEW_DETAILS from '@salesforce/label/c.PortalCardViewSchoolDetails';
import BACK_TO_SUMMARY from '@salesforce/label/c.PortalCardBackToSummary';
import GET_DIRECTIONS from '@salesforce/label/c.PortalCardGetDirections';
import OPENS_IN_NEW_TAB from '@salesforce/label/c.PortalCardOpensInNewTab';

// The heading for each kind of value the flow sends. Custom labels, so they read in the page's language.
const FIELD_LABELS = {
    number: LICENSE_NUMBER, expires: EXPIRES, city: CITY, owner: OWNER, address: ADDRESS, phone: PHONE, email: EMAIL, website: WEBSITE
};
// Values of any length sit on the line under their label, so every card lines up whatever the number's length.
const STACKED = new Set(['number']);
// Badge colours by status: current licenses green, expired amber, revoked red, the rest grey. The text always says the status too.
const BADGE = { Active: 'badge badge-active', Expired: 'badge badge-expired', Revoked: 'badge badge-revoked' };
const DIRECTIONS = 'https://www.google.com/maps/dir/?api=1&destination=';

// Phone, email and website become links. A website always opens as https (or the http it was stored with), so a stored
// value can never become another kind of link; it is shown without the scheme.
function link(kind, value) {
    const v = (value || '').trim();
    if (!v) {
        return null;
    }
    if (kind === 'phone') {
        const dial = v.replace(/[^\d+]/g, '');
        return dial ? { href: 'tel:' + dial, text: v, newTab: false } : null;
    }
    if (kind === 'email') {
        return { href: 'mailto:' + v, text: v, newTab: false };
    }
    if (kind === 'website') {
        const href = /^https?:\/\//i.test(v) ? v : 'https://' + v;
        return { href, text: v.replace(/^https?:\/\//i, '').replace(/\/$/, ''), newTab: true };
    }
    return null;
}

function field(kind, value, key) {
    const l = link(kind, value);
    return {
        key,
        label: FIELD_LABELS[kind] || kind,
        value,
        isLink: !!l && !l.newTab,
        isNewTabLink: !!l && l.newTab,
        href: l ? l.href : null,
        text: l ? l.text : value,
        cssClass: STACKED.has(kind) ? 'card-field card-field-stacked' : 'card-field'
    };
}

function hours(h) {
    const n = Number(h);
    if (!h || Number.isNaN(n) || n <= 0) {
        return '';
    }
    let shown = String(n);
    try {
        shown = new Intl.NumberFormat(LANG).format(n);
    } catch (e) {
        // Keep the plain number.
    }
    return HOURS.replace('{0}', shown);
}

/**
 * Public search results as cards with large text. The flow finds the records, works out the status wording and passes the
 * cards as JSON; this component only lays them out (no business logic). A card that carries details (Find a School) has a
 * details side: its button opens the details in the same card, which grows to fit them, and Back to summary closes them.
 */
export default class PublicSearchResults extends LightningElement {
    _cards;
    turned = {};
    focusTarget;

    labels = {
        status: STATUS, results: RESULTS, programs: PROGRAMS, staff: STAFF, viewDetails: VIEW_DETAILS, backToSummary: BACK_TO_SUMMARY,
        getDirections: GET_DIRECTIONS, opensInNewTab: OPENS_IN_NEW_TAB, address: ADDRESS, owner: OWNER
    };

    @api
    get cards() {
        return this._cards;
    }
    set cards(value) {
        // A new search shows every card front side up.
        this._cards = value;
        this.turned = {};
    }

    get items() {
        let parsed = [];
        try {
            // A street typed on two lines reaches the component with a raw line break, which JSON refuses:
            // join such lines with a comma (the JSON's own structure never contains one).
            const text = (this._cards || '[]').replace(/\r?\n/g, ', ').replace(/[\u0000-\u001f]/g, ' ');
            parsed = JSON.parse(text);
        } catch (e) {
            parsed = [];
        }
        return (Array.isArray(parsed) ? parsed : []).map((card, i) => {
            const key = 'card-' + i;
            const fields = (card.fields || []).filter((f) => f && f.v).map((f, j) => field(f.k, f.v, 'f-' + i + '-' + j));
            const d = card.details;
            const hasDetails = !!d && typeof d === 'object';
            const isTurned = hasDetails && !!this.turned[key];
            const item = {
                key,
                title: card.title,
                subtitle: card.subtitle,
                status: card.status,
                hasStatus: !!card.status,
                badgeClass: BADGE[card.statusKey] || 'badge badge-other',
                fields,
                hasDetails,
                cardClass: isTurned ? 'card card-flip card-turned' : hasDetails ? 'card card-flip' : 'card',
                frontHidden: isTurned ? 'true' : 'false',
                backHidden: isTurned ? 'false' : 'true',
                expanded: isTurned ? 'true' : 'false',
                backId: key + '-back',
                frontHeading: key + '-front',
                backHeading: key + '-back'
            };
            if (hasDetails) {
                const byKind = {};
                (card.fields || []).forEach((f) => {
                    if (f && f.k) {
                        byKind[f.k] = f.v;
                    }
                });
                const address = (d.address || byKind.address || '').trim();
                item.address = address;
                item.directionsUrl = address ? DIRECTIONS + encodeURIComponent(address) : null;
                item.contacts = [
                    ['phone', byKind.phone],
                    ['email', d.email],
                    ['website', d.website]
                ]
                    .filter(([, v]) => v && String(v).trim())
                    .map(([k, v]) => field(k, String(v), key + '-' + k));
                item.owner = byKind.owner || '';
                item.programs = (Array.isArray(d.programs) ? d.programs : [])
                    .filter((p) => p && p.n)
                    .map((p, j) => {
                        const h = hours(p.h);
                        return { key: key + '-p-' + j, text: h ? p.n + ' — ' + h : p.n };
                    });
                item.hasPrograms = item.programs.length > 0;
                item.staff = (Array.isArray(d.staff) ? d.staff : [])
                    .filter((s) => s && s.n)
                    .map((s, j) => ({ key: key + '-s-' + j, text: s.r ? s.n + ', ' + s.r : s.n }));
                item.hasStaff = item.staff.length > 0;
            }
            return item;
        });
    }

    get hasItems() {
        return this.items.length > 0;
    }

    handleTurn(event) {
        const key = event.currentTarget.dataset.key;
        const toBack = event.currentTarget.dataset.face === 'front';
        this.turned = { ...this.turned, [key]: toBack };
        this.focusTarget = key + (toBack ? '-back' : '-front');
    }

    renderedCallback() {
        // The hidden face stays in the page but out of reach of the keyboard and screen readers.
        this.template.querySelectorAll('[data-face-panel]').forEach((el) => {
            const hidden = el.getAttribute('aria-hidden') === 'true';
            if (hidden) {
                el.setAttribute('inert', '');
            } else {
                el.removeAttribute('inert');
            }
        });
        if (this.focusTarget) {
            const heading = this.template.querySelector('[data-heading="' + this.focusTarget + '"]');
            this.focusTarget = null;
            if (heading) {
                heading.focus();
            }
        }
    }
}
