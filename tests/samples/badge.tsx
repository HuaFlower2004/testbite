import React from "react";

type Props = { count: number; max?: number; label?: string; onOpen?: () => void };

export function Badge({ count, max = 99, label = "new", onOpen }: Props) {
  const [open, setOpen] = React.useState(false);
  const text = count > max ? `${max}+` : String(count);
  const toggle = () => {
    setOpen(!open);
    if (!open && onOpen) onOpen();
  };
  if (count <= 0) return null;
  return (
    <button type="button" className={open ? "on" : "off"} onClick={toggle}>
      <span title="count">{text}</span>
      {label && <em>{label.trim()}</em>}
      {open && count >= 10 ? <Details count={count - 1} max={max * 2} /> : null}
    </button>
  );
}

export const Details = ({ count, max }: { count: number; max: number }) => (
  <ul>
    {Array.from({ length: Math.min(count, max) }, (_, i) => i + 1)
      .filter((n) => n % 2 === 0)
      .map((n) => (
        <li key={n}>{n}</li>
      ))}
  </ul>
);

export function plural(n: number, one: string, many: string): string {
  if (n === 1 || n === -1) return one;
  return many + (n < 0 ? "!" : "");
}
