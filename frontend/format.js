/**
 * Formato de montos para remesas LATAM (BeloBridge)
 */
const LOCALE_BY_CURRENCY = {
  USD: 'en-US',
  USDT: 'en-US',
  MXN: 'es-MX',
  COP: 'es-CO',
  ARS: 'es-AR',
  BRL: 'pt-BR',
  VES: 'es-VE',
  PEN: 'es-PE'
};

function formatMoney(amount, currency = 'USD', locale) {
  const code = (currency || 'USD').toUpperCase();
  const loc = locale || LOCALE_BY_CURRENCY[code] || 'es-MX';
  const isCrypto = code === 'USDT' || code === 'USDC';
  try {
    if (isCrypto) {
      return new Intl.NumberFormat(loc, {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      }).format(amount).replace('US$', '$') + ' USDT';
    }
    return new Intl.NumberFormat(loc, {
      style: 'currency',
      currency: code.length === 3 ? code : 'USD',
      minimumFractionDigits: code === 'COP' || code === 'ARS' ? 0 : 2,
      maximumFractionDigits: code === 'COP' || code === 'ARS' ? 0 : 2
    }).format(amount);
  } catch (_) {
    return `${amount} ${code}`;
  }
}

if (typeof window !== 'undefined') {
  window.BeloFormat = { formatMoney, LOCALE_BY_CURRENCY };
}