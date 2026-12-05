// ==========================================
// QuanteraAI — marketing website
// ==========================================

document.addEventListener('DOMContentLoaded', function () {
    initMobileMenu();
    initSmoothScroll();
    initContactForm();
    initScrollEffects();
    initBeacons();
});

// ==========================================
// PRIVACY-CONSCIOUS FUNNEL COUNTERS (2026-12-05)
// Sends only an event name from a fixed list to QuanteraAI's own API, where
// it adds 1 to a daily total. No cookies (credentials: 'omit'), no
// identifiers, nothing about the page or the visitor — and nothing at all
// when the browser asks not to be tracked (Do Not Track / Global Privacy
// Control). See quantera-api/quantera/analytics/routes.py.
// ==========================================
var BEACON_URL = 'https://api.quanteraai.io/analytics/beacon';

function beacon(eventName) {
    try {
        if (navigator.doNotTrack === '1' || navigator.globalPrivacyControl) return;
        fetch(BEACON_URL, {
            method: 'POST',
            body: JSON.stringify({ e: eventName, s: 'site' }),
            headers: { 'Content-Type': 'text/plain' },
            credentials: 'omit',
            keepalive: true,
            mode: 'no-cors'
        }).catch(function () {});
    } catch (e) {
        // Counting is best effort; it never affects the page.
    }
}

function initBeacons() {
    var pageEvent = document.body.getAttribute('data-beacon');
    if (pageEvent) beacon(pageEvent);
    document.addEventListener('click', function (event) {
        var link = event.target.closest('[data-beacon]');
        if (link && link !== document.body) beacon(link.getAttribute('data-beacon'));
    });
}

// ==========================================
// MOBILE MENU TOGGLE
// ==========================================
function initMobileMenu() {
    var hamburger = document.querySelector('.hamburger');
    var navMenu = document.querySelector('.nav-menu');
    if (!hamburger || !navMenu) return;

    function setOpen(open) {
        navMenu.classList.toggle('active', open);
        hamburger.classList.toggle('active', open);
        hamburger.setAttribute('aria-expanded', open ? 'true' : 'false');
        hamburger.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    }

    hamburger.addEventListener('click', function () {
        setOpen(!navMenu.classList.contains('active'));
    });

    navMenu.querySelectorAll('a').forEach(function (link) {
        link.addEventListener('click', function () { setOpen(false); });
    });

    document.addEventListener('click', function (event) {
        if (!navMenu.contains(event.target) && !hamburger.contains(event.target) && navMenu.classList.contains('active')) {
            setOpen(false);
        }
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && navMenu.classList.contains('active')) {
            setOpen(false);
            hamburger.focus();
        }
    });
}

// ==========================================
// SMOOTH SCROLLING
// ==========================================
function initSmoothScroll() {
    document.querySelectorAll('a[href^="#"]').forEach(function (link) {
        link.addEventListener('click', function (e) {
            var href = this.getAttribute('href');
            if (href === '#') return;
            var target = document.getElementById(href.substring(1));
            if (!target) return;
            e.preventDefault();
            var navbar = document.querySelector('.navbar');
            var offset = navbar ? navbar.offsetHeight : 0;
            window.scrollTo({ top: target.offsetTop - offset - 20, behavior: 'smooth' });
        });
    });
}

// ==========================================
// CONTACT / DEMO FORMS (Web3Forms)
// ==========================================
function initContactForm() {
    var form = document.getElementById('contactForm');
    if (!form) return;

    form.addEventListener('submit', function (e) {
        e.preventDefault(); // stay on the page instead of Web3Forms' success page
        var submitButton = form.querySelector('button[type="submit"]');
        var originalText = submitButton.textContent;
        submitButton.textContent = 'Sending...';
        submitButton.disabled = true;

        fetch('https://api.web3forms.com/submit', { method: 'POST', body: new FormData(form) })
            .then(function (response) { return response.json(); })
            .then(function (data) {
                if (data.success) {
                    showFormMessage('success', "Thanks — your message was sent. We'll get back to you soon.");
                    form.reset();
                    var successEvent = form.getAttribute('data-beacon-success');
                    if (successEvent) beacon(successEvent);
                } else {
                    showFormMessage('error', 'Your message could not be sent. Please try again, or email admin@quanteraai.io.');
                }
            })
            .catch(function () {
                showFormMessage('error', 'Your message could not be sent. Please try again, or email admin@quanteraai.io.');
            })
            .finally(function () {
                submitButton.textContent = originalText;
                submitButton.disabled = false;
            });
    });
}

function showFormMessage(type, message) {
    var existing = document.querySelector('.form-message');
    if (existing) existing.remove();

    var box = document.createElement('div');
    box.className = 'form-message form-message-' + type;
    box.setAttribute('role', type === 'success' ? 'status' : 'alert');
    box.textContent = message;
    box.style.padding = '1rem';
    box.style.marginBottom = '1rem';
    box.style.borderRadius = '0.5rem';
    box.style.fontWeight = '500';
    if (type === 'success') {
        box.style.backgroundColor = '#d1fae5';
        box.style.color = '#065f46';
        box.style.border = '2px solid #10b981';
    } else {
        box.style.backgroundColor = '#fee2e2';
        box.style.color = '#991b1b';
        box.style.border = '2px solid #ef4444';
    }
    var form = document.getElementById('contactForm');
    form.parentNode.insertBefore(box, form);
    setTimeout(function () {
        box.style.transition = 'opacity 0.5s';
        box.style.opacity = '0';
        setTimeout(function () { box.remove(); }, 500);
    }, 8000);
}

// ==========================================
// NAVBAR SHADOW ON SCROLL
// ==========================================
function initScrollEffects() {
    var navbar = document.querySelector('.navbar');
    if (!navbar) return;
    window.addEventListener('scroll', function () {
        navbar.style.boxShadow = window.scrollY > 50
            ? '0 4px 6px -1px rgba(0, 0, 0, 0.1)'
            : '0 1px 0 var(--royal-line)';
    }, { passive: true });
}
