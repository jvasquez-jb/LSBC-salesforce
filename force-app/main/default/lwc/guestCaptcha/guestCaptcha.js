import { LightningElement, api } from 'lwc';
import { FlowAttributeChangeEvent } from 'lightning/flowSupport';
import LANG from '@salesforce/i18n/lang';

/**
 * Frames the GuestCaptcha Visualforce page (Google's reCAPTCHA box) on a flow screen and passes its answer token to the
 * flow. Messages are accepted only from the same site. The flow, not this component, checks the token with Google
 * (Apex GuestCaptchaVerification) before it saves anything.
 */
export default class GuestCaptcha extends LightningElement {
    @api pagePath = '/LPI/apex/GuestCaptcha';
    @api requiredMessage;
    @api token;
    showError = false;

    get frameSrc() {
        return `${this.pagePath}?hl=${encodeURIComponent(LANG || 'en_US')}`;
    }

    connectedCallback() {
        this.handleMessage = (event) => {
            if (event.origin !== window.location.origin || !event.data || event.data.lsbcCaptcha !== true) {
                return;
            }
            this.token = event.data.token || '';
            this.showError = false;
            this.dispatchEvent(new FlowAttributeChangeEvent('token', this.token));
        };
        window.addEventListener('message', this.handleMessage);
    }

    disconnectedCallback() {
        window.removeEventListener('message', this.handleMessage);
    }

    @api
    validate() {
        if (this.token) {
            return { isValid: true };
        }
        this.showError = true;
        return { isValid: false, errorMessage: this.requiredMessage };
    }
}
