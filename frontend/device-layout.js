/**
 * Detecta móvil (táctil / pantalla estrecha) vs escritorio y marca <html> para CSS.
 * Pensado para teléfonos grandes y texto del sistema ampliado (abuelita).
 */
(function () {
  const MQ_NARROW = '(max-width: 768px)';
  const MQ_TABLET_TOUCH = '(max-width: 1023px)';
  const MQ_COARSE = '(pointer: coarse)';
  const MQ_NO_HOVER = '(hover: none)';

  function isMobileLayout() {
    if (window.matchMedia(MQ_NARROW).matches) return true;
    const touchLike =
      window.matchMedia(MQ_COARSE).matches && window.matchMedia(MQ_NO_HOVER).matches;
    if (touchLike && window.matchMedia(MQ_TABLET_TOUCH).matches) return true;
    return false;
  }

  function applyDeviceLayout() {
    const mobile = isMobileLayout();
    const root = document.documentElement;
    root.classList.toggle('belo-device-mobile', mobile);
    root.classList.toggle('belo-device-desktop', !mobile);
    root.dataset.beloDevice = mobile ? 'mobile' : 'desktop';
    return mobile;
  }

  let resizeTimer;
  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      const prev = document.documentElement.dataset.beloDevice;
      applyDeviceLayout();
      const next = document.documentElement.dataset.beloDevice;
      if (prev !== next) {
        window.dispatchEvent(new CustomEvent('belo:device-change', { detail: { mobile: next === 'mobile' } }));
      }
    }, 120);
  }

  applyDeviceLayout();
  window.addEventListener('resize', onResize);
  window.addEventListener('orientationchange', () => setTimeout(applyDeviceLayout, 150));

  window.BeloDevice = {
    isMobileLayout,
    applyDeviceLayout,
    isDesktopLayout: () => !isMobileLayout()
  };
})();