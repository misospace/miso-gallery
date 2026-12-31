(function () {
  'use strict';

  var KEY = 'miso-theme';
  var PREFERENCES = ['system', 'light', 'dark'];
  var THEME_COLORS = { light: '#f7f7f7', dark: '#0d0d0d' };
  var currentPreference = 'system';
  var toggleButton = null;

  function readPreference() {
    try {
      var stored = localStorage.getItem(KEY);
      if (PREFERENCES.indexOf(stored) !== -1) {
        currentPreference = stored;
        return stored;
      }
    } catch (e) {
      // Storage unavailable: fall through to the default.
    }
    currentPreference = 'system';
    return 'system';
  }

  function writePreference(preference) {
    try {
      localStorage.setItem(KEY, preference);
    } catch (e) {
      // Storage unavailable: the in-memory preference still applies.
    }
  }

  function resolve(preference) {
    if (preference === 'light' || preference === 'dark') {
      return preference;
    }
    if (typeof window.matchMedia === 'function') {
      try {
        if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
          return 'dark';
        }
      } catch (e) {
        // matchMedia unavailable: fall through to light.
      }
    }
    return 'light';
  }

  function nextPreference(preference) {
    return PREFERENCES[(PREFERENCES.indexOf(preference) + 1) % PREFERENCES.length];
  }

  function apply() {
    var resolved = resolve(currentPreference);
    document.documentElement.setAttribute('data-theme', resolved);
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', THEME_COLORS[resolved]);
    }
    if (toggleButton) {
      toggleButton.textContent = 'Theme: ' + currentPreference;
      toggleButton.setAttribute(
        'aria-label',
        'Change theme from ' + currentPreference + ' to ' + nextPreference(currentPreference)
      );
    }
  }

  function toggle() {
    currentPreference = nextPreference(currentPreference);
    writePreference(currentPreference);
    apply();
  }

  function injectToggle() {
    if (document.querySelector('.miso-theme-toggle')) {
      return;
    }
    if (!document.body) {
      document.addEventListener('DOMContentLoaded', injectToggle);
      return;
    }
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'miso-theme-toggle';
    button.addEventListener('click', toggle);
    var headerActions = document.querySelector('.header-actions');
    var card = headerActions ? null : document.querySelector('.card');
    if (headerActions) {
      headerActions.appendChild(button);
    } else if (card) {
      card.insertBefore(button, card.firstChild);
    } else {
      document.body.insertBefore(button, document.body.firstChild);
    }
    toggleButton = button;
    apply();
  }

  function onMediaChange() {
    if (currentPreference === 'system') {
      apply();
    }
  }

  currentPreference = readPreference();
  apply();

  window.addEventListener('storage', function (event) {
    if (event.key !== null && event.key !== KEY) {
      return;
    }
    currentPreference = readPreference();
    apply();
  });

  if (typeof window.matchMedia === 'function') {
    try {
      var mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      if (mediaQuery && typeof mediaQuery.addEventListener === 'function') {
        mediaQuery.addEventListener('change', onMediaChange);
      } else if (mediaQuery && typeof mediaQuery.addListener === 'function') {
        mediaQuery.addListener(onMediaChange);
      }
    } catch (e) {
      // matchMedia unavailable: system preference stays at the default.
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', injectToggle);
  } else {
    injectToggle();
  }
})();
