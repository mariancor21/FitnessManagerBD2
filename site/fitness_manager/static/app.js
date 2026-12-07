document.querySelectorAll('[data-toggle-password]').forEach((button) => {
  button.addEventListener('click', () => {
    const field = document.getElementById(button.getAttribute('aria-controls'));
    const show = field.type === 'password';
    field.type = show ? 'text' : 'password';
    button.textContent = show ? 'Ascunde' : 'Arată';
    button.setAttribute('aria-pressed', String(show));
  });
});

const profileSelect = document.querySelector('[data-profile-select]');
if (profileSelect) {
  const fields = document.querySelector('[data-new-profile]');
  const updateProfileFields = () => {
    const existing = profileSelect.value !== '';
    fields.hidden = existing;
    fields.disabled = existing;
    for (const name of ['nume', 'prenume']) {
      fields.querySelector(`[name="${name}"]`).required = !existing;
    }
  };
  profileSelect.addEventListener('change', updateProfileFields);
  updateProfileFields();
}

document.querySelectorAll('[data-login-role]').forEach((card) => {
  card.addEventListener('click', (event) => {
    event.preventDefault();
    document.querySelectorAll('[data-login-role]').forEach((other) => {
      other.classList.toggle('chosen', other === card);
      other.setAttribute('aria-current', String(other === card));
    });
    const role = card.dataset.loginRole;
    document.getElementById('visual-role').value = role;
    document.getElementById('login-preference').textContent = {
      ADMIN: 'Spațiul administratorului', ANTRENOR: 'Spațiul antrenorului', MEMBRU: 'Spațiul membrului'
    }[role];
    document.getElementById('login-form').hidden = false;
    document.getElementById('username').focus();
  });
});

// Fără JavaScript, navigarea rămâne complet vizibilă.
const menuToggle = document.querySelector('.mobile-menu-toggle');
const mainNavigation = document.getElementById('main-navigation');
if (menuToggle && mainNavigation) {
  const mobileViewport = window.matchMedia('(max-width: 760px)');
  const setMenuOpen = (open) => {
    mainNavigation.hidden = !open;
    menuToggle.setAttribute('aria-expanded', String(open));
  };
  const updateNavigation = () => {
    menuToggle.hidden = !mobileViewport.matches;
    setMenuOpen(!mobileViewport.matches);
    if (mainNavigation.contains(document.activeElement) && mainNavigation.hidden) {
      menuToggle.focus();
    }
  };
  menuToggle.addEventListener('click', () => {
    setMenuOpen(menuToggle.getAttribute('aria-expanded') !== 'true');
  });
  mainNavigation.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && mobileViewport.matches) {
      setMenuOpen(false);
      menuToggle.focus();
    }
  });
  mobileViewport.addEventListener('change', updateNavigation);
  updateNavigation();
}

// Păstrează toate coloanele și permite derularea inclusiv din tastatură.
document.querySelectorAll('.table-responsive').forEach((region) => {
  region.tabIndex = 0;
  region.setAttribute('role', 'region');
  const heading = region.querySelector('h2');
  region.setAttribute('aria-label', heading ? heading.textContent.trim() : 'Tabel cu derulare orizontală');
});
