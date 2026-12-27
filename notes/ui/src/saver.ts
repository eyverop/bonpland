// Writes what was typed a moment later, never more than one write at a time. Nothing leaves the list until it is on the disk.
type Job = () => Promise<unknown>;

export class Saver {
  private jobs = new Map<string, Job>();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private running: Promise<void> = Promise.resolve();
  private wait = 200;
  /** The last flush could not write something. */
  failed = false;
  constructor(private onError: (error: unknown | null) => void) {}

  later(key: string, job: Job) {
    this.jobs.set(key, job);
    this.timer ??= setTimeout(() => this.flush(), this.wait);
  }

  has(key: string) {
    return this.jobs.has(key);
  }

  drop(key: string) {
    this.jobs.delete(key);
  }

  flush(): Promise<void> {
    clearTimeout(this.timer);
    this.timer = undefined;
    return (this.running = this.running.then(() => this.drain()));
  }

  async finish() {
    do {
      await this.flush();
    } while (!this.failed && this.jobs.size);
  }

  private async drain() {
    const start = performance.now();
    this.failed = false;
    for (const key of [...this.jobs.keys()]) {
      // While another write awaited SQLite, this job may have changed or been discarded.
      const job = this.jobs.get(key);
      if (!job) continue;
      this.jobs.delete(key);
      try {
        await job();
      } catch (error) {
        if (!this.jobs.has(key)) this.jobs.set(key, job);
        this.failed = true;
        this.onError(error);
      }
    }
    if (!this.failed && !this.jobs.size) this.onError(null);
    // A very long note takes longer to write: leave time for typing in between.
    this.wait = Math.min(3000, Math.max(200, (performance.now() - start) * 3));
    if (this.jobs.size) this.timer ??= setTimeout(() => this.flush(), 2000);
  }
}
