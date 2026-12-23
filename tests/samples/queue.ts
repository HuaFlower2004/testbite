import { Clock } from "./clock";

export interface Job {
  id: string;
  runAt: number;
  tries?: number;
}

type Handler<T extends Job = Job> = (job: T) => Promise<void>;

const MAX_TRIES = 3;

export class Queue<T extends Job> {
  private jobs: T[] = [];
  static instances = 0;
  readonly label: string = "main";

  constructor(private clock: Clock, private handler: Handler<T>) {
    this.jobs = [];
    Queue.instances += 1;
  }

  push(job: T, front = false): number {
    if (this.jobs.some((j) => j.id === job.id)) return -1;
    if (front) {
      this.jobs.unshift(job);
    } else {
      this.jobs.push(job);
    }
    return this.jobs.length;
  }

  async tick(limit: number = 10): Promise<string[]> {
    const done: string[] = [];
    const now = this.clock.now();
    for (let i = 0; i < this.jobs.length && done.length < limit; i++) {
      const job = this.jobs[i]!;
      if (job.runAt > now) continue;
      try {
        await this.handler(job);
        done.push(job.id.trim());
      } catch (error) {
        job.tries = (job.tries ?? 0) + 1;
        if (job.tries >= MAX_TRIES) throw new Error(`gave up on ${job.id}`);
        this.requeue(job);
      } finally {
        this.clock.mark?.(now);
      }
    }
    this.jobs = this.jobs.filter((j) => !done.includes(j.id));
    return done;
  }

  private requeue(job: T): void {
    job.runAt = this.clock.now() + backoff(job.tries as number, 100);
    console.log("requeued", job.id);
  }
}

export const backoff = (tries: number, base: number): number =>
  tries <= 0 ? base : Math.min(base * 2 ** tries, 5_000);

export function describe(job: Job | null, verbose?: boolean) {
  const name = job?.id?.toUpperCase() || "none";
  switch (job?.tries) {
    case 0:
      return `${name} (fresh)`;
    case undefined:
      break;
    default:
      return verbose ? `${name}: ${job!.tries}` : name;
  }
  return { name, ok: true, tags: ["a", "b"] };
}

export async function drain(queue: Queue<Job>, clock: Clock) {
  let left = 5;
  while (left > 0) {
    const ids = await queue.tick();
    if (ids.length === 0) break;
    left--;
  }
  await clock.sync();
  assign(queue, clock);
}
