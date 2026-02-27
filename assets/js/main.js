/* ============================================================
   IA — Main JavaScript
   Navbar, scroll reveal, mobile menu, hero slider
   ============================================================ */

document.addEventListener('DOMContentLoaded', () => {
  initNavbar();
  initScrollReveal();
  initMobileMenu();
  initHeroSlider();
  initFormHandlers();
  initCounters();
});

/* ── NAVBAR ─────────────────────────────────────────────────── */
function initNavbar() {
  const navbar = document.querySelector('.navbar');
  if (!navbar) return;

  const isHome = document.body.classList.contains('page-home');

  function updateNavbar() {
    const scrolled = window.scrollY > 60;
    navbar.classList.toggle('scrolled', scrolled);
    navbar.classList.toggle('transparent', !scrolled);
  }

  updateNavbar();
  window.addEventListener('scroll', updateNavbar, { passive: true });

  // Active link
  const currentPath = window.location.pathname;
  document.querySelectorAll('.navbar__link').forEach(link => {
    const href = link.getAttribute('href');
    if (href && currentPath.endsWith(href)) {
      link.classList.add('active');
    }
  });
}

/* ── MOBILE MENU ────────────────────────────────────────────── */
function initMobileMenu() {
  const burger = document.querySelector('.navbar__hamburger');
  const menu = document.querySelector('.mobile-menu');
  if (!burger || !menu) return;

  burger.addEventListener('click', () => {
    const open = burger.classList.toggle('open');
    menu.classList.toggle('open', open);
    document.body.style.overflow = open ? 'hidden' : '';
  });

  // Close on link click
  menu.querySelectorAll('a').forEach(a => {
    a.addEventListener('click', () => {
      burger.classList.remove('open');
      menu.classList.remove('open');
      document.body.style.overflow = '';
    });
  });
}

/* ── SCROLL REVEAL ──────────────────────────────────────────── */
function initScrollReveal() {
  const els = document.querySelectorAll('.reveal');
  if (!els.length) return;

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.06, rootMargin: '0px 0px -20px 0px' });

  els.forEach(el => observer.observe(el));
}

/* ── HERO SLIDER ────────────────────────────────────────────── */
function initHeroSlider() {
  const slides = document.querySelectorAll('.hero__slide');
  const dots = document.querySelectorAll('.hero__dot');
  if (!slides.length) return;

  let current = 0;
  let timer;

  function goTo(index) {
    slides[current].classList.remove('active');
    dots[current]?.classList.remove('active');
    current = (index + slides.length) % slides.length;
    slides[current].classList.add('active');
    dots[current]?.classList.add('active');
  }

  function next() { goTo(current + 1); }

  function startTimer() {
    clearInterval(timer);
    timer = setInterval(next, 5000);
  }

  goTo(0);
  startTimer();

  dots.forEach((dot, i) => {
    dot.addEventListener('click', () => { goTo(i); startTimer(); });
  });

  // Arrow controls
  document.querySelector('.hero__prev')?.addEventListener('click', () => { goTo(current - 1); startTimer(); });
  document.querySelector('.hero__next')?.addEventListener('click', () => { next(); startTimer(); });
}

/* ── COUNTERS ───────────────────────────────────────────────── */
function initCounters() {
  const counters = document.querySelectorAll('.counter');
  if (!counters.length) return;

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      const target = parseInt(el.dataset.target, 10);
      const suffix = el.dataset.suffix || '';
      let start = 0;
      const duration = 1800;
      const step = Math.ceil(target / (duration / 16));

      const tick = () => {
        start = Math.min(start + step, target);
        el.textContent = start + suffix;
        if (start < target) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      observer.unobserve(el);
    });
  }, { threshold: 0.5 });

  counters.forEach(c => observer.observe(c));
}

/* ── FORM HANDLERS ──────────────────────────────────────────── */
function initFormHandlers() {
  document.querySelectorAll('form[data-form]').forEach(form => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = form.querySelector('[type="submit"]');
      const originalText = btn.textContent;
      btn.disabled = true;
      btn.textContent = '...';

      // Simulate async submit (replace with real endpoint)
      await new Promise(r => setTimeout(r, 1200));

      const successMsg = form.querySelector('.form-success');
      if (successMsg) {
        form.reset();
        successMsg.style.display = 'block';
        setTimeout(() => { successMsg.style.display = 'none'; }, 5000);
      }
      btn.disabled = false;
      btn.textContent = originalText;
    });
  });
}

/* ── TABS (Publications filter) ─────────────────────────────── */
function initTabs(tabSelector, contentSelector, activeClass = 'active') {
  const tabs = document.querySelectorAll(tabSelector);
  const items = document.querySelectorAll(contentSelector);
  if (!tabs.length) return;

  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove(activeClass));
      tab.classList.add(activeClass);
      const filter = tab.dataset.filter;
      items.forEach(item => {
        const show = filter === 'all' || item.dataset.cat === filter;
        item.style.display = show ? '' : 'none';
        if (show) {
          item.style.animation = 'none';
          item.offsetHeight; // reflow
          item.style.animation = '';
        }
      });
    });
  });
}

// Expose for inline use
window.initTabs = initTabs;
