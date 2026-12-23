export interface Policy {
  base: number;
  cap: number;
}

export const DEFAULTS: Policy = { base: 100, cap: 5000 };

export const backoff = (tries: number, policy: Policy = DEFAULTS): number =>
  tries <= 0 ? 0 : Math.min(policy.base * 2 ** tries, policy.cap);

export function label(tries: number, name?: string): string {
  if (tries === 0) return "fresh";
  return (name ?? "job") + " #" + tries;
}

export const unused = (n: number) => n * 2;
