const listeners = new Set();
let state = { items: [], open: false };

function setState(patch) {
  state = { ...state, ...patch };
  for (const fn of listeners) fn(state);
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export const total = (items, rate = 0.2) =>
  items.reduce((sum, i) => sum + i.price * (i.qty ?? 1), 0) * (1 + rate);

export function add(item) {
  if (!item || typeof item.price !== "number") {
    throw new TypeError("item needs a price");
  }
  const found = state.items.find((i) => i.sku === item.sku);
  if (found) {
    found.qty += item.qty || 1;
    setState({ items: state.items.slice() });
  } else {
    setState({ items: [...state.items, { qty: 1, ...item }], open: true });
  }
  return state.items.length;
}

export async function save(api, key) {
  try {
    await api.put(key, state);
    state.saved = true;
    return true;
  } catch {
    state.saved = false;
    return false;
  }
}

export function visible(items, query) {
  const q = query.trim().toLowerCase();
  const hits = [];
  for (let i = 0, n = items.length; i < n; ++i) {
    const item = items[i];
    if (item.hidden) continue;
    if (q === "" || item.name.toLowerCase().startsWith(q)) hits.push(item);
    if (hits.length === 20) break;
  }
  return hits.sort((a, b) => a.price - b.price);
}

export function label(n) {
  return n > 1 ? n + " items" : n === 1 ? "1 item" : "empty";
}
