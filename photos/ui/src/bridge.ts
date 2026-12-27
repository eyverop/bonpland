// The page and the application (../native/app.rs) talk through one message handler: a numbered call, and its reply.
type Reply = { resolve(value: any): void; reject(error: Error): void };
const pending = new Map<number, Reply>();
const listeners = new Set<(type: string, data: any) => void>();
let number = 0;

const host = globalThis as unknown as {
  __photos: unknown;
  __post?(message: string): void; // the tests put theirs here
  webkit?: { messageHandlers: { photos: { postMessage(message: string): void } } };
};

host.__photos = {
  reply(id: number, ok: boolean, value: any) {
    const reply = pending.get(id);
    pending.delete(id);
    if (ok) reply?.resolve(value);
    else reply?.reject(new Error(value));
  },
  event(type: string, data: any) {
    for (const listener of listeners) listener(type, data);
  },
};

export function call<T = any>(name: string, args: Record<string, unknown> = {}): Promise<T> {
  const id = ++number;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    const message = JSON.stringify({ id, name, args });
    if (host.__post) host.__post(message);
    else host.webkit!.messageHandlers.photos.postMessage(message);
  });
}

export function listen(listener: (type: string, data: any) => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

/** Pixels come apart from the answer that announces them. */
export async function pixels(name: string, args: Record<string, unknown>) {
  const answer = await call(name, args);
  const data = await (await fetch(`/frame/${answer.frame}`)).arrayBuffer();
  return { answer, data: new Uint8ClampedArray(data) };
}
