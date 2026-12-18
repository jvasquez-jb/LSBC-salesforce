import { LightningElement } from 'lwc';
import KICKER from '@salesforce/label/c.PortalHeroKicker';
import TITLE from '@salesforce/label/c.PortalHeroTitle';
import CAROUSEL from '@salesforce/label/c.PortalCarouselLabel';
import PAUSE from '@salesforce/label/c.PortalCarouselPause';
import PLAY from '@salesforce/label/c.PortalCarouselPlay';
import PREVIOUS from '@salesforce/label/c.PortalCarouselPrevious';
import NEXT from '@salesforce/label/c.PortalCarouselNext';
import SLIDE from '@salesforce/label/c.PortalCarouselSlide';
import ALT01 from '@salesforce/label/c.PortalCarouselAlt01';
import ALT02 from '@salesforce/label/c.PortalCarouselAlt02';
import ALT03 from '@salesforce/label/c.PortalCarouselAlt03';
import ALT04 from '@salesforce/label/c.PortalCarouselAlt04';
import ALT05 from '@salesforce/label/c.PortalCarouselAlt05';
import ALT06 from '@salesforce/label/c.PortalCarouselAlt06';
import ALT07 from '@salesforce/label/c.PortalCarouselAlt07';
import ALT08 from '@salesforce/label/c.PortalCarouselAlt08';
import ALT09 from '@salesforce/label/c.PortalCarouselAlt09';

// One entry per slide: the static resource and its alt text (a label, so it reads in the page's language).
const SLIDES = [
    ['PortalCarousel01', ALT01],
    ['PortalCarousel02', ALT02],
    ['PortalCarousel03', ALT03],
    ['PortalCarousel04', ALT04],
    ['PortalCarousel05', ALT05],
    ['PortalCarousel06', ALT06],
    ['PortalCarousel07', ALT07],
    ['PortalCarousel08', ALT08],
    ['PortalCarousel09', ALT09]
];
const INTERVAL_MS = 6000;

/**
 * The portal home page's top: photos behind the headline. Display only. It moves on its own only while playing,
 * pauses while the pointer or keyboard focus is on it, and starts paused (never moving) when the visitor's device
 * asks for reduced motion (WCAG 2.2.2 Pause, Stop, Hide).
 */
export default class PortalHeroCarousel extends LightningElement {
    labels = { kicker: KICKER, title: TITLE, carousel: CAROUSEL, previous: PREVIOUS, next: NEXT };
    current = 0;
    playing = true;
    hovered = false;
    timer;
    reducedMotion = false;

    connectedCallback() {
        const query = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
        this.reducedMotion = !!(query && query.matches);
        this.playing = !this.reducedMotion;
        this.restart();
    }

    disconnectedCallback() {
        this.stop();
    }

    get slides() {
        return SLIDES.map(([resource, alt], i) => ({
            key: resource,
            src: '/sfsites/c/resource/' + resource,
            alt,
            label: SLIDE.replace('{0}', String(i + 1)).replace('{1}', String(SLIDES.length)),
            hidden: i === this.current ? 'false' : 'true',
            cssClass: i === this.current ? 'slide slide-current' : 'slide'
        }));
    }

    get toggleLabel() {
        return this.playing ? PAUSE : PLAY;
    }

    get toggleIcon() {
        return this.playing ? 'icon icon-pause' : 'icon icon-play';
    }

    get live() {
        // Screen readers hear the new photo only when the visitor changed it, not every few seconds.
        return this.playing ? 'off' : 'polite';
    }

    get status() {
        return SLIDE.replace('{0}', String(this.current + 1)).replace('{1}', String(SLIDES.length));
    }

    stop() {
        if (this.timer) {
            clearInterval(this.timer);
            this.timer = null;
        }
    }

    restart() {
        this.stop();
        if (this.playing && !this.hovered) {
            // eslint-disable-next-line @lwc/lwc/no-async-operation
            this.timer = setInterval(() => this.go(1), INTERVAL_MS);
        }
    }

    go(step) {
        this.current = (this.current + step + SLIDES.length) % SLIDES.length;
    }

    handlePrevious() {
        this.go(-1);
        this.restart();
    }

    handleNext() {
        this.go(1);
        this.restart();
    }

    handleToggle() {
        this.playing = !this.playing;
        this.restart();
    }

    handleKeydown(event) {
        if (event.key === 'ArrowLeft') {
            event.preventDefault();
            this.handlePrevious();
        } else if (event.key === 'ArrowRight') {
            event.preventDefault();
            this.handleNext();
        }
    }

    handleEnter() {
        this.hovered = true;
        this.stop();
    }

    handleLeave(event) {
        // Focus moving between the buttons inside stays "on" the carousel.
        if (event.type === 'focusout' && event.relatedTarget && this.template.contains(event.relatedTarget)) {
            return;
        }
        this.hovered = false;
        this.restart();
    }
}
