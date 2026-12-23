const listeners = new Set();
let state = { items: [], open: false };

function setState(patch) {
  state = { ...state, ...patch };
  for (const fn of listeners) fn(state);
}

function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function total(items, rate = 0.2) {
  let sum = 0;
  for (let i = 0; i < items.length; i++) {
    sum += items[i].price * (items[i].qty || 1);
  }
  return sum * (1 + rate);
}

function add(item) {
  if (!item || typeof item.price !== "number") {
    throw new TypeError("item needs a price");
  }
  const found = state.items.find((other) => other.sku === item.sku);
  if (found) {
    found.qty += 1;
  } else {
    setState({ items: [...state.items, { qty: 1, ...item }], open: true });
  }
  return state.items.length;
}

module.exports = { add, subscribe, total };
