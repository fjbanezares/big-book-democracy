/* ═══════════════════════════════════════════════════════
   SINGLE SOURCE OF TRUTH FOR SIDEBAR & MULTILINGUAL SWITCH
   Generated automatically from book.json
   ═══════════════════════════════════════════════════════ */
const BOOK_CHAPTERS = [
  {
    "icon": "☰",
    "href": "index.html",
    "es": "Biblioteca",
    "en": "Library"
  },
  {
    "icon": "0",
    "href": "00_intro.html",
    "es": "Introducción",
    "en": "Introduction"
  },
  {
    "icon": "1",
    "href": "01_origen_2011.html",
    "es": "El origen (2011)",
    "en": "The Origin (2011)"
  },
  {
    "icon": "2",
    "href": "02_lecciones_brexit_2018.html",
    "es": "Lecciones del Brexit (2018)",
    "en": "Lessons from Brexit (2018)"
  }
];

const LANG_INFO = {
  "es": {
    "flag": "🇪🇸",
    "label": "Castellano",
    "dir": "ltr"
  },
  "en": {
    "flag": "🇬🇧",
    "label": "English",
    "dir": "ltr"
  }
};

const STORAGE_LANG_KEY = "big-book-democracy_lang";
const STORAGE_SIDEBAR_KEY = "big-book-democracy_sidebar_collapsed";
const DEFAULT_LANG = "es";

document.addEventListener('DOMContentLoaded', () => {
    renderSidebarNav();
    initNavigation();
    initLanguage();
    initScroll();
});

function renderSidebarNav() {
    const nav = document.querySelector('.sidebar-nav');
    if (!nav) return;

    const itemsHtml = BOOK_CHAPTERS.map(ch => {
        const spans = Object.keys(LANG_INFO).map(code => {
            const label = (ch[code] || ch[DEFAULT_LANG] || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
            return `<span class="${code}">${label}</span>`;
        }).join('');
        return `<div class="nav-item"><a class="nav-link" href="${ch.href}"><i>${ch.icon}</i>${spans}</a></div>`;
    }).join('');

    nav.innerHTML = itemsHtml;
}

function initNavigation() {
    const body = document.body;
    const toggleBtns = document.querySelectorAll('.toggle-btn');
    const overlay = document.querySelector('.sidebar-overlay');
    const langTrigger = document.querySelector('.lang-current-trigger');
    const langMenu = document.querySelector('.lang-dropdown-menu');

    const isCollapsed = localStorage.getItem(STORAGE_SIDEBAR_KEY) === 'true';
    if (window.innerWidth > 1024 && isCollapsed) {
        body.classList.add('sidebar-collapsed');
    }

    toggleBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            if (window.innerWidth <= 1024) {
                body.classList.toggle('sidebar-open');
            } else {
                body.classList.toggle('sidebar-collapsed');
                localStorage.setItem(STORAGE_SIDEBAR_KEY, body.classList.contains('sidebar-collapsed'));
            }
        });
    });

    if (langTrigger && langMenu) {
        langTrigger.addEventListener('click', (e) => {
            e.stopPropagation();
            langMenu.classList.toggle('show');
        });
    }

    document.addEventListener('click', () => {
        if (langMenu) langMenu.classList.remove('show');
    });

    if (overlay) {
        overlay.addEventListener('click', () => {
            body.classList.remove('sidebar-open');
        });
    }

    updateActiveNavLink();
}

function updateActiveNavLink() {
    const currentFile = window.location.pathname.split('/').pop() || 'index.html';
    document.querySelectorAll('.nav-link').forEach(link => {
        const hrefBase = (link.getAttribute('href') || '').split('?')[0];
        link.classList.toggle('active', hrefBase === currentFile);
    });
}

function initLanguage() {
    const urlParams = new URLSearchParams(window.location.search);
    let lang = urlParams.get('lang') || localStorage.getItem(STORAGE_LANG_KEY) || DEFAULT_LANG;
    if (!LANG_INFO[lang]) lang = DEFAULT_LANG;
    setLanguage(lang);
}

function setLanguage(lang) {
    if (!LANG_INFO[lang]) lang = DEFAULT_LANG;
    document.body.className = document.body.className.replace(/\blang-(es|en)\b/g, '').trim() + ` lang-${lang}`;
    document.documentElement.lang = lang;
    document.documentElement.dir = LANG_INFO[lang].dir || 'ltr';
    localStorage.setItem(STORAGE_LANG_KEY, lang);

    const trigger = document.querySelector('.lang-current-trigger');
    if (trigger) {
        trigger.innerHTML = `<span class="flag">${LANG_INFO[lang].flag}</span> <span>${LANG_INFO[lang].label}</span>`;
    }

    document.querySelectorAll('.lang-opt').forEach(opt => {
        opt.classList.toggle('active', opt.getAttribute('data-lang') === lang);
    });

    const links = document.querySelectorAll('.nav-link, .logo-link, .chapter-card, .library-quick-link, .pager-link, .linktree-subtle a');
    links.forEach(link => {
        const href = link.getAttribute('href');
        if (!href || href.startsWith('#') || href.startsWith('http://') || href.startsWith('https://') || href.startsWith('mailto:')) return;
        const base = href.split('?')[0];
        link.setAttribute('href', `${base}?lang=${lang}`);
    });
}

function initScroll() {
    const progress = document.querySelector('.scroll-progress');
    if (!progress) return;
    const handleScroll = () => {
        const winH = document.documentElement.scrollHeight - document.documentElement.clientHeight;
        const pct = winH > 0 ? (window.scrollY / winH) * 100 : 0;
        progress.style.width = `${pct}%`;
    };
    window.addEventListener('scroll', handleScroll);
    handleScroll();
}
