export function formatCurrency(value, currency = "USD") {
  const num = Number(value || 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number.isNaN(num) ? 0 : num);
}

export function formatNumber(value) {
  const num = Number(value || 0);
  return new Intl.NumberFormat("en-US").format(Number.isNaN(num) ? 0 : num);
}

export function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function extractErrorMessage(error, fallback = "Something went wrong. Please try again.") {
  const errObj = error?.response?.data?.error;
  if (errObj) {
    if (errObj.details && typeof errObj.details === "object") {
      const firstKey = Object.keys(errObj.details)[0];
      if (firstKey) {
        const val = errObj.details[firstKey];
        const msg = Array.isArray(val) ? val[0] : String(val);
        return `${firstKey}: ${msg}`;
      }
    }
    if (errObj.message) return errObj.message;
  }
  return error?.message || fallback;
}
