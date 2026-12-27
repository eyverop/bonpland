// The page and the application (../app.py) talk through one message handler: a numbered call, and its reply.
type Reply = { resolve(value: any): void; reject(error: Error): void };
const pending = new Map<number, Reply>();
const listeners = new Set<(type: string, data: any) => void>();
let number = 0;

const host = globalThis as unknown as {
  __notes: unknown;
  __post?(message: string): void; // the tests put theirs here
  webkit?: { messageHandlers: { notes: { postMessage(message: string): void } } };
};

host.__notes = {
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
    else host.webkit!.messageHandlers.notes.postMessage(message);
  });
}

export function listen(listener: (type: string, data: any) => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export const fileUrl = (id: string, small = false) => `/file/${id}${small ? "?small" : ""}`;

export const toBase64 = (file: Blob) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve((reader.result as string).split(",")[1] || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
