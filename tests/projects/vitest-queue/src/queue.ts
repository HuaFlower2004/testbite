import { backoff } from "./backoff.js";

export type Job = { id: string; runAt: number; tries: number };

export class Queue {
  private jobs: Job[] = [];

  push(id: string, runAt = 0): number {
    if (this.jobs.some((job) => job.id === id)) return -1;
    this.jobs.push({ id, runAt, tries: 0 });
    return this.jobs.length;
  }

  async tick(now: number, handler: (id: string) => Promise<void>): Promise<string[]> {
    const done: string[] = [];
    for (const job of [...this.jobs]) {
      if (job.runAt > now) continue;
      try {
        await handler(job.id);
        done.push(job.id);
        this.jobs = this.jobs.filter((other) => other.id !== job.id);
      } catch {
        job.tries += 1;
        job.runAt = now + backoff(job.tries);
      }
    }
    return done;
  }

  get size(): number {
    return this.jobs.length;
  }
}
