export function slug(title, max = 20) {
  const words = title.trim().toLowerCase().split(/[^a-z0-9]+/).filter((word) => word);
  let out = "";
  for (const word of words) {
    if (out.length + word.length > max) break;
    out += (out ? "-" : "") + word;
  }
  return out;
}

export const initials = (name) => name.split(" ").map((part) => part[0]).join("");

export function parseSize(text) {
  try {
    const { value, unit } = JSON.parse(text);
    return unit === "kb" ? value * 1024 : value;
  } catch {
    return -1;
  }
}

export const shout = (text) => text + "!";
